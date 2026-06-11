"""
Field Extraction Agent for the trade-finance pipeline.
Member 2 - branch: feature/parsing-and-extraction  (Steps 3, 4 & 5)

Step 3: detect_document_type() -> decide what each document is.
Step 4: extract_fields()       -> pull the key fields from the text.
Step 5: confidence scoring     -> attach a confidence to every field.
extract_all_documents() ties them together: parsed_docs.json -> extracted_docs.json
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

# Load .env (for USE_LLM and OPENAI_API_KEY) if python-dotenv is available.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from schemas.models import ExtractedDocument, ExtractedField, ParsedDocument
from agents.llm_extractor import extract_fields_llm, llm_available


# --- Step 3: document type detection ---------------------------------------
DOC_TYPE_SIGNATURES = {
    "letter_of_credit": ["letter of credit", "documentary credit",
                         "irrevocable credit", "l/c no", "credit no"],
    "commercial_invoice": ["commercial invoice", "invoice no", "invoice number"],
    "bill_of_lading": ["bill of lading", "b/l no", "shipped on board"],
    "packing_list": ["packing list", "net weight", "gross weight"],
    "certificate_origin": ["certificate of origin", "country of origin"],
}


def detect_document_type(text: str) -> str:
    """Pick the type whose keywords appear most often; 'unknown' if none match."""
    low = text.lower()
    best_type, best_hits = "unknown", 0
    for doc_type, keywords in DOC_TYPE_SIGNATURES.items():
        hits = sum(1 for kw in keywords if kw in low)
        if hits > best_hits:
            best_type, best_hits = doc_type, hits
    return best_type


# --- Steps 4 & 5: field extraction with confidence -------------------------
# field name -> list of search patterns, in priority order. Each pattern's
# first capture group is the value. Confidence reflects HOW it was found:
#   0.95 -> matched the primary, explicit label   (e.g. "Amount: USD 50,000")
#   0.75 -> matched a secondary / looser phrasing
#   0.00 -> not found
FIELD_LABELS = {
    "applicant":             [r"applicant\s*[:\-]\s*(.+)",
                              r"on behalf of\s*[:\-]?\s*(.+)"],
    "beneficiary":           [r"beneficiary\s*[:\-]\s*(.+)",
                              r"in favou?r of\s*[:\-]?\s*(.+)"],
    "amount":                [r"amount\s*[:\-]?\s*(?:[A-Z]{3})?\s*([\d,]+\.?\d*)",
                              r"(?:USD|EUR|GBP|JPY|CHF|CNY)\s*([\d,]+\.?\d*)"],
    "currency":              [r"\b(USD|EUR|GBP|JPY|CHF|CNY)\b"],
    "latest_shipment_date":  [r"latest shipment date\s*[:\-]?\s*([0-9A-Za-z/\-\. ]+)",
                              r"shipment.{0,15}not later than\s*[:\-]?\s*([0-9A-Za-z/\-\. ]+)"],
    "invoice_number":        [r"invoice (?:no|number)\.?\s*[:\-]?\s*([A-Za-z0-9\-/]+)"],
    "bill_of_lading_number": [r"b/?l (?:no|number)\.?\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
                              r"bill of lading (?:no|number)\.?\s*[:\-]?\s*([A-Za-z0-9\-/]+)"],
    "port_of_loading":       [r"port of loading\s*[:\-]?\s*(.+)"],
    "port_of_discharge":     [r"port of discharge\s*[:\-]?\s*(.+)"],
    "goods_description":     [r"description of goods\s*[:\-]?\s*(.+)",
                              r"goods\s*[:\-]\s*(.+)"],
}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" .:-,")


def _find_field(field: str, parsed: ParsedDocument) -> Optional[Tuple[str, float, int]]:
    """Return (value, confidence, page_number) for the first pattern that matches."""
    patterns = FIELD_LABELS.get(field, [])
    for idx, pattern in enumerate(patterns):
        for page in parsed.pages:
            m = re.search(pattern, page.text, flags=re.IGNORECASE)
            if m:
                raw = m.group(1) if m.groups() else m.group(0)
                value = _clean(raw)
                if value:
                    confidence = 0.95 if idx == 0 else 0.75
                    return value, confidence, page.page_number
    return None


def extract_fields(parsed: ParsedDocument, use_llm: bool = False) -> ExtractedDocument:
    doc_type = parsed.doc_type
    if doc_type == "unknown":
        doc_type = detect_document_type(parsed.full_text)

    fields: List[ExtractedField] = []
    for field in FIELD_LABELS:
        hit = _find_field(field, parsed)
        if hit:
            value, confidence, page = hit
            fields.append(ExtractedField(field=field, value=value, confidence=confidence,
                                         source_file=parsed.filename, page=page))
        else:
            # Always emit the field (value=None) so downstream agents get a stable shape.
            fields.append(ExtractedField(field=field, value=None, confidence=0.0,
                                         source_file=parsed.filename, page=None))

    extracted = ExtractedDocument(filename=parsed.filename, doc_type=doc_type, fields=fields)

    # Optional LLM fallback: only for fields the regex extractor missed, and only
    # if a key is configured. Regex stays primary so deterministic fields are kept.
    if use_llm and llm_available():
        missing = [f.field for f in extracted.fields if f.value is None]
        if missing:
            llm_values = extract_fields_llm(parsed.full_text)
            for f in extracted.fields:
                if f.value is None and llm_values.get(f.field):
                    f.value = llm_values[f.field]
                    f.confidence = 0.85          # LLM-derived (no page/evidence pointer)
                    f.source_file = parsed.filename
    return extracted


def extract_all_documents(
    parsed_path: str | Path = "runs/run_001/parsed_docs.json",
    output_path: str | Path = "runs/run_001/extracted_docs.json",
    use_llm: bool | None = None,
) -> List[ExtractedDocument]:
    """Read parsed_docs.json, run detection + extraction, save extracted_docs.json.

    use_llm: None -> auto (on if USE_LLM=1 env var is set), or pass True/False.
    """
    if use_llm is None:
        use_llm = os.getenv("USE_LLM") == "1"

    data = json.loads(Path(parsed_path).read_text())
    parsed_docs = [ParsedDocument(**d) for d in data]

    extracted = [extract_fields(p, use_llm=use_llm) for p in parsed_docs]

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps([d.model_dump() for d in extracted], indent=2, ensure_ascii=False)
    )
    mode = "regex + LLM fallback" if (use_llm and llm_available()) else "regex only"
    print(f"[extraction] mode: {mode}")
    for d in extracted:
        found = sum(1 for f in d.fields if f.value)
        print(f"[extraction] {d.filename} [{d.doc_type}] -> {found}/{len(d.fields)} fields")
    return extracted


if __name__ == "__main__":
    # Run Steps 3-5 end to end:  python -m agents.extraction_agent
    extract_all_documents()
