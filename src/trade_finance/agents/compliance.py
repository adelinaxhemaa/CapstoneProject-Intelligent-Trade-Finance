from __future__ import annotations

from ..config import load_policy
from ..schemas import (
    ContextPacket,
    DocumentType,
    EvidenceRef,
    ExtractedDocument,
    Finding,
    MatchComparison,
    MatchResult,
    Severity,
    UCPResult,
)
from ..utils.matching import (
    amount_overage_pct,
    days_between,
    name_ratio,
    parse_amount,
    parse_date,
    text_ratio,
)
from ..vectorstore import get_rule_store

AGENT_C = "C:UCP600"
AGENT_D = "D:Matching"


def _find(documents: list[ExtractedDocument], doc_type: DocumentType) -> ExtractedDocument | None:
    for doc in documents:
        if doc.doc_type == doc_type:
            return doc
    return None


def _rule_ref(check: str) -> str | None:
    store = get_rule_store()
    rule = store.rule_by_check(check)
    if not rule:
        return None
    return f"{rule['id']} (UCP Art. {rule['article']})"


def _evidence(doc: ExtractedDocument | None, field: str) -> list[EvidenceRef]:
    if not doc or field not in doc.fields:
        return []
    extracted = doc.fields[field]
    return [EvidenceRef(doc_id=doc.doc_id, field=field, page=extracted.page, bbox=extracted.bbox)]


def run_ucp(context: ContextPacket, documents: list[ExtractedDocument]) -> UCPResult:
    result = UCPResult(ruleset=context.icc_ruleset)
    lc = _find(documents, DocumentType.LETTER_OF_CREDIT)
    invoice = _find(documents, DocumentType.COMMERCIAL_INVOICE)
    bl = _find(documents, DocumentType.BILL_OF_LADING)
    policy = load_policy()

    presentation_date = parse_date(context.shipment.get("presentation_date"))
    expiry_date = parse_date(lc.value("expiry_date")) if lc else None
    onboard_date = parse_date(bl.value("onboard_date")) if bl else None
    latest_shipment = parse_date(lc.value("latest_shipment_date")) if lc else None

    result.checks_run.append("expiry_date")
    if presentation_date and expiry_date:
        if presentation_date > expiry_date:
            result.findings.append(
                Finding(
                    id="UCP-EXPIRY-1",
                    agent=AGENT_C,
                    category="late_presentation_after_expiry",
                    severity=Severity.MAJOR,
                    message=f"Presentation date {presentation_date} is after credit expiry {expiry_date}.",
                    rule_ref=_rule_ref("expiry_date"),
                    evidence=_evidence(lc, "expiry_date"),
                    recommendation="Refuse documents: presentation after expiry (UCP 600 Art. 6(e)).",
                )
            )

    result.checks_run.append("shipment_vs_expiry")
    if onboard_date and expiry_date and onboard_date > expiry_date:
        result.findings.append(
            Finding(
                id="UCP-BLDATE-1",
                agent=AGENT_C,
                category="transport_document_after_expiry",
                severity=Severity.MAJOR,
                message=f"Bill of lading on-board date {onboard_date} is after credit expiry {expiry_date}.",
                rule_ref=_rule_ref("expiry_date"),
                evidence=_evidence(bl, "onboard_date"),
                recommendation="Refuse: transport document dated after credit expiry.",
            )
        )

    result.checks_run.append("latest_shipment_date")
    if onboard_date and latest_shipment and onboard_date > latest_shipment:
        result.findings.append(
            Finding(
                id="UCP-LSD-1",
                agent=AGENT_C,
                category="late_shipment",
                severity=Severity.MAJOR,
                message=f"Shipment date {onboard_date} is later than latest shipment date {latest_shipment}.",
                rule_ref=_rule_ref("presentation_period"),
                evidence=_evidence(bl, "onboard_date"),
                recommendation="Refuse: goods shipped after latest shipment date.",
            )
        )

    result.checks_run.append("presentation_period")
    period_days = _to_int(lc.value("presentation_period_days") if lc else None, 21)
    if presentation_date and onboard_date:
        elapsed = days_between(presentation_date, onboard_date)
        if elapsed > period_days:
            result.findings.append(
                Finding(
                    id="UCP-PRES-1",
                    agent=AGENT_C,
                    category="stale_presentation",
                    severity=Severity.MAJOR,
                    message=f"Documents presented {elapsed} days after shipment, exceeding the {period_days}-day period.",
                    rule_ref=_rule_ref("presentation_period"),
                    evidence=_evidence(bl, "onboard_date"),
                    recommendation="Issue refusal advice: stale documents (UCP 600 Art. 14(c)).",
                )
            )

    result.checks_run.append("partial_shipment")
    if lc and bl:
        lc_partial = str(lc.value("partial_shipment") or "").upper()
        bl_partial = str(bl.value("partial_shipment_indicator") or "").upper()
        if lc_partial.startswith("PROHIB") and bl_partial in {"YES", "EFFECTED", "TRUE", "PARTIAL"}:
            result.findings.append(
                Finding(
                    id="UCP-PARTIAL-1",
                    agent=AGENT_C,
                    category="partial_shipment_prohibited",
                    severity=Severity.MAJOR,
                    message="Partial shipment evidenced although the credit prohibits partial shipment.",
                    rule_ref=_rule_ref("partial_shipment"),
                    evidence=_evidence(bl, "partial_shipment_indicator"),
                    recommendation="Refuse: partial shipment not permitted under the credit.",
                )
            )

    result.checks_run.append("transhipment")
    if lc and bl:
        lc_trans = str(lc.value("transhipment") or "").upper()
        bl_trans = str(bl.value("transhipment_indicator") or "").upper()
        if lc_trans.startswith("PROHIB") and bl_trans in {"YES", "EFFECTED", "TRUE"}:
            result.findings.append(
                Finding(
                    id="UCP-TRANS-1",
                    agent=AGENT_C,
                    category="transhipment_prohibited",
                    severity=Severity.MAJOR,
                    message="Transhipment evidenced although the credit prohibits transhipment.",
                    rule_ref=_rule_ref("transhipment"),
                    evidence=_evidence(bl, "transhipment_indicator"),
                    recommendation="Refuse: transhipment not permitted under the credit.",
                )
            )

    result.checks_run.append("invoice_amount")
    if lc and invoice:
        credit_amount = parse_amount(lc.value("amount"))
        invoice_amount = parse_amount(invoice.value("amount"))
        tolerance = _to_float(lc.value("tolerance_pct"), policy["tolerances"]["amount_tolerance_pct"])
        if credit_amount and invoice_amount:
            overage = amount_overage_pct(invoice_amount, credit_amount)
            if overage > tolerance:
                result.findings.append(
                    Finding(
                        id="UCP-AMT-1",
                        agent=AGENT_C,
                        category="invoice_amount_exceeds_credit",
                        severity=Severity.MAJOR,
                        message=f"Invoice amount exceeds credit by {overage:.3f}% (tolerance {tolerance:.2f}%).",
                        rule_ref=_rule_ref("invoice_amount"),
                        evidence=_evidence(invoice, "amount"),
                        recommendation="Refuse: invoice value over the credit amount tolerance (UCP 600 Art. 18).",
                    )
                )

    result.checks_run.append("currency_consistency")
    if lc and invoice:
        lc_ccy = (lc.value("currency") or "").upper()
        inv_ccy = (invoice.value("currency") or "").upper()
        if lc_ccy and inv_ccy and lc_ccy != inv_ccy:
            result.findings.append(
                Finding(
                    id="UCP-CCY-1",
                    agent=AGENT_C,
                    category="currency_mismatch",
                    severity=Severity.MAJOR,
                    message=f"Invoice currency {inv_ccy} differs from credit currency {lc_ccy}.",
                    rule_ref=_rule_ref("invoice_amount"),
                    evidence=_evidence(invoice, "currency"),
                    recommendation="Refuse: invoice must be in the credit currency.",
                )
            )

    result.passed = not any(f.severity in (Severity.MAJOR, Severity.CRITICAL) for f in result.findings)
    return result


def run_matching(context: ContextPacket, documents: list[ExtractedDocument]) -> MatchResult:
    result = MatchResult()
    policy = load_policy()
    matching_policy = policy["matching"]
    lc = _find(documents, DocumentType.LETTER_OF_CREDIT)
    invoice = _find(documents, DocumentType.COMMERCIAL_INVOICE)
    bl = _find(documents, DocumentType.BILL_OF_LADING)
    packing = _find(documents, DocumentType.PACKING_LIST)

    if lc and invoice:
        _compare_name(
            result,
            "beneficiary",
            [lc.doc_id, invoice.doc_id],
            lc.value("beneficiary"),
            invoice.value("beneficiary"),
            matching_policy,
            _evidence(lc, "beneficiary") + _evidence(invoice, "beneficiary"),
        )
        _compare_name(
            result,
            "applicant",
            [lc.doc_id, invoice.doc_id],
            lc.value("applicant"),
            invoice.value("applicant"),
            matching_policy,
            _evidence(lc, "applicant") + _evidence(invoice, "applicant"),
        )
        _compare_description(
            result,
            [lc.doc_id, invoice.doc_id],
            lc.value("goods_description"),
            invoice.value("goods_description"),
            matching_policy,
            _evidence(lc, "goods_description") + _evidence(invoice, "goods_description"),
        )

    if lc and bl:
        _compare_port(result, "port_of_loading", lc, bl)
        _compare_port(result, "port_of_discharge", lc, bl)

    if invoice and packing:
        _compare_quantity(result, invoice, packing, policy)

    result.consistent = not any(f.severity in (Severity.MAJOR, Severity.CRITICAL) for f in result.findings)
    return result


def _compare_name(result, field, docs, value_a, value_b, matching_policy, evidence):
    if not value_a or not value_b:
        return
    score = name_ratio(value_a, value_b)
    matched = score >= matching_policy["name_auto_accept_ratio"]
    result.comparisons.append(
        MatchComparison(field=field, documents=docs, values=[value_a, value_b], score=score, matched=matched)
    )
    if matched:
        return
    if score >= matching_policy["name_minor_ratio"]:
        severity = Severity.MINOR
        recommendation = "Manual review: minor party-name variation, likely acceptable with confirmation."
    else:
        severity = Severity.MAJOR
        recommendation = "Refuse: party name conflicts across documents."
    result.findings.append(
        Finding(
            id=f"MATCH-{field.upper()}-1",
            agent=AGENT_D,
            category=f"{field}_name_variation",
            severity=severity,
            confidence=round(score / 100.0, 3),
            message=f"{field.title()} differs across documents (match score {score:.0f}%): '{value_a}' vs '{value_b}'.",
            rule_ref="UCP14D (UCP Art. 14(d))",
            evidence=evidence,
            recommendation=recommendation,
            open_question=(
                f"Confirm whether '{value_b}' is the same legal entity as '{value_a}'."
                if severity == Severity.MINOR
                else None
            ),
        )
    )


def _compare_description(result, docs, value_a, value_b, matching_policy, evidence):
    if not value_a or not value_b:
        return
    score = text_ratio(value_a, value_b)
    matched = score >= matching_policy["description_auto_accept_ratio"]
    result.comparisons.append(
        MatchComparison(
            field="goods_description", documents=docs, values=[value_a, value_b], score=score, matched=matched
        )
    )
    if matched:
        return
    severity = Severity.MINOR if score >= matching_policy["description_minor_ratio"] else Severity.MAJOR
    result.findings.append(
        Finding(
            id="MATCH-GOODS-1",
            agent=AGENT_D,
            category="goods_description_conflict",
            severity=severity,
            confidence=round(score / 100.0, 3),
            message=f"Goods description on invoice does not correspond with the credit (score {score:.0f}%).",
            rule_ref="UCP14J (UCP Art. 14(j))",
            evidence=evidence,
            recommendation=(
                "Refuse: invoice goods description must correspond with the credit."
                if severity == Severity.MAJOR
                else "Manual review: description wording variance."
            ),
        )
    )


def _compare_port(result, field, lc, bl):
    value_a = lc.value(field)
    value_b = bl.value(field)
    if not value_a or not value_b:
        return
    score = text_ratio(value_a, value_b)
    matched = score >= 85
    result.comparisons.append(
        MatchComparison(
            field=field, documents=[lc.doc_id, bl.doc_id], values=[value_a, value_b], score=score, matched=matched
        )
    )
    if not matched:
        result.findings.append(
            Finding(
                id=f"MATCH-{field.upper()}-1",
                agent=AGENT_D,
                category=f"{field}_conflict",
                severity=Severity.MAJOR,
                confidence=round(score / 100.0, 3),
                message=f"{field.replace('_', ' ').title()} conflicts: '{value_a}' (credit) vs '{value_b}' (transport).",
                rule_ref="UCP14D (UCP Art. 14(d))",
                evidence=_evidence(lc, field) + _evidence(bl, field),
                recommendation="Refuse: routing conflicts with the credit terms.",
            )
        )


def _compare_quantity(result, invoice, packing, policy):
    qty_invoice = parse_amount(invoice.value("quantity"))
    qty_packing = parse_amount(packing.value("quantity"))
    if qty_invoice is None or qty_packing is None or qty_packing == 0:
        return
    diff_pct = abs(qty_invoice - qty_packing) / qty_packing * 100.0
    tolerance = policy["tolerances"]["quantity_tolerance_pct"]
    matched = diff_pct <= tolerance
    result.comparisons.append(
        MatchComparison(
            field="quantity",
            documents=[invoice.doc_id, packing.doc_id],
            values=[str(qty_invoice), str(qty_packing)],
            score=round(100.0 - diff_pct, 2),
            matched=matched,
        )
    )
    if not matched:
        result.findings.append(
            Finding(
                id="MATCH-QTY-1",
                agent=AGENT_D,
                category="quantity_mismatch",
                severity=Severity.MAJOR,
                message=f"Quantity differs between invoice ({qty_invoice}) and packing list ({qty_packing}), {diff_pct:.2f}% > tolerance {tolerance}%.",
                rule_ref="UCP30B (UCP Art. 30(b))",
                evidence=_evidence(invoice, "quantity") + _evidence(packing, "quantity"),
                recommendation="Refuse: quantity inconsistency beyond tolerance.",
            )
        )


def _to_int(value, default: int) -> int:
    try:
        return int(float(str(value).split()[0]))
    except (ValueError, AttributeError, IndexError, TypeError):
        return default


def _to_float(value, default: float) -> float:
    try:
        return float(str(value).replace("%", "").strip())
    except (ValueError, AttributeError, TypeError):
        return default
