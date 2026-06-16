from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from .agents import compliance, extraction, intake, sanctions, triage
from .bundles import TradeBundle, load_bundle
from .llm import get_llm
from .run_context import RunContext
from .schemas import (
    ContextPacket,
    ExtractedDocument,
    FinalDecision,
    MatchResult,
    Metrics,
    SanctionsResult,
    Severity,
    UCPResult,
)
from .vectorstore import get_rule_store


class TradeState(TypedDict, total=False):
    bundle: TradeBundle
    run: RunContext
    context: ContextPacket
    documents: list[ExtractedDocument]
    ucp: UCPResult
    match: MatchResult
    sanctions: SanctionsResult
    decision: FinalDecision
    discrepancies_md: str
    swift_draft: str
    metrics: Metrics
    started_at: float
    timings: dict[str, float]


def _node_intake(state: TradeState) -> dict[str, Any]:
    start = time.perf_counter()
    context = intake.run(state["bundle"])
    state["run"].log(
        intake.AGENT,
        f"Classified {len(context.document_index)} document(s); risk flags: {context.risk_flags or 'none'}.",
    )
    return {"context": context, "timings": {**state.get("timings", {}), "intake": time.perf_counter() - start}}


def _node_extraction(state: TradeState) -> dict[str, Any]:
    start = time.perf_counter()
    documents = extraction.run(state["bundle"], state["context"])
    total_fields = sum(len(doc.fields) for doc in documents)
    state["run"].log(
        extraction.AGENT,
        f"Extracted {total_fields} field(s) across {len(documents)} document(s); parties: {len(state['context'].parties)}.",
    )
    return {"documents": documents, "timings": {**state.get("timings", {}), "extraction": time.perf_counter() - start}}


def _node_compliance(state: TradeState) -> dict[str, Any]:
    start = time.perf_counter()
    ucp = compliance.run_ucp(state["context"], state["documents"])
    match = compliance.run_matching(state["context"], state["documents"])
    state["run"].log(
        compliance.AGENT_C,
        f"Ran {len(ucp.checks_run)} UCP 600 check(s); {len(ucp.findings)} finding(s); passed={ucp.passed}.",
    )
    state["run"].log(
        compliance.AGENT_D,
        f"Ran {len(match.comparisons)} cross-document comparison(s); {len(match.findings)} finding(s); consistent={match.consistent}.",
    )
    return {
        "ucp": ucp,
        "match": match,
        "timings": {**state.get("timings", {}), "compliance": time.perf_counter() - start},
    }


def _node_sanctions(state: TradeState) -> dict[str, Any]:
    start = time.perf_counter()
    result = sanctions.run(state["context"], state["documents"])
    state["run"].log(
        sanctions.AGENT,
        f"Screened {len(result.screened_parties)} party(ies), {len(result.screened_vessels)} vessel(s); hits={len(result.hits)}; clear={result.clear}.",
    )
    return {"sanctions": result, "timings": {**state.get("timings", {}), "sanctions": time.perf_counter() - start}}


def _node_triage(state: TradeState) -> dict[str, Any]:
    start = time.perf_counter()
    decision, discrepancies_md, swift_draft = triage.run(
        state["context"], state["documents"], state["ucp"], state["match"], state["sanctions"]
    )
    state["run"].log(
        triage.AGENT,
        f"Consolidated {len(decision.discrepancies)} discrepancy(ies); decision={decision.action.value}; risk={decision.risk_score:.0f}.",
    )
    return {
        "decision": decision,
        "discrepancies_md": discrepancies_md,
        "swift_draft": swift_draft,
        "timings": {**state.get("timings", {}), "triage": time.perf_counter() - start},
    }


def _node_persist(state: TradeState) -> dict[str, Any]:
    run = state["run"]
    documents = state["documents"]
    context = state["context"]
    ucp = state["ucp"]
    match = state["match"]
    sanc = state["sanctions"]
    decision = state["decision"]

    run.write_json("context.json", context)
    run.write_json("extracted_docs.json", {"documents": [doc.model_dump(mode="json") for doc in documents]})
    run.write_json("ucp_result.json", ucp)
    run.write_json("match_result.json", match)
    run.write_json("sanctions_screen.json", sanc)
    run.write_json("final_decision.json", decision)
    run.write_text("discrepancies.md", state["discrepancies_md"])
    run.write_text("swift_draft.txt", state["swift_draft"])

    total_fields = sum(len(doc.fields) for doc in documents)
    confidences = [field.confidence for doc in documents for field in doc.fields.values()]
    mean_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0
    threshold = 0.75
    low_conf = sum(1 for value in confidences if value < threshold)
    duration = round(time.perf_counter() - state["started_at"], 4)
    major = sum(1 for d in decision.discrepancies if d.severity == Severity.MAJOR)
    minor = sum(1 for d in decision.discrepancies if d.severity == Severity.MINOR)

    metrics = Metrics(
        bundle_id=context.bundle_id,
        documents_processed=len(documents),
        fields_extracted=total_fields,
        mean_extraction_confidence=mean_conf,
        low_confidence_fields=low_conf,
        ucp_checks_run=len(ucp.checks_run),
        cross_doc_comparisons=len(match.comparisons),
        discrepancies_total=len(decision.discrepancies),
        discrepancies_major=major,
        discrepancies_minor=minor,
        sanctions_hits=len(sanc.hits),
        decision=decision.action.value,
        duration_seconds=duration,
        throughput_docs_per_sec=round(len(documents) / duration, 2) if duration > 0 else 0.0,
    )
    run.write_json("metrics.json", metrics)

    header = [
        f"- **Bundle:** {context.bundle_id}",
        f"- **ICC ruleset:** {context.icc_ruleset}",
        f"- **Rule retrieval backend:** {get_rule_store().backend} ({get_rule_store().embedder.name})",
        f"- **LLM extraction/reasoning:** {'Claude (' + get_llm().model + ')' if get_llm().available else 'deterministic offline mode'}",
        f"- **Decision:** {decision.action.value}",
        f"- **Risk score:** {decision.risk_score:.0f}",
    ]
    run.audit_section("Stage Trace")
    run.finalize_audit(header)

    return {"metrics": metrics}


def build_graph():
    graph = StateGraph(TradeState)
    graph.add_node("intake", _node_intake)
    graph.add_node("extraction", _node_extraction)
    graph.add_node("compliance", _node_compliance)
    graph.add_node("sanctions", _node_sanctions)
    graph.add_node("triage", _node_triage)
    graph.add_node("persist", _node_persist)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "extraction")
    graph.add_edge("extraction", "compliance")
    graph.add_edge("compliance", "sanctions")
    graph.add_edge("sanctions", "triage")
    graph.add_edge("triage", "persist")
    graph.add_edge("persist", END)
    return graph.compile()


_compiled = None


def _get_compiled():
    global _compiled
    if _compiled is None:
        _compiled = build_graph()
    return _compiled


def run_pipeline(bundle_identifier: str, deterministic: bool = True) -> TradeState:
    bundle = load_bundle(bundle_identifier)
    run = RunContext(bundle.bundle_id, deterministic=deterministic)
    initial: TradeState = {
        "bundle": bundle,
        "run": run,
        "started_at": time.perf_counter(),
        "timings": {},
    }
    result = _get_compiled().invoke(initial)
    return result


def run_all(deterministic: bool = True) -> list[TradeState]:
    from .bundles import list_bundles

    return [run_pipeline(name, deterministic=deterministic) for name in list_bundles()]
