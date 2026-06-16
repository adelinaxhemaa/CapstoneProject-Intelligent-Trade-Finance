from __future__ import annotations

from ..bundles import TradeBundle
from ..schemas import (
    BoundingBox,
    ContextPacket,
    DocumentType,
    EvidenceRef,
    ExtractedDocument,
    ExtractedField,
)
from ..utils.pdf_utils import extract_pages, pdf_exists

AGENT = "B:Extraction"

_LABELS: dict[DocumentType, list[tuple[str, str]]] = {
    DocumentType.LETTER_OF_CREDIT: [
        ("Documentary Credit Number", "lc_number"),
        ("Date of Issue", "issue_date"),
        ("Date of Expiry", "expiry_date"),
        ("Place of Expiry", "expiry_place"),
        ("Applicant", "applicant"),
        ("Beneficiary", "beneficiary"),
        ("Currency", "currency"),
        ("Credit Amount", "amount"),
        ("Percentage Credit Amount Tolerance", "tolerance_pct"),
        ("Latest Date of Shipment", "latest_shipment_date"),
        ("Period for Presentation", "presentation_period_days"),
        ("Partial Shipments", "partial_shipment"),
        ("Transhipment", "transhipment"),
        ("Port of Loading", "port_of_loading"),
        ("Port of Discharge", "port_of_discharge"),
        ("Description of Goods", "goods_description"),
        ("Incoterms", "incoterms"),
    ],
    DocumentType.COMMERCIAL_INVOICE: [
        ("Invoice Number", "invoice_number"),
        ("Invoice Date", "invoice_date"),
        ("Seller", "beneficiary"),
        ("Buyer", "applicant"),
        ("Currency", "currency"),
        ("Total Amount", "amount"),
        ("Description of Goods", "goods_description"),
        ("Quantity", "quantity"),
        ("Unit Price", "unit_price"),
    ],
    DocumentType.BILL_OF_LADING: [
        ("B/L Number", "bl_number"),
        ("Shipped on Board Date", "onboard_date"),
        ("Shipper", "shipper"),
        ("Consignee", "consignee"),
        ("Vessel", "vessel"),
        ("Flag State", "flag_state"),
        ("Port of Loading", "port_of_loading"),
        ("Port of Discharge", "port_of_discharge"),
        ("Description of Goods", "goods_description"),
        ("Quantity", "quantity"),
        ("Partial Shipment", "partial_shipment_indicator"),
        ("Transhipment", "transhipment_indicator"),
    ],
    DocumentType.PACKING_LIST: [
        ("Packing List Number", "pl_number"),
        ("Total Packages", "total_packages"),
        ("Quantity", "quantity"),
        ("Description of Goods", "goods_description"),
        ("Gross Weight", "gross_weight"),
        ("Net Weight", "net_weight"),
    ],
    DocumentType.CERTIFICATE_OF_ORIGIN: [
        ("Certificate Number", "coo_number"),
        ("Country of Origin", "origin_country"),
        ("Exporter", "exporter"),
        ("Consignee", "consignee"),
        ("Description of Goods", "goods_description"),
    ],
    DocumentType.INSPECTION_CERTIFICATE: [
        ("Certificate Number", "ic_number"),
        ("Inspection Date", "inspection_date"),
        ("Inspected Quantity", "inspected_quantity"),
        ("Result", "result"),
    ],
}


def _match_line(line_text: str, label: str) -> bool:
    return line_text.lower().startswith(label.lower() + ":") or line_text.lower().startswith(label.lower() + " :")


def _value_after_label(line_text: str, label: str) -> str:
    idx = line_text.lower().find(":")
    if idx == -1:
        return ""
    return line_text[idx + 1 :].strip()


def _extract_from_pages(doc: ExtractedDocument, pages: list[dict], labels: list[tuple[str, str]]) -> None:
    for page in pages:
        for line in page.get("lines", []):
            text = line.get("text", "")
            for label, field_name in labels:
                if field_name in doc.fields:
                    continue
                if _match_line(text, label):
                    value = _value_after_label(text, label)
                    if not value:
                        continue
                    box = line.get("bbox", (0, 0, 0, 0))
                    doc.fields[field_name] = ExtractedField(
                        name=field_name,
                        value=value,
                        confidence=0.97,
                        source_doc=doc.doc_id,
                        page=page.get("page", 0),
                        bbox=BoundingBox(
                            page=page.get("page", 0),
                            x0=float(box[0]),
                            y0=float(box[1]),
                            x1=float(box[2]),
                            y1=float(box[3]),
                        ),
                        method="pattern",
                    )


def _extract_from_synthetic(doc: ExtractedDocument, synthetic: dict, labels: list[tuple[str, str]]) -> None:
    for _, field_name in labels:
        if field_name in doc.fields:
            continue
        if field_name in synthetic:
            doc.fields[field_name] = ExtractedField(
                name=field_name,
                value=str(synthetic[field_name]),
                confidence=0.80,
                source_doc=doc.doc_id,
                page=0,
                method="synthetic_fallback",
            )


def _apply_quality_flags(doc: ExtractedDocument, flags: dict) -> None:
    target = flags.get(doc.doc_id)
    if not target:
        return
    degraded_conf = float(target.get("confidence", 0.55))
    for field_name in target.get("fields", []):
        if field_name in doc.fields:
            field = doc.fields[field_name]
            field.confidence = min(field.confidence, degraded_conf)
            field.method = "degraded_ocr"


def run(bundle: TradeBundle, context: ContextPacket) -> list[ExtractedDocument]:
    documents: list[ExtractedDocument] = []
    for entry in bundle.documents:
        file_name = entry.get("file", "")
        declared_type = DocumentType(context.document_index.get(file_name, entry.get("type")))
        path = str(bundle.document_path(file_name))
        doc = ExtractedDocument(doc_id=file_name, doc_type=declared_type, source_path=path)
        labels = _LABELS.get(declared_type, [])

        if pdf_exists(path):
            pages = extract_pages(path)
            doc.page_count = len(pages)
            doc.raw_text = "\n".join(page.get("text", "") for page in pages)
            _extract_from_pages(doc, pages, labels)

        synthetic = bundle.synthetic_data(file_name)
        if synthetic:
            _extract_from_synthetic(doc, synthetic, labels)

        _apply_quality_flags(doc, bundle.quality_flags)

        if doc.fields:
            doc.min_confidence = min(field.confidence for field in doc.fields.values())
        documents.append(doc)

    _enrich_context(context, documents)
    return documents


def _enrich_context(context: ContextPacket, documents: list[ExtractedDocument]) -> None:
    parties: set[str] = set()
    jurisdictions: set[str] = set()
    vessels: set[str] = set()

    for doc in documents:
        if doc.doc_type == DocumentType.LETTER_OF_CREDIT:
            for field_name, field in doc.fields.items():
                context.lc_terms[field_name] = field.value
            context.applicant = doc.value("applicant")
            context.beneficiary = doc.value("beneficiary")
        if doc.doc_type == DocumentType.COMMERCIAL_INVOICE:
            if doc.value("beneficiary"):
                parties.add(doc.value("beneficiary"))
            if doc.value("applicant"):
                parties.add(doc.value("applicant"))
        if doc.doc_type == DocumentType.BILL_OF_LADING:
            if doc.value("shipper"):
                parties.add(doc.value("shipper"))
            if doc.value("consignee"):
                parties.add(doc.value("consignee"))
            if doc.value("vessel"):
                vessels.add(doc.value("vessel"))
            if doc.value("flag_state"):
                jurisdictions.add(doc.value("flag_state"))
        if doc.doc_type == DocumentType.CERTIFICATE_OF_ORIGIN:
            if doc.value("origin_country"):
                jurisdictions.add(doc.value("origin_country"))

        for field_name, field in doc.fields.items():
            context.evidence_index.append(
                EvidenceRef(doc_id=doc.doc_id, field=field_name, page=field.page, bbox=field.bbox)
            )

    if context.applicant:
        parties.add(context.applicant)
    if context.beneficiary:
        parties.add(context.beneficiary)

    context.parties = sorted(p for p in parties if p)
    context.jurisdictions = sorted(j for j in jurisdictions if j)
    context.vessels = sorted(v for v in vessels if v)
