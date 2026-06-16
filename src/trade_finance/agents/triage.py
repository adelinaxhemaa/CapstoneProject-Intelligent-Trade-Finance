from __future__ import annotations

from ..config import load_policy
from ..schemas import (
    ContextPacket,
    DecisionAction,
    Discrepancy,
    ExtractedDocument,
    FinalDecision,
    Finding,
    MatchResult,
    SanctionsResult,
    Severity,
    UCPResult,
)
from ..utils.swift import build_swift_draft

AGENT = "H:Triage"


def _finding_to_discrepancy(finding: Finding) -> Discrepancy:
    return Discrepancy(
        id=finding.id,
        severity=finding.severity,
        category=finding.category,
        description=finding.message,
        rule_ref=finding.rule_ref,
        source_agent=finding.agent,
        evidence=finding.evidence,
        recommendation=finding.recommendation,
    )


def _collect(ucp: UCPResult, match: MatchResult, sanctions: SanctionsResult) -> list[Discrepancy]:
    discrepancies: list[Discrepancy] = []
    seen: set[tuple[str, str]] = set()
    for finding in list(ucp.findings) + list(match.findings) + list(sanctions.findings):
        key = (finding.category, finding.message)
        if key in seen:
            continue
        seen.add(key)
        discrepancies.append(_finding_to_discrepancy(finding))
    order = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.MINOR: 2, Severity.INFO: 3}
    discrepancies.sort(key=lambda item: (order[item.severity], item.id))
    return discrepancies


def _low_confidence_fields(documents: list[ExtractedDocument], threshold: float) -> list[tuple[str, str, float]]:
    flagged = []
    for doc in documents:
        for name, field in doc.fields.items():
            if field.confidence < threshold:
                flagged.append((doc.doc_id, name, field.confidence))
    return flagged


def run(
    context: ContextPacket,
    documents: list[ExtractedDocument],
    ucp: UCPResult,
    match: MatchResult,
    sanctions: SanctionsResult,
) -> tuple[FinalDecision, str, str]:
    policy = load_policy()
    weights = policy["severity_weights"]
    threshold = policy["extraction"]["manual_review_confidence"]

    discrepancies = _collect(ucp, match, sanctions)
    low_conf = _low_confidence_fields(documents, threshold)

    requires_review = False
    if low_conf:
        requires_review = True
        worst = min(item[2] for item in low_conf)
        discrepancies.append(
            Discrepancy(
                id="EXT-LOWCONF-1",
                severity=Severity.MINOR,
                category="low_confidence_extraction",
                description=(
                    f"{len(low_conf)} field(s) extracted below the {threshold:.0%} confidence threshold "
                    f"(lowest {worst:.0%}); route to manual examination."
                ),
                rule_ref="Extraction policy",
                source_agent=AGENT,
                recommendation="Manual review of low-confidence fields before any settlement decision.",
            )
        )

    has_critical = any(d.severity == Severity.CRITICAL for d in discrepancies)
    has_major = any(d.severity == Severity.MAJOR for d in discrepancies)
    has_minor = any(d.severity == Severity.MINOR for d in discrepancies)

    rationale: list[str] = []
    if has_critical and policy["decision"]["freeze_on_sanctions_hit"]:
        action = DecisionAction.FREEZE
        rationale.append("Critical sanctions/compliance hit detected; processing frozen pending escalation.")
    elif requires_review and policy["decision"]["review_on_low_confidence"] and not has_major:
        action = DecisionAction.REVIEW
        rationale.append("Low-confidence extraction routed to manual examination.")
    elif has_major and policy["decision"]["refuse_on_major_discrepancy"]:
        action = DecisionAction.REFUSE
        rationale.append("One or more major discrepancies require refusal under UCP 600 Art. 16.")
    elif has_minor and policy["decision"]["review_on_minor_discrepancy"]:
        action = DecisionAction.REVIEW
        rationale.append("Minor discrepancies require checker review before settlement.")
    else:
        action = DecisionAction.HONOUR
        rationale.append("Documents comply on their face; credit to be honoured.")

    risk_score = min(100.0, float(sum(weights.get(d.severity.value, 0) for d in discrepancies)))

    decision = FinalDecision(
        bundle_id=context.bundle_id,
        action=action,
        rationale=rationale,
        discrepancies=discrepancies,
        sanctions_clear=sanctions.clear,
        requires_manual_review=requires_review or action == DecisionAction.REVIEW,
        risk_score=risk_score,
    )

    discrepancies_md = _render_discrepancies(context, decision)
    swift_draft = build_swift_draft(context, decision)
    return decision, discrepancies_md, swift_draft


def _render_discrepancies(context: ContextPacket, decision: FinalDecision) -> str:
    lines = [
        f"# Discrepancy Report — {context.bundle_id}",
        "",
        f"**Decision:** {decision.action.value}  ",
        f"**Risk score:** {decision.risk_score:.0f}  ",
        f"**Sanctions clear:** {'Yes' if decision.sanctions_clear else 'No'}  ",
        f"**Manual review required:** {'Yes' if decision.requires_manual_review else 'No'}",
        "",
        "## Rationale",
        "",
    ]
    for reason in decision.rationale:
        lines.append(f"- {reason}")
    lines.append("")
    lines.append("## Discrepancies")
    lines.append("")
    if not decision.discrepancies:
        lines.append("No discrepancies identified. Documents comply on their face.")
        return "\n".join(lines) + "\n"

    for item in decision.discrepancies:
        lines.append(f"### [{item.severity.value}] {item.category}")
        lines.append("")
        lines.append(f"- **ID:** {item.id}")
        lines.append(f"- **Detail:** {item.description}")
        if item.rule_ref:
            lines.append(f"- **Rule:** {item.rule_ref}")
        lines.append(f"- **Raised by:** {item.source_agent}")
        if item.recommendation:
            lines.append(f"- **Recommendation:** {item.recommendation}")
        if item.evidence:
            refs = ", ".join(f"{ref.doc_id}:{ref.field} (p{ref.page})" for ref in item.evidence)
            lines.append(f"- **Evidence:** {refs}")
        lines.append("")
    return "\n".join(lines) + "\n"
