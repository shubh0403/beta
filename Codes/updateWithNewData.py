"""
updateWithNewData.py

Reads the master SYMBOL list from '../Master File/MasterFile.csv' and aligns rows from a new input CSV
by SYMBOL. Produces 'MasterFile_updated.csv' in the 'Master File' folder with rows in the exact master order.

Usage (CLI):
    python updateWithNewData.py <path-to-new-csv>

If no CLI arg provided, the script will prompt for the path.
"""
import os
import sys
import pandas as pd
import re
import shutil
import glob
from datetime import datetime


def _parse_date(date_str: str) -> datetime:
    """Convert date string from filename format to datetime object."""
    try:
        return datetime.strptime(date_str, "%d-%b-%Y")
    except ValueError as e:
        print(f"Warning: Could not parse date {date_str}: {e}")
        return datetime.min


def _sort_columns_by_date(df: pd.DataFrame) -> pd.DataFrame:
    """Sort columns chronologically, keeping SYMBOL first."""
    if len(df.columns) <= 2:  # SYMBOL + 0/1 date column
        return df
    
    # Separate SYMBOL and date columns
    date_cols = [col for col in df.columns if col != 'SYMBOL']
    
    # Sort date columns chronologically
    sorted_date_cols = sorted(date_cols, key=_parse_date)
    
    # Reconstruct column order with SYMBOL first
    new_cols = ['SYMBOL'] + sorted_date_cols
    return df[new_cols]


def _cleanup_old_files(master_dir: str) -> None:
    """Clean up old master and backup files.
    
    - Keeps only the most recent backup in backupfile folder
    - Removes any MasterFile.csv found in Data folder
    """
    # Clean old backups, keep only most recent
    backup_dir = os.path.join(master_dir, 'backupfile')
    if os.path.exists(backup_dir):
        backup_files = glob.glob(os.path.join(backup_dir, 'MasterFile_backup_*.csv'))
        if len(backup_files) > 1:
            # Sort by modification time, newest first
            backup_files.sort(key=os.path.getmtime, reverse=True)
            # Keep the first (newest) file, delete the rest
            for old_file in backup_files[1:]:
                try:
                    os.remove(old_file)
                    print(f"Cleaned up old backup: {os.path.basename(old_file)}")
                except Exception as e:
                    print(f"Warning: Could not delete old backup {old_file}: {e}")

    # Clean any MasterFile.csv in Data folder
    data_dir = os.path.join(os.path.dirname(master_dir), 'Data')
    if os.path.exists(data_dir):
        old_master = os.path.join(data_dir, 'MasterFile.csv')
        if os.path.exists(old_master):
            try:
                os.remove(old_master)
                print(f"Cleaned up old master file from Data folder")
            except Exception as e:
                print(f"Warning: Could not delete old master in Data folder: {e}")


def _read_csv_ensure_symbol(path: str) -> pd.DataFrame:
    """Read CSV and ensure first column is named 'SYMBOL'.

    If a 'SYMBOL' header exists (case-insensitive) it is normalized to 'SYMBOL'.
    Otherwise the file is re-read without headers and first column is named 'SYMBOL'.
    """
    df = pd.read_csv(path, dtype=str, low_memory=False)
    cols_lower = [c.strip().lower() for c in df.columns]
    if 'symbol' in cols_lower:
        idx = cols_lower.index('symbol')
        df = df.rename(columns={df.columns[idx]: 'SYMBOL'})
        return df
    # read without header
    df = pd.read_csv(path, dtype=str, header=None, low_memory=False)
    names = ['SYMBOL'] + [f'COL_{i}' for i in range(1, df.shape[1])]
    df.columns = names
    return df

MASTER_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Master File'))
MASTER_FILE = os.path.join(MASTER_DIR, 'MasterFile.csv')
# We will overwrite the existing master file in place
OUTPUT_FILE = MASTER_FILE


def update_with_new_data(input_csv_path: str, master_csv_path: str = MASTER_FILE, output_path: str = OUTPUT_FILE):
    """Align rows from input_csv to master SYMBOL order and save the result.

    Contract:
    - Inputs: path to new CSV (contains a 'SYMBOL' column), path to master CSV (has 'SYMBOL' column)
    - Output: CSV saved at output_path with rows ordered as master SYMBOL list. Missing matches will be NaN.
    - Error modes: raises FileNotFoundError if files missing; prints helpful messages otherwise.
    """
    if not os.path.exists(master_csv_path):
        raise FileNotFoundError(f"Master file not found at: {master_csv_path}")
    if not os.path.exists(input_csv_path):
        raise FileNotFoundError(f"Input file not found at: {input_csv_path}")

    # Clean up old files first
    master_dir = os.path.dirname(master_csv_path)
    _cleanup_old_files(master_dir)

    # Backup existing master file (if present)
    if os.path.exists(master_csv_path):
        backup_dir = os.path.join(master_dir, 'backupfile')
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = f"MasterFile_backup_{ts}.csv"
        backup_path = os.path.join(backup_dir, backup_name)
        shutil.copy2(master_csv_path, backup_path)
        print(f"Created backup: {backup_name}")

    # Read master and new data robustly (handles missing headers where SYMBOL is absent)
    master_df = _read_csv_ensure_symbol(master_csv_path)
    new_df = _read_csv_ensure_symbol(input_csv_path)

    # Sanitize column names to remove stray newlines/carriage returns and trim spaces
    cleaned_cols = [c.replace('\n', ' ').replace('\r', ' ').strip() for c in new_df.columns]
    new_df.columns = cleaned_cols

    # Prepare new data indexed by SYMBOL
    new_indexed = new_df.set_index('SYMBOL')

    # Reindex new data to master SYMBOL order (this preserves order and fills unmatched with NaN)
    master_symbols = master_df['SYMBOL'].astype(str).tolist()
    aligned = new_indexed.reindex(master_symbols)
    aligned = aligned.reset_index()

    # Ensure SYMBOL column is first and matches master order exactly
    # Save to output
    # Create output dir if needed (master dir should already exist but be defensive)
    out_dir = os.path.dirname(output_path)
    if not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    # At this point 'aligned' contains all columns from the new file for master SYMBOL order.
    # The user requested only the 'FINAL QUANTITY' column from the input be copied into the master
    # as a separate column. We'll extract that column and add it to the master. We'll name the
    # new column using a token from the input filename (date-like) to avoid collisions when
    # running multiple updates.

    # Helper to find the FINAL QUANTITY column in a flexible way
    def _normalize(s: str) -> str:
        return re.sub(r'[^a-z0-9]', '', s.lower())

def _normalize(s: str) -> str:
    """Normalize string for comparison by removing non-alphanumeric chars and converting to lowercase."""
    return re.sub(r'[^a-z0-9]', '', s.lower())


def _validate_and_clean_quantity(val: str) -> tuple[str, bool]:
    """Clean and validate quantity values.
    Returns:
        tuple: (cleaned_value, is_valid)
        - cleaned_value: Numeric string with only digits
        - is_valid: True if original value was a proper number or valid placeholder
    """
    if pd.isna(val):
        return '0', True
    
    val_str = str(val).strip()
    if val_str in ['-', '', ' ']:
        return '0', True
        
    # Check if it's a properly formatted number (allows commas)
    # Valid: "1,234", "1234", "0", but not "1,23,4" or "12.34.5"
    clean_val = val_str.replace(',', '')
    if not re.match(r'^\d+$', clean_val):
        return '0', False
        
    return clean_val, True

def _analyze_data_quality(df: pd.DataFrame, col_name: str) -> dict:
    """Analyze quality of FINAL QUANTITY data in a specific column.
    Returns statistics about data distribution and potential issues.
    """
    quantities = df[col_name].astype(str)
    total_rows = len(quantities)
    
    stats = {
        'total_entries': total_rows,
        'zero_values': len(quantities[quantities == '0']),
        'unique_values': len(quantities.unique()),
        'invalid_formats': 0,
        'max_value': 0,
        'min_nonzero': float('inf'),
    }
    
    invalid_examples = []
    for val in quantities:
        cleaned, is_valid = _validate_and_clean_quantity(val)
        if not is_valid:
            stats['invalid_formats'] += 1
            if len(invalid_examples) < 5:  # Keep up to 5 examples
                invalid_examples.append(val)
        else:
            num_val = int(cleaned)
            stats['max_value'] = max(stats['max_value'], num_val)
            if num_val > 0:
                stats['min_nonzero'] = min(stats['min_nonzero'], num_val)
    
    if stats['min_nonzero'] == float('inf'):
        stats['min_nonzero'] = 0
        
    stats['invalid_examples'] = invalid_examples
    return stats


def update_with_new_data(input_csv_path: str, master_csv_path: str = MASTER_FILE, output_path: str = OUTPUT_FILE):
    """Align rows from input_csv to master SYMBOL order and save the result."""
    if not os.path.exists(master_csv_path):
        raise FileNotFoundError(f"Master file not found at: {master_csv_path}")
    if not os.path.exists(input_csv_path):
        raise FileNotFoundError(f"Input file not found at: {input_csv_path}")

    # Clean up old files first
    master_dir = os.path.dirname(master_csv_path)
    _cleanup_old_files(master_dir)

    # Backup existing master file (if present)
    if os.path.exists(master_csv_path):
        backup_dir = os.path.join(master_dir, 'backupfile')
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = f"MasterFile_backup_{ts}.csv"
        backup_path = os.path.join(backup_dir, backup_name)
        shutil.copy2(master_csv_path, backup_path)
        print(f"Created backup: {backup_name}")

    # Read master and new data robustly (handles missing headers where SYMBOL is absent)
    master_df = _read_csv_ensure_symbol(master_csv_path)
    new_df = _read_csv_ensure_symbol(input_csv_path)

    # Sanitize column names to remove stray newlines/carriage returns and trim spaces
    cleaned_cols = [c.replace('\n', ' ').replace('\r', ' ').strip() for c in new_df.columns]
    new_df.columns = cleaned_cols

    target_norm = _normalize('FINAL QUANTITY')
    found_col = None
    for c in new_df.columns:
        if _normalize(c) == target_norm:
            found_col = c
            break

    if found_col is None:
        raise ValueError(f"Could not find a 'FINAL QUANTITY' column in input. Available columns: {list(new_df.columns)}")

    # Extract and clean the final quantities
    final_qty_series = pd.Series([_validate_and_clean_quantity(v)[0] 
                                for v in new_df[found_col]], index=new_df['SYMBOL'])

    # Extract date from input filename to use as column name
    base = os.path.basename(input_csv_path)
    m = re.search(r"(\d{1,2}-[A-Za-z]+-\d{4})", base)
    if m:
        new_master_col = m.group(1)  # Use date directly as column name
    else:
        # Fallback if no date found
        date_token = re.sub(r'[^0-9A-Za-z]', '_', os.path.splitext(base)[0])
        new_master_col = date_token

    # Append any symbols present in the input but missing in the master
    input_symbols = set(final_qty_series.index.astype(str))
    master_symbols = set(master_df['SYMBOL'].astype(str))
    to_add = sorted(input_symbols - master_symbols)
    if to_add:
        rows = []
        # For new rows, fill existing (non-SYMBOL) columns with 0
        other_cols = [c for c in master_df.columns if c != 'SYMBOL']
        for s in to_add:
            row = {'SYMBOL': s}
            for oc in other_cols:
                row[oc] = '0'
            rows.append(row)
        if rows:
            add_df = pd.DataFrame(rows)
            master_df = pd.concat([master_df, add_df], ignore_index=True)

    # Ensure SYMBOL values are strings
    master_df['SYMBOL'] = master_df['SYMBOL'].astype(str)

    # Validate unique dates - check if this date's data is already present
    if new_master_col in master_df.columns:
        raise ValueError(f"Data for date {new_master_col} already exists in the master file. "
                       f"Please check the input file or remove the existing column first.")

    # Analyze symbol coverage and data quality
    master_symbols = set(master_df['SYMBOL'].astype(str))
    input_symbols = set(final_qty_series.index.astype(str))
    
    # Symbol coverage analysis
    new_symbols = input_symbols - master_symbols
    missing_symbols = master_symbols - input_symbols
    matching_symbols = master_symbols.intersection(input_symbols)
    
    print("\nSymbol Coverage Analysis:")
    print(f"  Total symbols in master: {len(master_symbols)}")
    print(f"  Total symbols in input:  {len(input_symbols)}")
    print(f"  Matching symbols:        {len(matching_symbols)}")
    
    if new_symbols:
        print(f"\nNew symbols in input ({len(new_symbols)}):")
        for sym in sorted(new_symbols):
            qty = final_qty_series[sym]
            print(f"  + {sym:<10} (Quantity: {qty})")
    
    if missing_symbols:
        print(f"\nSymbols missing from input ({len(missing_symbols)}):")
        for sym in sorted(missing_symbols):
            print(f"  - {sym}")
            
    # Data quality analysis for input quantities
    input_df = pd.DataFrame({'SYMBOL': list(final_qty_series.index), 
                           new_master_col: final_qty_series.values})
    quality_stats = _analyze_data_quality(input_df, new_master_col)
    
    print(f"\nData Quality Analysis for {new_master_col}:")
    print(f"  Total entries:     {quality_stats['total_entries']}")
    print(f"  Zero/empty values: {quality_stats['zero_values']} "
          f"({quality_stats['zero_values']*100/quality_stats['total_entries']:.1f}%)")
    print(f"  Unique values:     {quality_stats['unique_values']}")
    print(f"  Maximum quantity:  {quality_stats['max_value']}")
    print(f"  Minimum non-zero:  {quality_stats['min_nonzero']}")
    
    if quality_stats['invalid_formats'] > 0:
        print(f"\nWarning: Found {quality_stats['invalid_formats']} invalid quantity formats")
        if quality_stats['invalid_examples']:
            print("Examples of invalid formats:")
            for ex in quality_stats['invalid_examples']:
                print(f"  - '{ex}'")

    # Map the final quantity values into the master in the correct order
    master_df[new_master_col] = master_df['SYMBOL'].map(final_qty_series).fillna('0')

    # Sanitize master column names and sort chronologically
    master_df.columns = [c.replace('\n', ' ').replace('\r', ' ').strip() for c in master_df.columns]
    master_df = _sort_columns_by_date(master_df)

    # Save (overwrite) the master file
    master_df.to_csv(output_path, index=False)
    return output_path


if __name__ == '__main__':
    # CLI support
    if len(sys.argv) > 1:
        input_path = sys.argv[1]
    else:
        input_path = input('Please enter the path to the new CSV file: ').strip()

    try:
        out = update_with_new_data(input_path)
        print(f'Updated master file created at: {out}')
    except Exception as e:
        print(f'Error: {e}')
