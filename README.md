# Intelligent Trade Finance

A multi-agent pipeline that automates **documentary-credit examination and settlement routing** for trade finance operations. The system ingests a Trade Bundle (Letter of Credit, bill of lading, commercial invoice, packing list, certificate of origin), runs a six-agent examination workflow, and produces SWIFT-ready message drafts plus a transparent, auditable decision trail.

The pipeline is fully **deterministic**: re-running with identical inputs yields identical decisions and artifacts. It runs end-to-end **without any API key**; an Anthropic API key is optional and only enables Claude-assisted reasoning on top of the deterministic rule engine.

---

## What it does

```
Intake → Extraction → UCP 600 + Cross-Doc Matching → Sanctions Screening → Triage → Persist
```

| Agent | Role |
|-------|------|
| **A — Document Intake & Context** | Classifies documents, builds the context packet (L/C terms, parties, shipment), assembles the evidence index, applies risk heuristics. |
| **B — Field Extraction** | Extracts structured fields from born-digital PDFs with confidence scoring and a synthetic-data fallback; flags low-confidence fields for manual review. |
| **C & D — UCP 600 & Cross-Doc Matching** | Validates presentation period, expiry, partial shipment, transhipment and amount rules; checks cross-document consistency of parties, descriptions, quantities and ports. |
| **E — Sanctions Screening** | Screens parties, vessels and jurisdictions against synthetic OFAC/EU/UN-style lists, plus PEP and dual-use goods checks. |
| **H — Exception Triage & Orchestration** | Merges, deduplicates and prioritises findings, then issues a rule-based decision: **HONOUR**, **REFUSE**, **REVIEW**, or **FREEZE**. |

### Run artifacts (written to `runs/<bundle_id>/`)

- `extracted_docs.json` — all document fields with confidence and page references
- `ucp_result.json` — UCP 600 compliance findings
- `match_result.json` — cross-document consistency check
- `discrepancies.md` — discrepancy list with severity and evidence
- `sanctions_screen.json` — screening results with hit evidence
- `swift_draft.txt` — MT700 / MT752 / MT734 message draft
- `audit_log.md` — step-by-step agent trace
- `metrics.json` — throughput, extraction accuracy, discrepancy rates
- `context.json`, `final_decision.json` — context packet and final decision

---

## Technical stack

- **Language:** Python 3.10+
- **LLM (optional):** Claude Sonnet 4 (Anthropic) for field extraction, reasoning and decision support
- **Orchestration:** LangGraph
- **Vector database:** ChromaDB
- **Embeddings:** sentence-transformers (`all-MiniLM-L6-v2`), with a deterministic fallback embedder
- **Validation:** Pydantic
- **Configuration & policies:** YAML + PyYAML
- **PDF processing:** PyMuPDF + pdfplumber
- **Fuzzy matching:** RapidFuzz
- **Data processing:** pandas
- **UI:** Streamlit
- **Visualization:** Plotly
- **Testing:** pytest
- **Code quality:** black + ruff

---

## Project structure

```
intelligent-trade-finance/
├── app/
│   └── streamlit_app.py          # Streamlit dashboard + Plotly visualizations
├── config/
│   ├── policy.yaml               # tolerances, thresholds, decision flags
│   ├── ucp_rules.yaml            # UCP 600 rule definitions
│   └── sanctions_lists.yaml      # synthetic OFAC/EU/UN lists
├── data/
│   ├── generate_bundles.py       # builds the 9 test bundles (PDFs + manifests)
│   └── bundles/                  # generated trade bundles
├── src/trade_finance/
│   ├── agents/                   # intake, extraction, compliance, sanctions, triage
│   ├── utils/                    # pdf, matching, swift helpers
│   ├── schemas.py                # Pydantic models
│   ├── config.py                 # YAML config loaders
│   ├── llm.py                    # optional Anthropic client
│   ├── vectorstore.py            # ChromaDB rule retrieval
│   ├── bundles.py                # Trade Bundle loader
│   ├── run_context.py            # run directory + audit handling
│   └── pipeline.py               # LangGraph orchestration
├── tests/                        # pytest suite
├── runs/                         # run artifacts (generated)
├── run_demo.py                   # one-command CLI demo
├── requirements.txt
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Setup

You need **Python 3.10 or newer**.

```bash
# 1. (recommended) create and activate a virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. generate the test trade bundles (creates data/bundles/)
python data/generate_bundles.py
```

> **Note on embeddings:** `sentence-transformers` (and its PyTorch dependency) is large. If it is not installed or fails to load, the system automatically falls back to a deterministic hashing embedder, so the pipeline still runs and stays reproducible.

### Optional: enable Claude reasoning

Copy `.env.example` to `.env` and add your key:

```bash
cp .env.example .env
# edit .env:
# ANTHROPIC_API_KEY=sk-ant-...
# ANTHROPIC_MODEL=claude-sonnet-4-20250514
```

Without a key, the system runs fully on its deterministic rule engine.

---

## Run

### One-command demo (CLI)

Run all nine scenarios and print decisions, metrics and discrepancies:

```bash
python run_demo.py
```

Run a single bundle:

```bash
python run_demo.py --bundle 02_bl_after_expiry
python run_demo.py --list                 # list available bundles
python run_demo.py --bundle 06_sanctions_vessel_flag --json
```

Artifacts for every run are written under `runs/<bundle_id>/`.

### Streamlit dashboard

```bash
streamlit run app/streamlit_app.py
```

Open <http://localhost:8501>. The dashboard shows the portfolio view (decision distribution, severity mix, extraction-accuracy vs. risk, throughput) and a per-bundle drill-down with discrepancies, extracted fields, UCP findings, matching, sanctions, the SWIFT draft and the audit log.

### Tests

```bash
pytest
```

### Code quality

```bash
black .
ruff check .
```

---

## Test scenarios

| Bundle | Scenario | Expected decision |
|--------|----------|-------------------|
| `01_clean_compliant` | All documents compliant | HONOUR |
| `02_bl_after_expiry` | Bill of lading dated after L/C expiry | REFUSE |
| `03_amount_over_tolerance` | Invoice exceeds L/C value by 0.3% (zero tolerance) | REFUSE |
| `04_partial_shipment_prohibited` | Partial shipment where L/C prohibits it | REFUSE |
| `05_beneficiary_name_variation` | Slight beneficiary name variation (fuzzy match) | REVIEW |
| `06_sanctions_vessel_flag` | Sanctions hit on vessel flag state | FREEZE |
| `07_late_presentation` | Presentation past the 21-day rule | REFUSE |
| `08_low_ocr_confidence` | Low confidence on invoice amount field | REVIEW |
| `09_clean_sight_lc` | Clean sight L/C, all documents in order | HONOUR |

---

## Configurability

All thresholds live in `config/`. Editing them changes decisions without touching code — for example, raising `amount.tolerance_pct` in `policy.yaml` will let `03_amount_over_tolerance` pass, and adjusting `matching.name_auto_accept` changes how `05_beneficiary_name_variation` is routed. This demonstrates policy-driven behaviour and regional/organisational customisation.
