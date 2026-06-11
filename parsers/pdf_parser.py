"""
PDF parsing for the trade-finance pipeline.
Member 2 - branch: feature/parsing-and-extraction  (Steps 1 & 2)

Step 1: parse_pdf()           -> turn ONE PDF into page-level text.
Step 2: parse_all_documents() -> do that for every document in the bundle and
                                 save them all as runs/run_001/parsed_docs.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import fitz  # PyMuPDF

from schemas.models import PageContent, ParsedDocument


# --- Step 1 -----------------------------------------------------------------
def parse_pdf(file_path: str | Path) -> ParsedDocument:
    """Parse a single PDF into page-level text (clean / born-digital PDFs).

    A corrupt, empty, or non-PDF file does NOT crash the run: it logs a warning
    and returns an empty document (or its .txt sidecar if one exists).
    """
    file_path = Path(file_path)
    pages: List[PageContent] = []

    try:
        doc = fitz.open(file_path)
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            pages.append(PageContent(page_number=i, text=text))
        doc.close()
    except Exception as exc:  # bad/empty/not-a-PDF file
        print(f"[parser] WARNING: could not read {file_path.name} ({exc}). "
              f"Skipping its content.")

    parsed = ParsedDocument(filename=file_path.name, pages=pages)

    # Synthetic-data fallback: if there's no usable text (corrupt PDF or scan),
    # read a same-named .txt sidecar if one exists. (Replace with OCR later.)
    if not parsed.full_text.strip():
        sidecar = file_path.with_suffix(".txt")
        if sidecar.exists():
            parsed.pages = [PageContent(page_number=1,
                                        text=sidecar.read_text(encoding="utf-8"))]
    return parsed


# --- Step 2 -----------------------------------------------------------------
def parse_all_documents(
    context_path: str | Path = "runs/run_001/context_packet.json",
    output_path: str | Path = "runs/run_001/parsed_docs.json",
) -> List[ParsedDocument]:
    """Read the context packet, parse every document it found, save parsed_docs.json."""
    context = json.loads(Path(context_path).read_text())
    bundle_dir = Path("data") / context["bundle_id"]

    parsed: List[ParsedDocument] = []
    for filename in context["documents_found"]:
        parsed.append(parse_pdf(bundle_dir / filename))

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps([p.model_dump() for p in parsed], indent=2, ensure_ascii=False)
    )

    empty = sum(1 for p in parsed if not p.full_text.strip())
    print(f"[parser] parsed {len(parsed)} documents "
          f"({empty} empty/unreadable) -> {output_path}")
    return parsed


if __name__ == "__main__":
    # Run Step 2 end to end:  python -m parsers.pdf_parser
    parse_all_documents()
