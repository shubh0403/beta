"""
update_config.py

Updates the configuration settings for stats calculation.
Currently supports updating the number of days for statistics calculation.

Usage:
    python update_config.py <days>
    
Example:
    python update_config.py 30  # Updates to calculate stats for last 30 days
"""
import sys
import json
import os

def main():
    if len(sys.argv) != 2:
        print("Usage: python update_config.py <days>")
        print("Example: python update_config.py 30")
        return
        
    try:
        days = int(sys.argv[1])
        if days <= 0:
            print("Error: Number of days must be positive")
            return
            
        config_path = os.path.join(os.path.dirname(__file__), 'config.json')
        
        # Read existing config
        with open(config_path, 'r') as f:
            config = json.load(f)
            
        # Update days
        config['stats_days'] = days
        
        # Save updated config
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=4)
            
        print(f"Successfully updated stats calculation to use last {days} days")
        
    except ValueError:
        print("Error: Please provide a valid number for days")
    except Exception as e:
        print(f"Error updating config: {str(e)}")

if __name__ == '__main__':
    main()