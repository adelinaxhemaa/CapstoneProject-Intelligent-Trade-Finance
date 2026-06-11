# Capstone Project Intelligent Trade Finance

This project setup covers the first foundation task only: project structure, Trade Bundle format, manifest file, and a basic Intake Agent for run management.

## Project Structure

```text
trade-finance-ai/
├── agents/
│   ├── __init__.py
│   └── intake_agent.py
├── parsers/
│   └── __init__.py
├── schemas/
│   ├── context_packet.schema.json
│   └── manifest.schema.json
├── data/
│   └── sample_bundle_001/
│       ├── manifest.yaml
│       ├── lc.pdf
│       ├── invoice.pdf
│       ├── bill_of_lading.pdf
│       ├── packing_list.pdf
│       └── certificate_origin.pdf
├── runs/
├── tests/
│   ├── __init__.py
│   └── test_intake_agent.py
├── main.py
├── requirements.txt
└── README.md
```

## Trade Bundle Format

Each trade bundle is stored inside `data/` as its own folder. Every bundle must include a `manifest.yaml` file describing the documents inside the bundle.

Example:

```text
data/sample_bundle_001/
├── manifest.yaml
├── lc.pdf
├── invoice.pdf
├── bill_of_lading.pdf
├── packing_list.pdf
└── certificate_origin.pdf
```

## manifest.yaml Example

```yaml
bundle_id: sample_bundle_001
bundle_name: Sample Trade Finance Bundle 001
created_for: Capstone Project Intelligent Trade Finance
version: 1.0

documents:
  - type: letter_of_credit
    file: lc.pdf
    required: true
  - type: commercial_invoice
    file: invoice.pdf
    required: true
  - type: bill_of_lading
    file: bill_of_lading.pdf
    required: true
  - type: packing_list
    file: packing_list.pdf
    required: true
  - type: certificate_of_origin
    file: certificate_origin.pdf
    required: true
```

## Intake Agent

The Intake Agent performs the initial setup workflow:

1. Reads `manifest.yaml` from a selected trade bundle.
2. Checks whether each listed document exists.
3. Creates a new run ID, such as `run_001`.
4. Creates a run folder inside `runs/`.
5. Saves `context_packet.json` inside the run folder.

## Run Locally

Install dependencies:

```bash
pip install -r requirements.txt
```

Run intake for the sample bundle:

```bash
python main.py --bundle sample_bundle_001
```

## Output Example

```json
{
  "run_id": "run_001",
  "bundle_id": "sample_bundle_001",
  "documents_found": [
    "lc.pdf",
    "invoice.pdf",
    "bill_of_lading.pdf",
    "packing_list.pdf",
    "certificate_origin.pdf"
  ],
  "missing_documents": []
}
```

A full `context_packet.json` file is written to the created run folder.
