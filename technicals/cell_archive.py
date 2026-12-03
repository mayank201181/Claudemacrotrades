"""Losslessly unpack the supplemental A49 CSV vectors, or create the slim delivery.

CSV rows retain their direct headline fields and the complete compressed numerical
table. Canonical cell keys make reconstruction safe after sorting a copy.
No database, external file, or price history is needed.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import lzma
import re
import struct
from pathlib import Path

import numpy as np
import pandas as pd

HEAD = [
    "asset",
    "asset_class",
    "signal",
    "family",
    "timeframe",
    "direction",
    "is_n",
    "is_hit",
    "is_mean",
    "q",
    "oos_n",
    "oos_hit",
    "oos_mean",
    "label",
    "rc_p",
    "oos_net",
]
ENTRY = re.compile(r"(is|oos|recent)_(c|o)(1|4|5|8|10|20)$")
TRADE = re.compile(r"(is|oos|recent)_(atr|bar)(1|2)$")
DRIFT = re.compile(r"(is|oos|recent)_drift_[co][0-9]+$")
MISSING = -2147483648


def _scale(column, member, precision):
    # Counts are unscaled. P, q and placebo band determine inference and remain
    # directly readable alongside primary n / gross R in the normal CSV.
    if member == 0 and (ENTRY.fullmatch(column) or TRADE.fullmatch(column)):
        return 1
    if precision == "standard":
        return 100
    mean_scale = {"concise": 100, "step02": 50, "step05": 20}[precision]
    if ENTRY.fullmatch(column):
        if member == 1:
            return 100
        return mean_scale if member == 2 else 10
    if TRADE.fullmatch(column):
        if member == 1:
            return 100
        return mean_scale if member in (2, 3) else 10
    return 100


def _cols(frame):
    vectors = [
        c
        for c in frame
        if ENTRY.fullmatch(c) or TRADE.fullmatch(c) or DRIFT.fullmatch(c)
    ]
    return vectors, [c for c in frame if c not in vectors]


def _transform(arrays, inverse=False):
    # Reversible modular deltas, incl the explicit sentinel. Finite values are
    # never confused with differences: recovery is exact modulo signed int32.
    steps = []
    for k in arrays:
        if k.startswith("recent_") and k.replace("recent_", "oos_", 1) in arrays:
            steps.append((k, k.replace("recent_", "oos_", 1)))
    for k in arrays:
        if re.search(r"_(atr|bar)2$", k):
            steps.append((k, k[:-1] + "1"))
        if re.search(r"_o[0-9]+$", k):
            steps.append((k, re.sub(r"_o(?=[0-9]+$)", "_c", k)))
    for dest, source in reversed(steps) if inverse else steps:
        if inverse:
            arrays[dest] += arrays[source]
        else:
            arrays[dest] -= arrays[source]


def _pack_integers(flat):
    # Zigzag handles small signed deltas. A modular rotation gives the missing
    # sentinel and its neighbor short codes too. Write all low octets first so
    # the compressor sees adjacent entries of each numerical column.
    values = flat.ravel()
    rest = ((values.view("<u4") << 1) ^ (values >> 31).view("<u4")) + np.uint32(2)
    payload = bytearray()
    while rest.size:
        more = rest > 127
        octets = (rest & 127).astype("u1")
        octets[more] |= 128
        payload.extend(octets.tobytes())
        rest = rest[more] >> 7
    return bytes(payload)


def _unpack_integers(data, count):
    if len(data) < count:
        raise ValueError("Truncated integer archive")
    packed = np.frombuffer(data, dtype="u1")
    first = packed[:count]
    values = (first & 127).astype("<u4")
    offsets = np.flatnonzero(first & 128)
    cursor = count
    for shift in (7, 14, 21, 28):
        if not offsets.size:
            break
        end = cursor + len(offsets)
        if end > len(packed):
            raise ValueError("Truncated integer continuation")
        lane = packed[cursor:end]
        if shift == 28 and np.any(lane > 15):
            raise ValueError("Integer continuation overflow")
        values[offsets] |= (lane & 127).astype("<u4") << shift
        offsets = offsets[(lane & 128) != 0]
        cursor = end
    if cursor != len(packed) or offsets.size:
        raise ValueError("Invalid integer continuation length")
    values -= np.uint32(2)
    return ((values >> 1) ^ (-(values & 1))).view("<i4")


def make(
    source,
    dest,
    precision="standard",
    scalar_digits=8,
    pack_scalars=False,
    pack_integers=False,
    base_file=None,
    quantize_scalars=False,
):
    frame = pd.read_csv(source, dtype=str, keep_default_na=False)
    cols, scalars = _cols(frame)
    arrays = {}
    meta = {"original": list(frame.columns), "columns": []}
    for c in cols:
        width = 6 if ENTRY.fullmatch(c) else 8 if TRADE.fullmatch(c) else 1
        fields = frame[c].str.split(" ", expand=True).reindex(columns=range(width))
        scales = [_scale(c, j, precision) for j in range(width)]
        values = fields.replace("", np.nan).astype(float).to_numpy()
        quantized = np.rint(values * np.array(scales))
        if np.any(
            np.isfinite(quantized) & ((quantized <= MISSING) | (quantized > 2147483647))
        ):
            raise ValueError("Quantized value exceeds storage range: " + c)
        arrays[c] = np.where(np.isfinite(quantized), quantized, MISSING).astype("<i4")
        meta["columns"].append([c, scales])
    if quantize_scalars:
        scalar_stats = [c for c in scalars if c not in HEAD]
        meta["quantized_scalar_stats"] = scalar_stats
        for c in scalar_stats:
            suffix = c.split("_")[-1]
            if suffix == "p":
                scale = 1001
            elif suffix == "n":
                scale = 1
            elif suffix in ("mae", "mfe", "win", "loss"):
                scale = 10
            else:
                scale = 100
            values = pd.to_numeric(frame[c], errors="coerce").to_numpy()
            arrays[c] = (
                np.where(np.isfinite(values), np.rint(values * scale), MISSING)
                .astype("<i4")
                .reshape(-1, 1)
            )
            meta["columns"].append([c, [scale]])
        scalars = [c for c in scalars if c not in scalar_stats]
    _transform(arrays)
    flat = np.ascontiguousarray(np.column_stack(list(arrays.values())).T)
    result = frame[scalars].copy()
    if scalar_digits < 8:
        for c in scalars:
            if c not in HEAD and not c.endswith(("_p", "_n")):
                result[c] = pd.to_numeric(result[c], errors="coerce").map(
                    lambda x: (
                        ""
                        if not np.isfinite(x)
                        else format(x, "." + str(scalar_digits) + "g")
                    )
                )
    # Scalar strings already have the published precision. Preserve their exact
    # spellings (including blanks) and improve compression via column locality.
    scalar_data = b""
    if pack_scalars:
        extras = [col for col in scalars if col not in HEAD]
        meta["scalar_columns"] = extras
        scalar_data = b"\0".join(
            "\n".join(result.pop(col)).encode("ascii") for col in extras
        )
    # Optional foreign-key normalization against the deployment's already-shipped
    # native base-rate table. Keep all row identities and labels in the CSV.
    if base_file is not None:
        linked = [
            c for c in HEAD if c.startswith(("is_", "oos_")) or c in ("q", "rc_p")
        ]
        base = pd.read_csv(base_file, dtype=str, keep_default_na=False)
        if not frame[HEAD].equals(base[HEAD]):
            raise ValueError(
                "The frozen base-rate table does not reproduce the input headlines"
            )
        meta["base_rates_sha256"] = hashlib.sha256(
            Path(base_file).read_bytes()
        ).hexdigest()
        meta["base_columns"] = linked
        result = result.drop(columns=linked)
    numeric_data = _pack_integers(flat) if pack_integers else flat.tobytes()
    if pack_integers:
        meta["integer_codec"] = "zigzag-lanes-1"
        meta["numeric_bytes"] = len(numeric_data)
    header = json.dumps(meta, separators=(",", ":")).encode()
    payload = struct.pack("<I", len(header)) + header + numeric_data + scalar_data
    stream = base64.b64encode(lzma.compress(payload, preset=7)).decode("ascii")
    keys = ["asset_class", "asset", "timeframe", "signal", "direction"]
    if (
        not result[keys].equals(result.sort_values(keys, kind="stable")[keys])
        or result.duplicated(keys).any()
    ):
        raise ValueError("Input cells must be in unique canonical key order")
    size = 30_000
    result["supplemental_data"] = [
        stream[i * size : (i + 1) * size] for i in range(len(result))
    ]
    result.to_csv(dest, index=False)


def expand(source, dest, base_file=None):
    frame = pd.read_csv(source, dtype=str, keep_default_na=False)
    if "packed_row" in frame:
        frame["packed_row"] = frame["packed_row"].astype(int)
        frame = frame.sort_values("packed_row").reset_index(drop=True)
        if not np.array_equal(frame.pop("packed_row"), np.arange(len(frame))):
            raise ValueError("The complete set of CSV rows is required")
    else:
        keys = ["asset_class", "asset", "timeframe", "signal", "direction"]
        if frame.duplicated(keys).any():
            raise ValueError("Duplicate cell keys in archive")
        frame = frame.sort_values(keys, kind="stable").reset_index(drop=True)
    data = lzma.decompress(
        base64.b64decode("".join(frame.pop("supplemental_data")), validate=True)
    )
    length = struct.unpack("<I", data[:4])[0]
    meta = json.loads(data[4 : 4 + length])
    if "base_columns" in meta:
        lookup = (
            Path(base_file)
            if base_file
            else Path(source).parent / "technicals" / "base_rates.csv"
        )
        if hashlib.sha256(lookup.read_bytes()).hexdigest() != meta["base_rates_sha256"]:
            raise ValueError("Frozen base-rate SHA256 mismatch")
        base = pd.read_csv(lookup, dtype=str, keep_default_na=False)
        keys = ["asset", "timeframe", "signal", "direction", "label"]
        if not frame[keys].equals(base[keys]):
            raise ValueError("Frozen base-rate join keys mismatch")
        frame = pd.concat([frame, base[meta["base_columns"]]], axis=1)
    nvalues = len(frame) * sum(len(scales) for _, scales in meta["columns"])
    numeric_start = 4 + length
    numeric_end = numeric_start + meta.get("numeric_bytes", 4 * nvalues)
    source_values = data[numeric_start:numeric_end]
    codec = meta.get("integer_codec")
    if codec is None:
        integers = np.frombuffer(source_values, dtype="<i4")
    elif codec == "zigzag-lanes-1":
        integers = _unpack_integers(source_values, nvalues)
    else:
        raise ValueError("Unknown integer codec " + str(codec))
    flat = integers.reshape(-1, len(frame)).T.copy()
    extra_columns = meta.get("scalar_columns", ())
    if extra_columns:
        chunks = data[numeric_end:].split(b"\0")
        if len(chunks) != len(extra_columns):
            raise ValueError("Wrong count of packed scalar columns")
        for name, chunk in zip(extra_columns, chunks):
            values = chunk.decode("ascii").split("\n")
            if len(values) != len(frame):
                raise ValueError("Wrong count of packed scalar rows in " + name)
            frame[name] = values
    elif numeric_end != len(data):
        raise ValueError("Unexpected remainder in the numerical archive")
    arrays = {}
    offset = 0
    for c, scales in meta["columns"]:
        arrays[c] = flat[:, offset : offset + len(scales)]
        offset += len(scales)
    _transform(arrays, inverse=True)
    expanded = {}
    for c, scales in meta["columns"]:
        values = arrays[c]
        result = []
        for row in values:
            if np.all(row == MISSING):
                result.append("")
                continue
            result.append(
                " ".join(
                    ""
                    if v == MISSING
                    else (
                        format(int(v) / s, ".8g")
                        if s == 1001
                        else f"{int(v) / s:.2f}".rstrip("0").rstrip(".")
                    )
                    for v, s in zip(row, scales)
                )
            )
        expanded[c] = result
    frame = pd.concat([frame, pd.DataFrame(expanded)], axis=1)
    frame[meta["original"]].to_csv(dest, index=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["pack", "unpack"])
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument(
        "--precision",
        choices=("standard", "concise", "step02", "step05"),
        default="standard",
    )
    p.add_argument("--scalar-digits", type=int, default=8)
    p.add_argument(
        "--pack-scalars",
        action="store_true",
        help="Pack non-headline scalar columns losslessly.",
    )
    p.add_argument(
        "--pack-integers",
        action="store_true",
        help="Use lossless byte-lane compression for numerical vectors.",
    )
    p.add_argument(
        "--base-file",
        help="Normalize duplicated headline columns against the shipped base_rates.csv; optional override on expansion.",
    )
    p.add_argument(
        "--quantize-scalars",
        action="store_true",
        help="Store non-headline scalars in fixed-count, 1pp-hit, hundredth-R or tenth-R excursion units; preserve Monte Carlo p numerator.",
    )
    a = p.parse_args()
    if a.action == "pack":
        make(
            a.input,
            a.output,
            a.precision,
            a.scalar_digits,
            a.pack_scalars,
            a.pack_integers,
            a.base_file,
            a.quantize_scalars,
        )
    else:
        expand(a.input, a.output, a.base_file)


if __name__ == "__main__":
    main()
