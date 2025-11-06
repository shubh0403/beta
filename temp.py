import csv
import tkinter as tk
from tkinter import filedialog

# Hide Tkinter root window
root = tk.Tk()
root.withdraw()

# Ask user to select one or more CSV files
file_paths = filedialog.askopenfilenames(title="Select CSV files", filetypes=[("CSV files", "*.csv")])

for file_path in file_paths:
    # Read original CSV
    with open(file_path, 'r', newline='', encoding='utf-8') as infile:
        reader = csv.reader(infile)
        rows = list(reader)

    # Extract 3rd column (Symbol), skip header
    symbols = [row[2] for row in rows[1:] if len(row) > 2]

    # Overwrite original file with cleaned data
    with open(file_path, 'w', newline='', encoding='utf-8') as outfile:
        writer = csv.writer(outfile)
        for symbol in symbols:
            writer.writerow([symbol])

    print(f"Overwritten: {file_path}")

print("All selected files have been updated!")
