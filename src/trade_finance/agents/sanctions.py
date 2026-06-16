from __future__ import annotations

from ..config import load_sanctions_lists
from ..schemas import (
    ContextPacket,
    DocumentType,
    EvidenceRef,
    ExtractedDocument,
    Finding,
    SanctionsHit,
    SanctionsResult,
    Severity,
)
from ..utils.matching import name_ratio

AGENT = "E:Sanctions"

_NAME_HIT_RATIO = 88.0


def _country_code(value: str) -> str:
    lookup = {
        "north korea": "KP",
        "iran": "IR",
        "syria": "SY",
        "cuba": "CU",
        "russia": "RU",
        "china": "CN",
        "india": "IN",
        "germany": "DE",
        "united states": "US",
        "united kingdom": "GB",
        "netherlands": "NL",
        "singapore": "SG",
        "uae": "AE",
        "united arab emirates": "AE",
    }
    raw = (value or "").strip()
    if len(raw) == 2:
        return raw.upper()
    return lookup.get(raw.lower(), raw.upper())


def run(context: ContextPacket, documents: list[ExtractedDocument]) -> SanctionsResult:
    lists = load_sanctions_lists()
    result = SanctionsResult()
    result.screened_parties = list(context.parties)
    result.screened_vessels = list(context.vessels)
    result.screened_jurisdictions = sorted({_country_code(code) for code in context.jurisdictions})

    _screen_entities(result, context, lists)
    _screen_vessels(result, context, documents, lists)
    _screen_jurisdictions(result, context, documents, lists)
    _screen_pep(result, context, lists)
    _screen_dual_use(result, documents, lists)

    result.clear = len(result.hits) == 0
    return result


def _screen_entities(result, context, lists):
    for party in context.parties:
        for entity in lists.get("sanctioned_entities", []):
            names = [entity["name"]] + entity.get("aliases", [])
            best = max((name_ratio(party, name) for name in names), default=0.0)
            if best >= _NAME_HIT_RATIO:
                result.hits.append(
                    SanctionsHit(
                        subject=party,
                        subject_type=entity.get("type", "entity"),
                        list_name=entity["program"].split("-")[0],
                        program=entity["program"],
                        match_score=round(best, 1),
                        evidence=f"Party '{party}' matches listed entity '{entity['name']}' ({best:.0f}%).",
                        false_positive_risk="low" if best >= 96 else "medium",
                    )
                )
                result.findings.append(
                    Finding(
                        id=f"SANC-ENT-{len(result.findings) + 1}",
                        agent=AGENT,
                        category="sanctioned_party",
                        severity=Severity.CRITICAL,
                        confidence=round(best / 100.0, 3),
                        message=f"Named party '{party}' matches sanctioned entity '{entity['name']}' on {entity['program']}.",
                        rule_ref=entity["program"],
                        recommendation="Freeze processing and escalate to compliance immediately.",
                    )
                )


def _screen_vessels(result, context, documents, lists):
    for vessel in context.vessels:
        for listed in lists.get("sanctioned_vessels", []):
            score = name_ratio(vessel, listed["name"])
            if score >= _NAME_HIT_RATIO:
                result.hits.append(
                    SanctionsHit(
                        subject=vessel,
                        subject_type="vessel",
                        list_name=listed["program"].split("-")[0],
                        program=listed["program"],
                        match_score=round(score, 1),
                        evidence=f"Vessel '{vessel}' matches listed vessel '{listed['name']}' (IMO {listed.get('imo')}).",
                    )
                )
                result.findings.append(
                    Finding(
                        id=f"SANC-VES-{len(result.findings) + 1}",
                        agent=AGENT,
                        category="sanctioned_vessel",
                        severity=Severity.CRITICAL,
                        confidence=round(score / 100.0, 3),
                        message=f"Carrying vessel '{vessel}' is sanctioned under {listed['program']}.",
                        rule_ref=listed["program"],
                        recommendation="Freeze processing: sanctioned vessel.",
                    )
                )


def _screen_jurisdictions(result, context, documents, lists):
    embargoed = {item["code"]: item for item in lists.get("embargoed_countries", [])}
    high_risk_flags = {item["code"] for item in lists.get("high_risk_flag_states", [])}
    tiers = lists.get("country_risk_tiers", {})

    bl = next((doc for doc in documents if doc.doc_type == DocumentType.BILL_OF_LADING), None)
    flag_state = _country_code(bl.value("flag_state")) if bl and bl.value("flag_state") else None

    seen = set(result.screened_jurisdictions)
    if flag_state:
        seen.add(flag_state)
    for code in sorted(seen):
        if code in embargoed:
            evidence = []
            if bl and code == flag_state:
                field = bl.fields.get("flag_state")
                if field:
                    evidence = [EvidenceRef(doc_id=bl.doc_id, field="flag_state", page=field.page, bbox=field.bbox)]
            result.hits.append(
                SanctionsHit(
                    subject=code,
                    subject_type="jurisdiction",
                    list_name="EMBARGO",
                    program=embargoed[code]["program"],
                    match_score=100.0,
                    evidence=f"Jurisdiction {code} ({embargoed[code]['name']}) is under comprehensive embargo.",
                )
            )
            result.findings.append(
                Finding(
                    id=f"SANC-JUR-{len(result.findings) + 1}",
                    agent=AGENT,
                    category="embargoed_jurisdiction",
                    severity=Severity.CRITICAL,
                    message=f"Transaction touches embargoed jurisdiction {code} ({embargoed[code]['name']}).",
                    rule_ref=embargoed[code]["program"],
                    evidence=evidence,
                    recommendation="Freeze processing: embargoed jurisdiction involved.",
                )
            )
        elif code in high_risk_flags:
            field = bl.fields.get("flag_state") if bl else None
            evidence = (
                [EvidenceRef(doc_id=bl.doc_id, field="flag_state", page=field.page, bbox=field.bbox)]
                if (bl and field and code == flag_state)
                else []
            )
            result.hits.append(
                SanctionsHit(
                    subject=code,
                    subject_type="flag_state",
                    list_name="HIGH-RISK-FLAG",
                    program="High-risk flag state",
                    match_score=100.0,
                    evidence=f"Vessel flag state {code} is on the high-risk flag-state list.",
                )
            )
            result.findings.append(
                Finding(
                    id=f"SANC-FLAG-{len(result.findings) + 1}",
                    agent=AGENT,
                    category="high_risk_flag_state",
                    severity=Severity.CRITICAL,
                    message=f"Vessel flag state {code} triggers an immediate processing freeze.",
                    rule_ref="High-risk flag state policy",
                    evidence=evidence,
                    recommendation="Freeze processing: high-risk vessel flag state.",
                )
            )
        elif tiers.get(code, 0) >= 4:
            result.findings.append(
                Finding(
                    id=f"SANC-TIER-{len(result.findings) + 1}",
                    agent=AGENT,
                    category="elevated_country_risk",
                    severity=Severity.MINOR,
                    message=f"Jurisdiction {code} is rated country-risk tier {tiers.get(code)}.",
                    rule_ref="Country risk tiering",
                    recommendation="Enhanced due diligence recommended for elevated-risk jurisdiction.",
                )
            )


def _screen_pep(result, context, lists):
    for party in context.parties:
        for pep in lists.get("pep_list", []):
            if name_ratio(party, pep["name"]) >= 92:
                result.pep_matches.append(party)
                result.findings.append(
                    Finding(
                        id=f"SANC-PEP-{len(result.findings) + 1}",
                        agent=AGENT,
                        category="politically_exposed_person",
                        severity=Severity.MINOR,
                        message=f"Party '{party}' matches a politically exposed person ({pep['role']}, {pep['country']}).",
                        rule_ref="PEP screening",
                        recommendation="Enhanced due diligence for PEP involvement.",
                    )
                )


def _screen_dual_use(result, documents, lists):
    keywords = [keyword.lower() for keyword in lists.get("dual_use_keywords", [])]
    for doc in documents:
        description = (doc.value("goods_description") or "").lower()
        for keyword in keywords:
            if keyword in description and keyword not in result.dual_use_flags:
                result.dual_use_flags.append(keyword)
                result.findings.append(
                    Finding(
                        id=f"SANC-DU-{len(result.findings) + 1}",
                        agent=AGENT,
                        category="dual_use_goods",
                        severity=Severity.MAJOR,
                        message=f"Goods description references potential dual-use item '{keyword}'.",
                        rule_ref="Dual-use export controls",
                        recommendation="Escalate for export-control licensing review.",
                    )
                )
