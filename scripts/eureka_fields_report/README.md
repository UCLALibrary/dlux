# Eureka CSV Fields Report

A basic Python script that scans the CSV files in your local Eureka repo and builds a report. For each column name found across all files, it shows how many files use that column, how many non-empty values it contains, how many distinct values exist, the length of the longest value, and whether it uses the multi-value delimiter.


# Requirements

- Python 3.10+
- [`chardet`](https://pypi.org/project/chardet/) for encoding detection

## Installation

Clone the Eureka repository:

```bash
git clone https://github.com/UCLALibrary/eureka.git
```

Dependency:
```
pip install -r requirements.txt
```

## Usage

Run:
   ```
   python eureka_fields_report.py --repo_path /path/to/your/eureka/repo
   ```
- `--repo_path` is required. If it is omitted, the script exits with an error message.


Show Help
```
python eureka_fields_report.py --help
```

## Configuration

Two settings are at the top of the script:

- **`SCAN_DIRS`**: the folder names to scan within eureka. Add or remove folder names as needed. 
  - Currently set to scan: `checked_out`, `in_progress`, `done`, and `metadata_reload`.
  - Files in other folders are ignored.
- **`DELIM`**: the multi-value delimiter to look for inside cells. 
  - Currently set to: `|~|`.

## Output

Two files are created in the `reports` folder:

### 1. `eureka_fields.csv`

One row per unique field name, with these columns:

- `field_name`: The exact column name as it appears in the CSV headers
- `files_with_field`: For each column name, how many files had that column
- `non_empty_values`: For each column name, how many cells had values.
- `distinct_values`: For each column name, count how many distinct values
- `max_value_length`: For each column name, the length of the longest value seen
- `uses_delimiter`: For each column name, "yes" if any value contains the `|~|` delimiter

### 2. `eureka_files.json`

A JSON file that maps each field name to a sorted list of file paths where that field appears.


## Areas for improvement

- **Row length mismatches**. If a row has fewer cells than the header, the missing
  ones just count as empty. Extra cells get silently dropped. No warning right
  now.
