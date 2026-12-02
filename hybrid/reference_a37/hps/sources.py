"""Bring local or custom OHLC sources into the scanners without vendor-specific assumptions."""
from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Mapping, Protocol

import numpy as np
import pandas as pd


@dataclass
class SourceInputs:
    """Unmodified input. Each bars frame has a date column or date-named index."""
    bars: Mapping[str, pd.DataFrame]
    metadata: pd.DataFrame | None = None


class PriceSource(Protocol):
    def read(self) -> SourceInputs:
        """Read native OHLC and optional asset metadata."""
        ...


@dataclass
class MarketData:
    prices: pd.DataFrame
    bars: dict[str, pd.DataFrame]
    metadata: pd.DataFrame

    @property
    def rate_assets(self) -> frozenset[str]:
        return frozenset(self.metadata.index[self.metadata.asset_class == 'rates'])


@dataclass
class DirectorySource:
    directory: str | Path

    def read(self) -> SourceInputs:
        root = Path(self.directory)
        if not root.is_dir():
            raise ValueError(f'Price directory does not exist: {root}')
        frames: dict[str, list[pd.DataFrame]] = {}
        metadata = None
        for path in sorted(root.iterdir()):
            suffix = path.suffix.lower()
            if not path.is_file() or suffix not in {'.csv', '.parquet', '.pq'}:
                continue
            frame = pd.read_csv(path) if suffix == '.csv' else pd.read_parquet(path)
            if path.stem == 'metadata':
                if metadata is not None:
                    raise ValueError('Multiple metadata files')
                metadata = frame
                continue
            if 'asset' in frame:
                if frame.asset.isna().any():
                    raise ValueError(f'Missing asset identifier in {path.name}')
                for asset, group in frame.groupby('asset', sort=False):
                    frames.setdefault(str(asset), []).append(group)
            else:
                frames.setdefault(path.stem, []).append(frame)
        return SourceInputs({asset: pd.concat(parts) for asset, parts in frames.items()}, metadata)


def asset_catalog() -> pd.DataFrame:
    """Load the single packaged copy of the May-2026 inventory and private-slot ledger."""
    with files('hps').joinpath('asset_catalog.csv').open('rb') as stream:
        return pd.read_csv(stream, keep_default_na=False)


def _metadata(source: SourceInputs) -> pd.DataFrame:
    meta = pd.DataFrame() if source.metadata is None else source.metadata.copy()
    if 'asset' in meta:
        meta = meta.set_index('asset')
    if len(meta) and meta.index.name != 'asset':
        raise ValueError('metadata requires an asset column or asset-named index')
    if meta.index.has_duplicates or meta.index.hasnans:
        raise ValueError('Duplicate or missing asset metadata identifier')
    meta.index = meta.index.astype(str)
    assets = list(dict.fromkeys([*source.bars, *meta.index]))
    if not assets:
        raise ValueError('No assets in source')
    if any(not isinstance(a, str) or not a.strip() or a != a.strip() for a in assets):
        raise ValueError('Asset identifiers must be nonblank strings without outer spaces')
    meta = meta.reindex(assets).fillna('')
    for field in ('asset_class','fixing','base','quote','unit','provider','operation','left','right'):
        if field not in meta:
            meta[field] = ''
    known = asset_catalog().set_index('id')
    for name in assets:
        asset_class = str(meta.at[name, 'asset_class']).strip().lower()
        if not asset_class:
            asset_class = known.at[name,'asset_class'] if name in known.index else 'other'
        meta.at[name,'asset_class'] = asset_class
        if asset_class == 'fx' and len(name)==6 and name.isalpha() and name.isupper():
            if not meta.at[name, 'base']:
                meta.at[name,'base'] = name[:3]
            if not meta.at[name, 'quote']:
                meta.at[name,'quote'] = name[3:]
        for field in ['base','quote']:
            meta.at[name,field] = str(meta.at[name,field]).strip().upper()
    return meta.rename_axis('asset')


def _native(name: str, raw: pd.DataFrame, factor: float) -> pd.DataFrame:
    frame = raw.copy()
    if 'date' not in frame and frame.index.name == 'date':
        frame = frame.reset_index()
    if not {'date', 'close'}.issubset(frame):
        raise ValueError(f'{name}: date and close are required')
    dates = pd.DatetimeIndex(pd.to_datetime(frame.date, errors='raise', format='ISO8601'))
    if dates.hasnans or dates.tz is not None or not dates.equals(dates.normalize()):
        raise ValueError(f'{name}: supply local session dates at midnight without a timezone')
    if dates.has_duplicates:
        raise ValueError(f'{name}: duplicate session date')
    fields = [k for k in ['close', 'high', 'low'] if k in frame]
    out = frame[fields].apply(pd.to_numeric, errors='raise').astype(float) * factor
    out.index = dates.rename('date')
    if np.isinf(out.to_numpy()).any() or out.close.notna().sum() == 0:
        raise ValueError(f'{name}: prices must include a finite close and no infinities')
    if 'high' in out and (out.high < out.close).any():
        raise ValueError(f'{name}: high below close')
    if 'low' in out and (out.low > out.close).any():
        raise ValueError(f'{name}: low above close')
    if {'high','low'} <= set(out) and (out.high < out.low).any():
        raise ValueError(f'{name}: high below low')
    return out.sort_index()


def load_source(source: PriceSource) -> MarketData:
    """Normalize rates to percent levels. FX quotes follow the supplied operand order."""
    inputs = source.read()
    meta = _metadata(inputs)
    meta['input_unit'] = meta.unit
    bars: dict[str, pd.DataFrame] = {}
    building: set[str] = set()

    def resolve(name: str) -> pd.DataFrame:
        if name in bars:
            return bars[name]
        if name not in meta.index:
            raise ValueError(f'Unknown operand: {name}')
        if name in building:
            raise ValueError(f'Cyclic derived asset: {name}')
        building.add(name)
        record = meta.loc[name]
        rates = record.asset_class == 'rates'
        unit = str(record.unit).strip().lower() or ('percent' if rates else 'price')
        scale = {'percent': 1., 'bp': .01, 'decimal': 100.} if rates else {'price': 1.}
        if unit not in scale:
            raise ValueError(f'{name}: unit {unit!r} invalid for class {record.asset_class}')
        meta.at[name,'input_unit'] = unit
        meta.at[name,'unit'] = 'percent' if rates else 'price'
        operation = str(record.operation).strip().lower()
        if not operation:
            if name not in inputs.bars:
                raise ValueError(f'{name}: no native price file or derivation')
            values = _native(name, inputs.bars[name], scale[unit])
        else:
            if name in inputs.bars:
                raise ValueError(f'{name}: supply native bars or a derivation, choose one')
            if operation not in {'multiply','divide','spread'}:
                raise ValueError(f'{name}: unknown operation {operation!r}')
            if not record.left or not record.right:
                raise ValueError(f'{name}: two operand IDs are required')
            left, right = resolve(record.left).close, resolve(record.right).close
            joined = pd.concat([left.rename('left'), right.rename('right')], axis=1, join='inner').dropna()
            if operation == 'divide':
                if joined.right.eq(0).any():
                    raise ValueError(f'{name}: denominator contains zero')
                value = joined.left / joined.right
            elif operation == 'spread':
                value = joined.left - joined.right
            else:
                value = joined.left * joined.right
            if not np.isfinite(value.to_numpy()).all():
                raise ValueError(f'{name}: non-finite derived level')
            if unit != ('percent' if rates else 'price'):
                raise ValueError(f'{name}: derived operands are already normalized')
            lfix, rfix = (str(meta.at[leg,'fixing']) for leg in [record.left,record.right])
            if record.fixing and (not lfix or not rfix or record.fixing != lfix or record.fixing != rfix):
                raise ValueError(f'{name}: derived clock must agree with both legs')
            meta.at[name,'fixing'] = lfix if lfix and lfix == rfix else ''
            values = value.rename('close').to_frame()
        building.remove(name)
        bars[name] = values
        return values

    for asset in meta.index:
        resolve(asset)
    prices = pd.concat({a: bars[a].close for a in meta.index}, axis=1).sort_index().rename_axis('date')
    return MarketData(prices, bars, meta)
