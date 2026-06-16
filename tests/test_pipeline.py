from trade_finance.pipeline import run_pipeline
from trade_finance.run_context import runs_root

EXPECTED = {
    "01_clean_compliant": "HONOUR",
    "02_bl_after_expiry": "REFUSE",
    "03_amount_over_tolerance": "REFUSE",
    "04_partial_shipment_prohibited": "REFUSE",
    "05_beneficiary_name_variation": "REVIEW",
    "06_sanctions_vessel_flag": "FREEZE",
    "07_late_presentation": "REFUSE",
    "08_low_ocr_confidence": "REVIEW",
    "09_clean_sight_lc": "HONOUR",
}

ARTIFACTS = [
    "context.json",
    "extracted_docs.json",
    "ucp_result.json",
    "match_result.json",
    "sanctions_screen.json",
    "discrepancies.md",
    "swift_draft.txt",
    "final_decision.json",
    "audit_log.md",
    "metrics.json",
]


def test_all_bundles_match_expected_decisions(all_states):
    for bundle_id, expected in EXPECTED.items():
        assert all_states[bundle_id]["decision"].action.value == expected


def test_artifacts_written(all_states):
    for bundle_id in EXPECTED:
        run_dir = runs_root() / bundle_id
        for name in ARTIFACTS:
            assert (run_dir / name).exists(), f"missing {name} for {bundle_id}"


def test_deterministic_reruns():
    first = run_pipeline("03_amount_over_tolerance")
    second = run_pipeline("03_amount_over_tolerance")
    assert first["decision"].action == second["decision"].action
    assert first["decision"].risk_score == second["decision"].risk_score
    assert [d.id for d in first["decision"].discrepancies] == [d.id for d in second["decision"].discrepancies]


def test_freeze_blocks_payment(all_states):
    decision = all_states["06_sanctions_vessel_flag"]["decision"]
    assert decision.action.value == "FREEZE"
    assert decision.sanctions_clear is False
