# Cross-System Timeline Anomaly Detector

Cross-system timeline suspicious breakpoint detector - aligns orders, billing, and nursing records timelines, automatically flags suspicious breakpoints, and generates sequential contradiction reports with HTML visualization.

## Features

This tool detects suspicious breakpoints and sequential contradictions in hospital cross-system (orders, billing, nursing records) timelines.

### Core Features

- **Multi-system timeline alignment**: Aligns orders, billing, and nursing records by patient ID and timestamp
- **Breakpoint detection**: Automatically identifies suspicious breakpoints such as abnormal time intervals, missing event types, and event sequence contradictions
- **Sequential contradiction report**: Generates detailed sequential contradiction lists with remediation suggestions
- **HTML visualization**: Generates interactive timeline visualization charts with hover tooltips and zoom support

### Use Cases

- **Information Technology Dept**: Investigate cross-system data inconsistency issues
- **Medical Affairs Dept**: Medical quality monitoring and medical record review
- **Medical Insurance Office**: Verify billing and order consistency
- **Quality Control Office**: Discover timeline anomalies to assist quality control

## Tech Stack

- Python 3.8+
- pandas - Data processing
- matplotlib - Basic charting
- ruptures - Change point detection
- jinja2 - HTML template rendering
- ECharts - Timeline visualization

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --output report.html
```

### Parameter Description

| Parameter | Description | Required |
|-----------|-------------|----------|
| `--orders` | Orders CSV file path | Yes |
| `--bills` | Billing CSV file path | Yes |
| `--nursing` | Nursing records CSV file path | Yes |
| `--output` | Output report path | No (default output/report.html) |
| `--format` | Output format (html/markdown) | No (default html) |

### CSV Format Requirements

#### Orders CSV (orders)

| Column | Description | Format |
|--------|-------------|--------|
| patient_id | Patient ID | String |
| order_time | Order time | YYYY-MM-DD HH:MM:SS |
| order_type | Order type | String |
| order_content | Order content | String |

#### Billing CSV (bills)

| Column | Description | Format |
|--------|-------------|--------|
| patient_id | Patient ID | String |
| bill_time | Billing time | YYYY-MM-DD HH:MM:SS |
| item_name | Item name | String |
| amount | Amount | Numeric |

#### Nursing Records CSV (nursing)

| Column | Description | Format |
|--------|-------------|--------|
| patient_id | Patient ID | String |
| record_time | Record time | YYYY-MM-DD HH:MM:SS |
| nurse | Nurse | String |
| content | Record content | String |

## Sample Data

The `data/` directory contains sample CSV files for testing and demonstration:

- `sample_orders.csv` - Sample orders data
- `sample_bills.csv` - Sample billing data
- `sample_nursing.csv` - Sample nursing records data

## Output Report Guide

### Breakpoint Severity Levels

- **HIGH**: Severe sequential contradiction requiring immediate investigation (e.g., billing before order)
- **MEDIUM**: Abnormal time interval requiring attention
- **LOW**: Minor time deviation, usable as remediation reference

### Report Contents

1. **Summary statistics**: Event counts per system, total breakpoints, severity distribution
2. **Breakpoint list**: Detailed information for each suspicious breakpoint
3. **Remediation suggestions**: Handling suggestions for each breakpoint type
4. **Timeline visualization**: Interactive HTML timeline chart

## Project Structure

```
cross-system-timeline-anomaly-detector/
├── README.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
├── config.py
├── main.py
├── data/
│   ├── sample_orders.csv
│   ├── sample_bills.csv
│   └── sample_nursing.csv
├── src/
│   ├── __init__.py
│   ├── models.py
│   ├── loaders.py
│   ├── aligner.py
│   ├── detector.py
│   ├── rules.py
│   ├── reporter.py
│   ├── visualizer.py
│   ├── validator.py
│   ├── stats.py
│   └── config_manager.py
└── templates/
    └── report.html
```

## Configuration

Default configuration is defined in `config.py`, supporting the following parameters:

- `time_window`: Time window size (seconds) for event correlation
- `gap_threshold`: Time interval anomaly threshold (seconds)
- `severity_thresholds`: Time interval thresholds for each severity level

Custom YAML configuration file can be specified via `--config`.

## Advanced Usage

### Filter by Patient ID

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --filter P001 \
  --filter P002
```

### Filter by Severity

```bash
# Show only high-risk breakpoints
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --only-critical

# Show medium risk and above
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --min-severity MEDIUM
```

### Output Both HTML and Markdown

```bash
python main.py \
  --orders data/sample_orders.csv \
  --bills data/sample_bills.csv \
  --nursing data/sample_nursing.csv \
  --format both \
  --output report
```

### Custom Date Format and Encoding

```bash
python main.py \
  --orders data/orders.csv \
  --bills data/bills.csv \
  --nursing data/nursing.csv \
  --date-format "%Y/%m/%d %H:%M:%S" \
  --encoding "gbk"
```

### Verbose Output Mode

```bash
# Regular verbose
python main.py -v ...

# More verbose (show data loading details)
python main.py -vv ...
```

## FAQ

**Q: Getting "Patient ID does not exist"?**
A: Ensure patient IDs exist in all three CSV files. You can use `--filter` to specify a single patient for debugging:
```bash
python main.py --orders orders.csv --bills bills.csv --nursing nursing.csv --filter P001
```

**Q: How to handle large datasets?**
A: Consider batch processing or use `--filter` to specify particular patients. After outputting `report.html`, use browser Ctrl+F for quick navigation.

**Q: What output formats are supported?**
A: Currently supports HTML (default), Markdown, and `both` for simultaneous output of both formats.

**Q: What do HIGH/MEDIUM/LOW in the report mean?**
A: HIGH indicates severe sequential contradiction, such as billing time earlier than order time, requiring immediate investigation; MEDIUM indicates abnormal time intervals requiring attention; LOW indicates minor time deviation usable as remediation reference.

**Q: Why do some patients have breakpoints while others don't display?**
A: Patients with no anomalies after timeline alignment will not appear in the breakpoint list - this is normal behavior.

**Q: Can CSV files be partially provided?**
A: Yes. The program allows providing 1 or 2 CSV files (using any combination of `--orders`, `--bills`, or `--nursing`), but it is recommended to provide at least 2 or more to discover cross-system contradictions.

## Troubleshooting

### Error Messages and Handling

| Error Message | Cause | Solution |
|--------------|-------|----------|
| `FileNotFoundError: file specified by --orders does not exist` | Incorrect orders CSV path | Check file path, use absolute path |
| `ValueError: At least one input file must be specified` | No CSV provided | Provide at least one of `--orders`, `--bills`, or `--nursing` |
| `ParserError: Error tokenizing data` | CSV format error | Check for illegal characters or inconsistent column counts |
| `No event data loaded` | All CSVs empty or date format mismatch | Check file contents, confirm `--date-format` matches file date format |
| `UnicodeDecodeError` | File encoding not UTF-8 | Use `--encoding` parameter to specify correct encoding |

### Date Format Issues

The default date format is `%Y-%m-%d %H:%M:%S` (e.g., `2024-01-15 14:30:00`).

If your CSV files use a different format, specify it via `--date-format`:

| Actual Format | --date-format Parameter |
|--------------|-------------------------|
| `2024/01/15 14:30:00` | `%Y/%m/%d %H:%M:%S` |
| `2024-01-15T14:30:00` | `%Y-%m-%dT%H:%M:%S` |
| `01/15/2024 14:30:00` | `%m/%d/%Y %H:%M:%S` |
| `15/01/2024 14:30:00` | `%d/%m/%Y %H:%M:%S` |

### Encoding Issues

CSV files exported from hospital information systems commonly use GBK, GB2312, or GB18030 encoding. If you encounter garbled text, try:

```bash
python main.py --orders orders.csv --bills bills.csv --nursing nursing.csv --encoding "gbk"
```

Common encoding parameter values: `utf-8-sig` (default), `gbk`, `gb2312`, `gb18030`.

### Inaccurate Breakpoint Detection

Breakpoint detection relies on time interval thresholds (controlled by `gap_threshold` in `config.py`). If adjustment is needed, modify the configuration file or wait for CLI parameter override support in future versions.

### HTML Report Won't Open

- Ensure using a modern browser (Chrome, Firefox, Edge)
- Some security software may block JavaScript in local HTML files - try uploading the report to a server or adding trust

## License

MIT License
