# Medical Order Pre-Audit Interception System

A real-time pre-audit system that checks medical orders against insurance review rules when doctors create prescriptions, detecting issues such as antibiotic combination violations, mutually exclusive test items, and off-label drug usage. It provides warnings and modification suggestions, shifting insurance claim rejections from post-payment to pre-payment.

## Core Modules

- **Insurance Rule Parsing Engine** (`src/rule_parser/`): Parses insurance review rules in Excel, JSON, and YAML formats
- **Order Audit Engine** (`src/audit_engine/`): Matches orders against rules, returning violation lists and modification suggestions
- **Python CLI** (`cli.py`): Command-line tool supporting batch auditing, rule management, and result export
- **TypeScript/Node.js CLI** (`cli-typescript/`): Cross-platform CLI that calls the Python engine via subprocess
- **Web Query Interface** (`web-ui/`): Visual interface for querying rules and testing order audits
- **HTTP API Service** (`src/api/`): RESTful API for frontend applications

## Tech Stack

- Python 3.10+ (rule parsing engine, audit engine, HTTP API)
- TypeScript / Node.js 16+ (CLI tools)
- FastAPI (HTTP API service)

## Installation

### Python Environment

```bash
# Clone the project
git clone <repository-url>
cd order-preaudit

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Install as editable package
pip install -e .
```

### Node.js Environment (optional, for TypeScript CLI)

```bash
cd cli-typescript
npm install
npm run build
```

## Quick Start

### 1. Batch Audit Orders

```bash
# Using Python CLI
python cli.py audit --rules data/rules/ --input data/sample_orders.csv

# Or using TypeScript CLI
node dist/index.js audit --rules-path ../data/rules/ --input ../data/sample_orders.csv
```

### 2. List All Rules

```bash
python cli.py list-rules --rules data/rules/
```

### 3. Single Order Audit

```bash
python cli.py check-order --rules data/rules/ \
  --order-json '{"order_id":"TEST001","patient_id":"P001","drugs":[{"drug_name":"头孢克肟"},{"drug_name":"甲硝唑"}]}'
```

### 4. Export Audit Report

```bash
python cli.py audit --rules data/rules/ --input data/sample_orders.csv \
  --export audit_report.html
```

## CLI Reference

### audit - Batch Audit Orders

```bash
python cli.py audit --rules <rules-path> --input <orders-file> [options]

# Options
#   -r, --rules <path>        Path to rule file or directory (required)
#   -i, --input <path>        Path to order data file CSV/JSON (required)
#   -j, --json                Output JSON format
#   -v, --verbose             Output detailed information
#   -e, --export <path>        Export report file (.csv/.json/.html)
```

### list-rules - List Rules

```bash
python cli.py list-rules --rules <rules-path> [options]

# Options
#   -r, --rules <path>        Path to rule file or directory (required)
#   -j, --json                Output JSON format
#   -v, --verbose             Show rule condition details
```

### check-order - Single Order Audit

```bash
python cli.py check-order --rules <rules-path> [options]

# Options
#   -r, --rules <path>        Path to rule file or directory (required)
#   --order-json <JSON>       Inline order JSON string
#   --order-id <ID>           Find specified order in order file
#   -i, --input <path>        Order data file (used with --order-id)
#   --patient-id <ID>         Patient ID (override)
#   --patient-type <type>     Patient type (outpatient/inpatient)
#   --department <dept>       Department (override)
#   -j, --json                Output JSON format
#   -v, --verbose             Output detailed information
```

### add-rule - Add Rule

```bash
python cli.py add-rule --rules <rules-path> --rule-id <ID> --name <name> \
  --type <type> --message <violation-message> [options]

# Options
#   --condition <JSON>         Rule condition (JSON format)
#   --severity <level>         Severity level (critical/warning/info)
#   --suggestion <suggestion>  Modification suggestion
```

### remove-rule - Delete Rule

```bash
python cli.py remove-rule --rules <rules-path> --rule-id <ID>
```

### update-rule - Update Rule

```bash
python cli.py update-rule --rules <rules-path> --rule-id <ID> [options]

# Options (all optional)
#   --name <name>              New rule name
#   --type <type>              Rule type
#   --condition <JSON>         Rule condition
#   --severity <level>         Severity level
#   --message <message>        Violation message
#   --suggestion <suggestion>  Modification suggestion
#   --enabled <true/false>      Enable/disable rule
```

## Rule Writing Guide

### Rule File Format

Rules support JSON and YAML formats. Example in JSON format:

```json
{
  "rule_id": "DRUG_INTERACTION_001",
  "name": "Cephalosporin + Metronidazole Combination Limit",
  "type": "drug_interaction",
  "enabled": true,
  "severity": "critical",
  "condition": {
    "operator": "AND",
    "drugs": ["头孢", "甲硝唑"]
  },
  "message": "Combining cephalosporin antibiotics with metronidazole has compatibility contraindications, recommend adjusting medication plan",
  "suggestion": "Please select other antibiotics or separate administration"
}
```

### Rule Types

| Type | Description | Condition Fields |
|------|-------------|------------------|
| `drug_interaction` | Antibiotic combination limit | `operator`: AND/OR, `drugs`: drug name list |
| `test_mutual_exclusion` | Mutually exclusive test items | `operator`: AND/OR, `tests`: test item list |
| `indication_check` | Indication check | `department`: department, `patient_type`: visit type, `diagnosis`: diagnosis requirements |
| `dosage_limit` | Dosage limit | `drug_name`: drug name, `max_single_dose`: max single dose, `max_daily_dose`: max daily dose |

### Severity Levels

- `critical`: Serious violation, may lead to insurance rejection
- `warning`: Warning, needs attention
- `info`: Informational

## Architecture

```
order-preaudit/
├── src/
│   ├── rule_parser/         # Rule parsing engine
│   │   ├── models.py        # Data models (Rule, RuleSet, Violation)
│   │   ├── excel_reader.py  # Excel rule file parser
│   │   ├── json_loader.py   # JSON rule file parser
│   │   └── yaml_loader.py   # YAML rule file parser
│   ├── audit_engine/        # Audit engine
│   │   ├── engine.py        # Core audit logic
│   │   ├── severity_scorer.py # Severity scoring
│   │   ├── context.py      # Audit context management
│   │   ├── handlers/       # Rule type handlers
│   │   └── exporters/       # Report exporters
│   └── api/                 # HTTP API service
│       └── app.py           # FastAPI application
├── cli-typescript/          # TypeScript CLI
│   ├── src/
│   │   ├── commands/        # CLI subcommands
│   │   ├── services/       # Python engine wrapper
│   │   └── utils/          # Report formatting
│   └── dist/                # Compiled output
├── web-ui/                  # Web visualization interface
│   ├── components/          # Frontend components
│   ├── services/           # API call layer
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── data/
│   ├── rules/              # Rule files directory
│   └── sample_orders.csv   # Sample order data
├── cli.py                  # Python CLI entry point
├── setup.py                # Python package setup
└── requirements.txt       # Python dependencies
```

### Data Flow

1. **Rule Loading**: Rule parser reads rules from JSON/YAML/Excel files and converts them to internal models
2. **Order Input**: CLI/Web UI receives order data (CSV/JSON)
3. **Rule Matching**: Audit engine calls corresponding handlers based on rule types
4. **Violation Output**: Returns violation list with severity and modification suggestions
5. **Report Export**: Supports CSV/JSON/HTML format export

## Start API Service (Optional)

```bash
# Start FastAPI service
cd order-preaudit
uvicorn src.api.app:app --reload --port 8000

# Access API documentation
# http://localhost:8000/docs
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
