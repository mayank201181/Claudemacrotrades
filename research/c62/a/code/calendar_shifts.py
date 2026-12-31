"""Public schedule shared with Part B. Attach rows by draw_id for family diagnostics."""
from pathlib import Path
import numpy as np
from datetime import date
OUT=Path(__file__).resolve().parents[1]
# W-FRI starts Saturday. Complete ring covering all panel dates.
BASE=date(2000,1,1)
NW=(date(2026,12,31)-BASE).days//7+1
SHIFTS=np.random.default_rng(62000).integers(1,NW,size=2000)
if __name__=='__main__':
    with (OUT/'shifts.csv').open('w') as f:
        f.write('draw_id,shift_weeks,ring_weeks,start_saturday\n')
        for n,s in enumerate(SHIFTS,1): f.write(f'{n},{s},{NW},{BASE}\n')
