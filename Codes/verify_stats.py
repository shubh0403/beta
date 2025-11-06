import pandas as pd
import os
from statistics import median
from datetime import datetime

repo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
master_path = os.path.join(repo_dir, 'Master File', 'MasterFile.csv')
stats_path = os.path.join(repo_dir, 'Stats', 'Statistics.csv')

if not os.path.exists(master_path):
    print('Master file not found:', master_path); raise SystemExit(1)
if not os.path.exists(stats_path):
    print('Stats file not found:', stats_path); raise SystemExit(1)

master = pd.read_csv(master_path, dtype=str, low_memory=False)
stats = pd.read_csv(stats_path, dtype=str, low_memory=False)

# normalize SYMBOL
cols_lower = [c.strip().lower() for c in master.columns]
if 'symbol' in cols_lower:
    idx = cols_lower.index('symbol')
    master = master.rename(columns={master.columns[idx]: 'SYMBOL'})
else:
    master = master.rename(columns={master.columns[0]: 'SYMBOL'})

# determine date columns same as Stats.py
date_cols = [c for c in master.columns if c != 'SYMBOL']

# parse dates
from typing import List, Tuple

def _parse_date_col(col: str):
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(col, fmt)
        except Exception:
            continue
    return None

parsed = [(c, _parse_date_col(c)) for c in date_cols]
parsed_dates = [p for p in parsed if p[1] is not None]
parsed_non = [p for p in parsed if p[1] is None]
parsed_dates.sort(key=lambda x: x[1])
ordered_cols = [c for c,_ in parsed_dates] + [c for c,_ in parsed_non]

# helper to convert
import re

def to_int_safe(val):
    if pd.isna(val): return 0
    s = str(val).strip()
    if s in ['', '-', ' ']: return 0
    s2 = ''.join(ch for ch in s if ch.isdigit())
    return int(s2) if s2 else 0

# compute EMA
def compute_ema(values):
    if not values: return 0.0
    n = len(values)
    alpha = 2 / (n + 1)
    ema = float(values[0])
    for v in values[1:]:
        ema = alpha * float(v) + (1 - alpha) * ema
    return ema

# Build a dict for stats for quick lookup
stats_lookup = {}
for _, r in stats.iterrows():
    stats_lookup[str(r['SYMBOL']).strip()] = r

# Check all symbols in stats; compare median and EMA
mismatch = []
checked = 0
for _, r in master.iterrows():
    sym = str(r['SYMBOL']).strip()
    if sym not in stats_lookup:
        continue
    srow = stats_lookup[sym]
    values = [to_int_safe(r.get(c, 0)) for c in ordered_cols]
    # median
    med = int(median(values)) if values else 0
    # ema
    ema = compute_ema(values)
    # compare
    stat_med = int(srow['MedianVolume'])
    stat_ema = float(srow['ExponentialVolume'])
    # compare with tolerances
    if med != stat_med or round(ema,2) != round(stat_ema,2):
        mismatch.append((sym, med, stat_med, round(ema,2), round(stat_ema,2)))
    checked += 1

print(f'Checked {checked} symbols. Mismatches: {len(mismatch)}')
if mismatch:
    print('\nSample mismatches (up to 20):')
    for t in mismatch[:20]:
        print('SYM:', t[0], 'median(calc/stat):', t[1], t[2], 'ema(calc/stat):', t[3], t[4])
else:
    print('All medians and EMAs match the Statistics.csv (within 2-decimal EMA rounding).')
