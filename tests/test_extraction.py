from trade_finance.agents import extraction, intake
from trade_finance.bundles import load_bundle


def test_extraction_produces_fields():
    bundle = load_bundle("01_clean_compliant")
    context = intake.run(bundle)
    docs = extraction.run(bundle, context)
    assert len(docs) == 5
    assert sum(len(d.fields) for d in docs) > 0


def test_extraction_confidence_in_range():
    bundle = load_bundle("01_clean_compliant")
    context = intake.run(bundle)
    docs = extraction.run(bundle, context)
    for doc in docs:
        for field in doc.fields.values():
            assert 0.0 <= field.confidence <= 1.0


def test_low_ocr_confidence_flagged():
    bundle = load_bundle("08_low_ocr_confidence")
    context = intake.run(bundle)
    docs = extraction.run(bundle, context)
    low = [field for doc in docs for field in doc.fields.values() if field.confidence < 0.75]
    assert low


def test_context_collects_parties():
    bundle = load_bundle("01_clean_compliant")
    context = intake.run(bundle)
    extraction.run(bundle, context)
    assert context.parties
