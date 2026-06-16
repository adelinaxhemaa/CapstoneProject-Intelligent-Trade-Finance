from trade_finance.schemas import Severity


def _findings(state, key):
    return state[key].findings


def test_clean_bundle_passes_ucp(all_states):
    state = all_states["01_clean_compliant"]
    assert state["ucp"].passed
    assert not [f for f in state["ucp"].findings if f.severity is Severity.MAJOR]


def test_bl_after_expiry_major(all_states):
    state = all_states["02_bl_after_expiry"]
    majors = [f for f in state["ucp"].findings if f.severity is Severity.MAJOR]
    assert majors
    assert any("expiry" in f.category for f in state["ucp"].findings)


def test_amount_over_tolerance_flagged(all_states):
    state = all_states["03_amount_over_tolerance"]
    findings = state["ucp"].findings + state["match"].findings
    assert any("amount" in f.category for f in findings)


def test_partial_shipment_prohibited(all_states):
    state = all_states["04_partial_shipment_prohibited"]
    assert any("partial" in f.category for f in state["ucp"].findings)


def test_name_variation_is_minor(all_states):
    state = all_states["05_beneficiary_name_variation"]
    minors = [f for f in state["match"].findings if f.severity is Severity.MINOR]
    assert minors
    assert not [f for f in state["match"].findings if f.severity is Severity.MAJOR]


def test_late_presentation_flagged(all_states):
    state = all_states["07_late_presentation"]
    assert any("presentation" in f.category for f in state["ucp"].findings)
