from trade_finance.schemas import (
    DecisionAction,
    ExtractedDocument,
    ExtractedField,
    FinalDecision,
    Finding,
    Severity,
)


def test_extracted_field_defaults():
    field = ExtractedField(name="amount", value="100", source_doc="invoice.pdf")
    assert field.confidence == 0.0
    assert field.method == "pattern"
    assert field.page == 0


def test_extracted_document_value_helpers():
    doc = ExtractedDocument(
        doc_id="invoice.pdf",
        doc_type="commercial_invoice",
        source_path="x",
        fields={"amount": ExtractedField(name="amount", value="100", confidence=0.9, source_doc="invoice.pdf")},
    )
    assert doc.value("amount") == "100"
    assert doc.conf("amount") == 0.9
    assert doc.value("missing") is None
    assert doc.conf("missing") == 0.0


def test_finding_round_trip():
    finding = Finding(
        id="X-1",
        agent="C:UCP600",
        category="expiry",
        severity=Severity.MAJOR,
        message="late",
    )
    dumped = finding.model_dump(mode="json")
    assert dumped["severity"] == "MAJOR"
    restored = Finding(**dumped)
    assert restored.severity is Severity.MAJOR


def test_final_decision_enum():
    decision = FinalDecision(bundle_id="b", action=DecisionAction.HONOUR)
    assert decision.action is DecisionAction.HONOUR
    assert decision.sanctions_clear is True
    assert decision.risk_score == 0.0
