"""
Stats.py

Generates a statistics CSV using the master file (Master File/MasterFile.csv).
Creates a new folder `Stats` (sibling to `Codes`) and writes `Statistics.csv` with the following columns:
- SYMBOL (copied from master)
- AvgVolume (average of final-quantity for last N days or all if less than N)
- MedianVolume (median of final-quantity for last N days or all if less than N)
- ExponentialVolume (exponential moving average across date columns for last N days or all if less than N)

Usage:
    python Stats.py

Notes:
- The script treats all columns except 'SYMBOL' as date/volume columns
- The number of days to calculate statistics for can be configured in config.json
- Use update_config.py to change the number of days
"""
from __future__ import annotations
import os
import json
import pandas as pd
import math
from statistics import median
from datetime import datetime
from typing import List


def _parse_date_col(col: str):
    # Try parse date formats like '31-Oct-2025', '04-Nov-2025'
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(col, fmt)
        except Exception:
            continue
    return None


def _to_int_safe(val: str) -> int:
    if pd.isna(val):
        return 0
    s = str(val).strip()
    if s in ['', '-', ' ']:
        return 0
    # remove commas and any non-digit
    s2 = ''.join(ch for ch in s if ch.isdigit())
    return int(s2) if s2 else 0


def compute_ema(values: List[int]) -> float:
    """
    Compute Exponential Moving Average giving more weight to recent values.
    Values must be in chronological order (oldest to newest).
    
    Standard EMA Formula:
    - First value: EMA = first price
    - Subsequent: EMA[today] = Price[today] × α + EMA[yesterday] × (1-α)
    where:
    - α (alpha) = 2/(n+1)
    - n = number of periods
    
    Example for n=3:
    - α = 2/(3+1) = 0.5
    - If prices are [10, 20, 30]:
      1. EMA = 10
      2. EMA = 20 × 0.5 + 10 × 0.5 = 15
      3. EMA = 30 × 0.5 + 15 × 0.5 = 22.5
    """
    if not values:
        return 0.0
        
    values = [float(v) for v in values]  # Convert to float for precise calculation
    n = len(values)
    
    if n == 1:
        return values[0]
        
    alpha = 2 / (n + 1)  # Standard EMA smoothing factor
    
    # Initialize with first value
    ema = values[0]
    
    # Apply EMA formula for each subsequent value
    for price in values[1:]:
        ema = price * alpha + ema * (1 - alpha)
        
    return round(ema, 2)  # Round to 2 decimal places


def get_config():
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
            return config.get('stats_days', 20)  # default to 20 if not specified
    except Exception as e:
        print(f"Warning: Could not read config.json, using default 20 days: {str(e)}")
        return 20


def main():
    repo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    master_path = os.path.join(repo_dir, 'Master File', 'MasterFile.csv')

    if not os.path.exists(master_path):
        print(f"Master file not found at {master_path}. Run createMaster/updateWithNewData first.")
        return

    # Get configured number of days
    stats_days = get_config()
    print(f"Calculating statistics using last {stats_days} days (or all if less)")

    df = pd.read_csv(master_path, dtype=str, low_memory=False)

    # Normalize SYMBOL column name if needed
    cols_lower = [c.strip().lower() for c in df.columns]
    if 'symbol' in cols_lower:
        idx = cols_lower.index('symbol')
        df = df.rename(columns={df.columns[idx]: 'SYMBOL'})
    else:
        # assume first column is SYMBOL
        df = df.rename(columns={df.columns[0]: 'SYMBOL'})

    # Determine date columns: all columns except SYMBOL
    date_cols = [c for c in df.columns if c != 'SYMBOL']

    # Parse and sort date columns chronologically
    parsed = []
    for c in date_cols:
        dt = _parse_date_col(c)
        parsed.append((c, dt))
    # Columns with parsed dates sorted by date, others keep original order after
    parsed_dates = [p for p in parsed if p[1] is not None]
    parsed_non = [p for p in parsed if p[1] is None]
    # Sort dates in ascending order (oldest to newest)
    parsed_dates.sort(key=lambda x: x[1])
    ordered_cols = [c for c, _ in parsed_dates] + [c for c, _ in parsed_non]
    # Print date order for verification
    if parsed_dates:
        print("\nDate columns in chronological order:")
        for col, dt in parsed_dates:
            print(f"  {col}: {dt.strftime('%d-%b-%Y')}")

    # Prepare Stats folder
    stats_dir = os.path.join(repo_dir, 'Stats')
    os.makedirs(stats_dir, exist_ok=True)
    out_path = os.path.join(stats_dir, 'Statistics.csv')

    # Build stats rows
    rows = []
    for _, row in df.iterrows():
        symbol = str(row['SYMBOL']).strip()
        # Get all values first
        values = [_to_int_safe(row.get(c, 0)) for c in ordered_cols]
        
        # Take only last stats_days entries (or all if less)
        values_to_use = values[-stats_days:] if len(values) > stats_days else values
        
        # average
        avg = sum(values_to_use) / len(values_to_use) if values_to_use else 0
        
        # median
        med = median(values_to_use) if values_to_use else 0
        
        # exponential (EMA)
        ema = compute_ema(values_to_use)
        
        rows.append({
            'SYMBOL': symbol,
            'AvgVolume': round(avg, 2),
            'MedianVolume': int(med),
            'ExponentialVolume': round(ema, 2)
        })

    stats_df = pd.DataFrame(rows)
    stats_df.to_csv(out_path, index=False)
    print(f"Statistics written to: {out_path}")


if __name__ == '__main__':
    main()
