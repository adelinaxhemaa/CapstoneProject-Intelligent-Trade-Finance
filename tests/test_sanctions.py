from trade_finance.schemas import Severity


def test_clean_bundle_no_sanctions(all_states):
    state = all_states["01_clean_compliant"]
    assert state["sanctions"].clear
    assert not state["sanctions"].hits


def test_vessel_flag_triggers_critical(all_states):
    state = all_states["06_sanctions_vessel_flag"]
    sanc = state["sanctions"]
    assert not sanc.clear
    assert sanc.hits
    criticals = [f for f in sanc.findings if f.severity is Severity.CRITICAL]
    assert criticals


def test_vessel_flag_screened_entities(all_states):
    state = all_states["06_sanctions_vessel_flag"]
    sanc = state["sanctions"]
    assert sanc.screened_jurisdictions or sanc.screened_vessels
