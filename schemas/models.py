"""
Shared data contracts for the pipeline (Pydantic models).

These coexist with your JSON Schema files (context_packet.schema.json, etc.):
the .schema.json files are the language-agnostic contract on disk; these Pydantic
models are how Python enforces that same contract in code. Validating every
handoff against these is what prevents mismatched data between agents.

NOTE: schemas/ is Member 3's area — coordinate field names so these match the
ContextPacket / ParsedDocument / ExtractedField everyone agreed on.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class PageContent(BaseModel):
    page_number: int
    text: str


class ParsedDocument(BaseModel):
    """Output of the PDF parser (one per file). -> parsed_docs.json"""
    filename: str
    doc_type: str = "unknown"          # filled in later by detect_document_type()
    pages: List[PageContent] = Field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n".join(p.text for p in self.pages)


class ExtractedField(BaseModel):
    field: str
    value: Optional[str] = None
    confidence: float = 0.0
    source_file: Optional[str] = None
    page: Optional[int] = None


class ExtractedDocument(BaseModel):
    """Output of the field extractor (one per file). -> extracted_docs.json"""
    filename: str
    doc_type: str
    fields: List[ExtractedField] = Field(default_factory=list)
