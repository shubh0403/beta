import pandas as pd
import os
import shutil
import glob
from datetime import datetime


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
    """Read a CSV and ensure the first column is named 'SYMBOL'.

    If the file already has a 'SYMBOL' header (case-insensitive), that column is used.
    Otherwise the file is re-read without headers and the first column is named 'SYMBOL'.
    This avoids treating the first data row as header when files have no header row.
    """
    # Try reading with header
    df = pd.read_csv(path, dtype=str, low_memory=False)
    cols_lower = [c.strip().lower() for c in df.columns]
    if 'symbol' in cols_lower:
        # normalize the column name to exactly 'SYMBOL'
        idx = cols_lower.index('symbol')
        df = df.rename(columns={df.columns[idx]: 'SYMBOL'})
        return df

    # Fallback: read without header and set first column name to SYMBOL
    df = pd.read_csv(path, dtype=str, header=None, low_memory=False)
    # create column names: SYMBOL, C1, C2, ...
    names = ['SYMBOL'] + [f'COL_{i}' for i in range(1, df.shape[1])]
    df.columns = names
    return df

def create_master_file():
    # Ask for input file path
    file_path = input("Please enter the path to your CSV file: ")
    
    # Check if file exists
    if not os.path.exists(file_path):
        print("Error: File does not exist!")
        return
    
    try:
        # Read the CSV file and ensure we have a 'SYMBOL' first column
        df = _read_csv_ensure_symbol(file_path)

        # Get the SYMBOL column (first column)
        if 'SYMBOL' in df.columns and len(df['SYMBOL']) > 0:
            first_column = df['SYMBOL']

            # Sort the values alphabetically (drop NaN)
            sorted_values = sorted(pd.Series(first_column).dropna().unique())

            # Create a new dataframe with sorted values
            new_df = pd.DataFrame(sorted_values, columns=['SYMBOL'])
            
            # Create Master File directory in the same parent directory as input file
            parent_dir = os.path.dirname(os.path.dirname(file_path))
            master_dir = os.path.join(parent_dir, 'Master File')
            
            # Create the directory if it doesn't exist
            if not os.path.exists(master_dir):
                os.makedirs(master_dir)
            
            # Set output path in the Master File directory
            output_path = os.path.join(master_dir, 'MasterFile.csv')
            
            # Clean up old files first
            _cleanup_old_files(master_dir)
            
            # Backup previous master if exists
            if os.path.exists(output_path):
                backup_dir = os.path.join(master_dir, 'backupfile')
                os.makedirs(backup_dir, exist_ok=True)
                ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_name = f"MasterFile_backup_{ts}.csv"
                backup_path = os.path.join(backup_dir, backup_name)
                shutil.copy2(output_path, backup_path)
                print(f"Created backup: {backup_name}")
            
            # Save to new CSV file (overwrite)
            new_df.to_csv(output_path, index=False)
            print(f"Master file created successfully at: {output_path}")
            
        else:
            print("Error: The CSV file is empty!")
            
    except Exception as e:
        print(f"An error occurred: {str(e)}")

if __name__ == "__main__":
    create_master_file()
