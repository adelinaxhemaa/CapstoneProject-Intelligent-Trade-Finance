from agents.intake_agent import IntakeAgent


def test_intake_agent_creates_context_packet():
    agent = IntakeAgent()
    context_packet = agent.run("sample_bundle_001")

    assert context_packet["bundle_id"] == "sample_bundle_001"
    assert "lc.pdf" in context_packet["documents_found"]
    assert "invoice.pdf" in context_packet["documents_found"]
