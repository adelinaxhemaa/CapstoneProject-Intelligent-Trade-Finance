"""
Optional LLM-based field extraction (OpenAI).
Member 2 - branch: feature/parsing-and-extraction

This is a FALLBACK for the deterministic regex extractor, NOT a replacement.
The regex path stays primary because the spec lists "Deterministic Outputs"
as a success criterion, and LLMs are not guaranteed to be reproducible. The
LLM is only asked to fill fields the regex extractor could not find.

Setup:
    pip install openai
    Set your key as an environment variable (never hardcode it):
        Windows PowerShell:  setx OPENAI_API_KEY "sk-..."   (then reopen the terminal)
        macOS/Linux:         export OPENAI_API_KEY="sk-..."
"""
from __future__ import annotations

import json
import os
from typing import Dict, Optional

# Load variables from a .env file at the project root if one exists.
# Guarded so the rest of the pipeline still works if python-dotenv isn't installed.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from openai import OpenAI
except ImportError:          # library not installed
    OpenAI = None

FIELDS = [
    "applicant", "beneficiary", "amount", "currency", "latest_shipment_date",
    "invoice_number", "bill_of_lading_number", "port_of_loading",
    "port_of_discharge", "goods_description",
]

_PROMPT = (
    "You are a trade-finance document examiner. Extract these fields from the "
    "document text and return ONLY a JSON object (no prose, no markdown). "
    "Use null for any field that is not present.\n"
    "Fields: {fields}\n\n"
    "Document text:\n\"\"\"\n{text}\n\"\"\""
)


def llm_available() -> bool:
    """True only if the library is installed AND a key is set in the environment."""
    return OpenAI is not None and bool(os.getenv("OPENAI_API_KEY"))


def extract_fields_llm(text: str, model: str = "gpt-4o-mini") -> Dict[str, Optional[str]]:
    """Ask OpenAI to extract the fields as JSON.

    temperature=0 and a fixed seed are set to make re-runs as reproducible as
    the API allows. Returns {} on any failure so the caller can fall back safely.
    """
    if not llm_available():
        return {}
    try:
        client = OpenAI()  # reads OPENAI_API_KEY from the environment
        resp = client.chat.completions.create(
            model=model,
            temperature=0,
            seed=42,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system",
                 "content": "You extract structured data and reply with JSON only."},
                {"role": "user",
                 "content": _PROMPT.format(fields=", ".join(FIELDS), text=text[:6000])},
            ],
        )
        data = json.loads(resp.choices[0].message.content)
    except Exception as exc:
        print(f"[llm] WARNING: LLM extraction failed ({exc}). Using regex results only.")
        return {}

    # normalise: only keep the known fields, coerce to str or None
    return {
        f: (str(data[f]) if data.get(f) not in (None, "") else None)
        for f in FIELDS
    }
