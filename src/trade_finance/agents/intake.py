from __future__ import annotations

from ..bundles import TradeBundle
from ..config import load_policy
from ..schemas import ContextPacket, DocumentType
from ..utils.pdf_utils import extract_pages, pdf_exists

AGENT = "A:Intake"

_TYPE_KEYWORDS = {
    DocumentType.LETTER_OF_CREDIT: ["documentary credit", "irrevocable", "applicant", "beneficiary"],
    DocumentType.COMMERCIAL_INVOICE: ["commercial invoice", "invoice number", "total amount"],
    DocumentType.BILL_OF_LADING: ["bill of lading", "shipped on board", "vessel"],
    DocumentType.PACKING_LIST: ["packing list", "gross weight", "net weight"],
    DocumentType.CERTIFICATE_OF_ORIGIN: ["certificate of origin", "country of origin"],
    DocumentType.INSPECTION_CERTIFICATE: ["inspection certificate", "inspected quantity"],
}


def classify_text(text: str, declared: DocumentType) -> DocumentType:
    lowered = text.lower()
    best = declared
    best_score = 0
    for doc_type, keywords in _TYPE_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in lowered)
        if score > best_score:
            best_score = score
            best = doc_type
    if best_score == 0:
        return declared
    return best


def run(bundle: TradeBundle) -> ContextPacket:
    policy = load_policy()
    high_risk = set(policy.get("routing", {}).get("high_risk_jurisdictions", []))

    context = ContextPacket(bundle_id=bundle.bundle_id)
    context.shipment["presentation_date"] = bundle.presentation_date

    declared_types = []
    for entry in bundle.documents:
        declared = DocumentType(entry.get("type", DocumentType.UNKNOWN.value))
        file_name = entry.get("file", "")
        path = str(bundle.document_path(file_name))
        resolved = declared
        if pdf_exists(path):
            pages = extract_pages(path)
            text = "\n".join(page.get("text", "") for page in pages)
            resolved = classify_text(text, declared)
        context.document_index[file_name] = resolved.value
        declared_types.append(resolved)

    if DocumentType.LETTER_OF_CREDIT not in declared_types:
        context.risk_flags.append("missing_letter_of_credit")
    if DocumentType.COMMERCIAL_INVOICE not in declared_types:
        context.risk_flags.append("missing_commercial_invoice")
    if DocumentType.BILL_OF_LADING not in declared_types:
        context.risk_flags.append("missing_transport_document")

    present = set(declared_types)
    if len(present) < 2:
        context.risk_flags.append("unusual_document_set")
    context.risk_flags.extend(
        sorted(
            f"high_risk_jurisdiction:{code}"
            for code in high_risk
            if code in set(bundle.manifest.get("jurisdictions", []))
        )
    )

    context.icc_ruleset = bundle.manifest.get("icc_ruleset", "UCP 600")
    return context
