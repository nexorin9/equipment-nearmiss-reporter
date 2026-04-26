# Equipment Near-Miss Self-Reporting System

Empower medical equipment to "speak" about their own abnormal signals — transforming silent device logs into actionable Near-Miss early warning reports,推送 to logistics and department staff for preventive maintenance.

## Project Overview

This system automatically detects Near-Miss (close-call) signals from medical device log data, generating intuitive "equipment self-report" style reports to help equipment and logistics departments take preventive maintenance measures before failures occur.

### Core Features

- **Multi-dimensional Anomaly Detection**: Alert frequency anomalies, component lifespan exceeded, temperature/humidity deviations, downtime frequency anomalies, error code clustering
- **Equipment Self-Report Style**: Transforms cold log data into equipment "self-report" narrative, easy for non-technical staff to understand
- **Multiple Output Formats**: Plain text, JSON structured reports, HTML visual dashboard
- **Flexible Rule Configuration**: YAML-based customizable detection thresholds
- **Pipeline Data Processing**: Read logs from standard input, compatible with jq and other pipeline tools

### Target Users

- Hospital equipment engineers
- Logistics support departments
- Medical device operations personnel
- Hospital IT department

## Tech Stack

- Python 3.10+
- Pandas (data processing)
- PyYAML (rule configuration)
- Jinja2 (template rendering)
- Chart.js (HTML visualization)

## Directory Structure

```
equipment-nearmiss-reporter/
├── src/
│   ├── __init__.py
│   ├── models.py          # Data models
│   ├── log_parser.py      # Log parser
│   ├── rules_engine.py    # Rules engine and detectors
│   ├── report_generator.py # Report generator
│   └── cli.py             # CLI entry point
├── data/
│   ├── default_rules.yaml # Default detection rules
│   ├── sample_logs.json   # Sample logs
│   └── device_registry.yaml # Device registry
├── templates/
│   └── equipment_dashboard.html # HTML dashboard template
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_rules_engine.py
│   └── test_log_parser.py
├── cli.py                 # CLI entry script
├── requirements.txt
├── README.md
├── LICENSE
└── buymeacoffee.png
```

## Quick Start

### Environment Requirements

- Python 3.10+

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Prepare Data

1. **Device Logs (JSON format)**:
```json
{
  "device_id": "DEVICE_001",
  "timestamp": "2026-04-26T10:00:00",
  "alert_count": 15,
  "component_hours": 8500,
  "temperature": 28.5,
  "humidity": 75,
  "power_status": "on",
  "error_codes": ["E001", "E002"]
}
```

2. **Rules Configuration (YAML format)**: See `data/default_rules.yaml`

3. **Device Registry (YAML format, optional)**: See `data/device_registry.yaml` — used to obtain device name, type, department and other detailed information

### Basic Usage

```bash
# Text mode
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format text

# JSON mode
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format json --output report.json

# HTML dashboard mode
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format html --output dashboard.html
```

## CLI Full Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--logs` | Yes | Device log file path (JSON format), supports glob patterns (e.g., `data/*.json`); use `-` to read from standard input |
| `--rules` | No | Rules config file path (YAML format), defaults to `data/default_rules.yaml` |
| `--device-registry` | No | Device registry file path (YAML format), used to get device details |
| `--format` | No | Output format: `text` (default) / `json` / `html` |
| `--output` | No | Output file path, prints to stdout if not specified |
| `--device-filter` | No | Device ID filter (supports regex, e.g., `DEVICE_00[1-3]`) |
| `--severity-filter` | No | Severity filter (comma-separated, e.g., `CRITICAL,WARNING`) |
| `--since` | No | Start time (ISO format, e.g., `2026-04-26T00:00:00`) |
| `--until` | No | End time (ISO format, e.g., `2026-04-26T23:59:59`) |
| `--summary` | No | Generate periodic summary: `daily` (past 24 hours) / `weekly` (past 7 days) |

### Filter Examples

```bash
# Filter by device (regex match)
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --device-filter 'DEVICE_00[1-3]'

# Filter by severity (multiple levels, comma-separated, case-insensitive)
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --severity-filter CRITICAL,WARNING

# Filter by time range
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --since "2026-04-26T00:00:00" --until "2026-04-26T23:59:59"

# Combined filter: device + severity + time
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml \
  --device-filter 'MONITOR_.*' \
  --severity-filter WARNING \
  --since "2026-04-26T00:00:00"
```

### Multi-file Processing

```bash
# Batch process all log files in directory (glob mode)
python cli.py --logs "data/*.json" --rules data/default_rules.yaml --format text

# Manually specify multiple files (supports wildcard expansion)
python cli.py --logs "data/sample_logs.json data/batch_test_report.json" --rules data/default_rules.yaml --format json --output combined_report.json
```

### Pipeline Input Mode

```bash
# Read logs from standard input
cat data/sample_logs.json | python cli.py --rules data/default_rules.yaml --format text

# Combine with jq: filter specific devices first, then generate report
jq '.[] | select(.device_id | startswith("MONITOR"))' data/sample_logs.json | \
  python cli.py --logs - --rules data/default_rules.yaml --format html --output monitor_report.html

# Combine with jq: filter time range + device type
cat data/sample_logs.json | jq '.[] | select(.timestamp >= "2026-04-26T00:00:00")' | \
  python cli.py --logs - --rules data/default_rules.yaml --severity-filter WARNING

# Pipe real-time logs from other monitoring systems
curl -s http://device-monitoring-system/api/logs | python cli.py --logs - --rules data/default_rules.yaml --format text
```

### Periodic Summary Reports

```bash
# Generate daily summary (past 24 hours)
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary daily

# Generate weekly summary (past 7 days)
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary weekly

# Output summary to file
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary daily --output daily_summary.txt
```

## Detector Reference

| Detector | Description | Threshold Example |
|----------|-------------|-------------------|
| AlertFrequencyDetector | Alert frequency anomaly | 10 times/hour |
| ComponentWearDetector | Component lifespan exceeded | 8000 hours |
| EnvironmentAnomalyDetector | Temperature/humidity deviation | Temperature ±5°C, Humidity ±15% |
| PowerCycleDetector | Downtime frequency anomaly | 3 times/10 minutes |
| ErrorCodeClusterDetector | Error code clustering | 5 types/30 minutes |

## Custom Rules

Refer to `data/custom_rules.yaml` example — copy and modify the corresponding parameters. **Supports partial override**: only specify parameters to modify, unspecified parameters use default values.

### Full Configuration Example

```yaml
# Alert frequency anomaly detection
alert_frequency:
  threshold: 8              # Alert count threshold (triggered when exceeded within window)
  window_hours: 24           # Statistics time window (hours)

# Component wear anomaly detection
component_wear:
  threshold_percent: 80.0    # Component usage time as percentage of maintenance cycle threshold

# Environment parameter anomaly detection
environment:
  temperature_min: 18.0      # Temperature lower limit (Celsius)
  temperature_max: 26.0      # Temperature upper limit (Celsius)
  humidity_min: 30.0         # Humidity lower limit (percentage)
  humidity_max: 70.0         # Humidity upper limit (percentage)

# Downtime frequency anomaly detection
power_cycle:
  threshold: 5                # Power on/off count threshold
  window_hours: 12           # Statistics time window (hours)

# Error code clustering anomaly detection
error_code_cluster:
  threshold: 3               # Error code type count threshold
  window_hours: 6            # Statistics time window (hours)
```

### Use Custom Rules

```bash
# Use custom rules file
python cli.py --logs data/sample_logs.json --rules data/custom_rules.yaml --format text
```

## License

MIT License