from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    LETTER_OF_CREDIT = "letter_of_credit"
    COMMERCIAL_INVOICE = "commercial_invoice"
    BILL_OF_LADING = "bill_of_lading"
    PACKING_LIST = "packing_list"
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"
    INSPECTION_CERTIFICATE = "inspection_certificate"
    SANCTIONS_POLICY = "sanctions_policy"
    UNKNOWN = "unknown"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    MAJOR = "MAJOR"
    MINOR = "MINOR"
    INFO = "INFO"


class DecisionAction(str, Enum):
    HONOUR = "HONOUR"
    REFUSE = "REFUSE"
    REVIEW = "REVIEW"
    FREEZE = "FREEZE"


class BoundingBox(BaseModel):
    page: int = 0
    x0: float = 0.0
    y0: float = 0.0
    x1: float = 0.0
    y1: float = 0.0


class ExtractedField(BaseModel):
    name: str
    value: str | None = None
    confidence: float = 0.0
    source_doc: str
    page: int = 0
    bbox: BoundingBox | None = None
    method: str = "pattern"


class ExtractedDocument(BaseModel):
    doc_id: str
    doc_type: DocumentType
    source_path: str
    page_count: int = 0
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    raw_text: str = ""
    min_confidence: float = 1.0

    def value(self, name: str) -> str | None:
        field = self.fields.get(name)
        return field.value if field else None

    def conf(self, name: str) -> float:
        field = self.fields.get(name)
        return field.confidence if field else 0.0


class EvidenceRef(BaseModel):
    doc_id: str
    field: str
    page: int = 0
    bbox: BoundingBox | None = None


class ContextPacket(BaseModel):
    bundle_id: str
    icc_ruleset: str = "UCP 600"
    document_index: dict[str, str] = Field(default_factory=dict)
    lc_terms: dict[str, Any] = Field(default_factory=dict)
    applicant: str | None = None
    beneficiary: str | None = None
    shipment: dict[str, Any] = Field(default_factory=dict)
    parties: list[str] = Field(default_factory=list)
    jurisdictions: list[str] = Field(default_factory=list)
    vessels: list[str] = Field(default_factory=list)
    evidence_index: list[EvidenceRef] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    id: str
    agent: str
    category: str
    severity: Severity
    confidence: float = 1.0
    message: str
    rule_ref: str | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)
    recommendation: str | None = None
    open_question: str | None = None


class UCPResult(BaseModel):
    ruleset: str = "UCP 600"
    checks_run: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    passed: bool = True


class MatchComparison(BaseModel):
    field: str
    documents: list[str]
    values: list[str]
    score: float
    matched: bool


class MatchResult(BaseModel):
    comparisons: list[MatchComparison] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    consistent: bool = True


class SanctionsHit(BaseModel):
    subject: str
    subject_type: str
    list_name: str
    program: str
    match_score: float
    evidence: str
    false_positive_risk: str = "low"


class SanctionsResult(BaseModel):
    screened_parties: list[str] = Field(default_factory=list)
    screened_vessels: list[str] = Field(default_factory=list)
    screened_jurisdictions: list[str] = Field(default_factory=list)
    hits: list[SanctionsHit] = Field(default_factory=list)
    pep_matches: list[str] = Field(default_factory=list)
    dual_use_flags: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    clear: bool = True


class Discrepancy(BaseModel):
    id: str
    severity: Severity
    category: str
    description: str
    rule_ref: str | None = None
    source_agent: str
    evidence: list[EvidenceRef] = Field(default_factory=list)
    recommendation: str | None = None


class FinalDecision(BaseModel):
    bundle_id: str
    action: DecisionAction
    rationale: list[str] = Field(default_factory=list)
    discrepancies: list[Discrepancy] = Field(default_factory=list)
    sanctions_clear: bool = True
    requires_manual_review: bool = False
    risk_score: float = 0.0


class Metrics(BaseModel):
    bundle_id: str
    documents_processed: int = 0
    fields_extracted: int = 0
    mean_extraction_confidence: float = 0.0
    low_confidence_fields: int = 0
    ucp_checks_run: int = 0
    cross_doc_comparisons: int = 0
    discrepancies_total: int = 0
    discrepancies_major: int = 0
    discrepancies_minor: int = 0
    sanctions_hits: int = 0
    decision: str = ""
    duration_seconds: float = 0.0
    throughput_docs_per_sec: float = 0.0
