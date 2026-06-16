from __future__ import annotations

from ..schemas import ContextPacket, DecisionAction, FinalDecision


def _field(tag: str, value: str) -> str:
    return f":{tag}:{value}"


def build_mt700(context: ContextPacket) -> str:
    terms = context.lc_terms
    lines = [
        "{1:F01EXAMPLEBANKXXX0000000000}{2:I700ISSUINGBKXXXXN}{4:",
        _field("27", "1/1"),
        _field("40A", "IRREVOCABLE"),
        _field("20", str(terms.get("lc_number", "NONREF"))),
        _field("31C", _swift_date(terms.get("issue_date", ""))),
        _field(
            "31D",
            f"{_swift_date(terms.get('expiry_date', ''))} {terms.get('expiry_place', 'AT COUNTERS OF ISSUING BANK')}",
        ),
        _field("50", context.applicant or ""),
        _field("59", context.beneficiary or ""),
        _field("32B", f"{terms.get('currency', 'USD')}{_amount(terms.get('amount', 0))}"),
        _field(
            "39A",
            f"{int(round(float(terms.get('tolerance_pct', 0) or 0)))}/{int(round(float(terms.get('tolerance_pct', 0) or 0)))}",
        ),
        _field(
            "43P", "ALLOWED" if str(terms.get("partial_shipment", "")).upper().startswith("ALLOW") else "NOT ALLOWED"
        ),
        _field("43T", "ALLOWED" if str(terms.get("transhipment", "")).upper().startswith("ALLOW") else "NOT ALLOWED"),
        _field("44E", str(terms.get("port_of_loading", ""))),
        _field("44F", str(terms.get("port_of_discharge", ""))),
        _field("44C", _swift_date(terms.get("latest_shipment_date", ""))),
        _field("45A", str(terms.get("goods_description", ""))),
        _field(
            "48", f"{terms.get('presentation_period_days', 21)} DAYS AFTER SHIPMENT DATE BUT WITHIN CREDIT VALIDITY"
        ),
        _field("49", "WITHOUT"),
        "-}",
    ]
    return "\n".join(lines)


def build_mt752(context: ContextPacket, decision: FinalDecision) -> str:
    terms = context.lc_terms
    lines = [
        "{1:F01EXAMPLEBANKXXX0000000000}{2:I752NEGOTIATINGN}{4:",
        _field("20", str(terms.get("lc_number", "NONREF"))),
        _field("21", str(terms.get("lc_number", "NONREF"))),
        _field("32B", f"{terms.get('currency', 'USD')}{_amount(terms.get('amount', 0))}"),
        _field("71B", "AUTHORISATION TO PAY/ACCEPT/NEGOTIATE"),
        _field("72", "DOCUMENTS COMPLYING. PROCEED TO SETTLEMENT."),
        "-}",
    ]
    return "\n".join(lines)


def build_refusal_advice(context: ContextPacket, decision: FinalDecision) -> str:
    terms = context.lc_terms
    header = [
        "{1:F01EXAMPLEBANKXXX0000000000}{2:I734ISSUINGBKXXXXN}{4:",
        _field("20", str(terms.get("lc_number", "NONREF"))),
        _field("21", str(terms.get("lc_number", "NONREF"))),
        _field("32A", f"{terms.get('currency', 'USD')}{_amount(terms.get('amount', 0))}"),
        ":77J:DISCREPANCIES NOTED. DOCUMENTS REFUSED PER UCP 600 ART. 16.",
    ]
    for index, item in enumerate(decision.discrepancies, start=1):
        header.append(f"  {index}. [{item.severity.value}] {item.description}")
    header.append(":77B:DOCUMENTS HELD AT DISPOSAL OF PRESENTER PENDING INSTRUCTIONS.")
    header.append("-}")
    return "\n".join(header)


def build_swift_draft(context: ContextPacket, decision: FinalDecision) -> str:
    sections = [
        "=== SWIFT DRAFT (DEMO / NON-PRODUCTION) ===",
        "",
        "--- MT700 ISSUE OF A DOCUMENTARY CREDIT ---",
        build_mt700(context),
        "",
    ]
    if decision.action == DecisionAction.HONOUR:
        sections += ["--- MT752 AUTHORISATION TO PAY/ACCEPT/NEGOTIATE ---", build_mt752(context, decision)]
    elif decision.action in (DecisionAction.REFUSE, DecisionAction.FREEZE):
        sections += ["--- MT734 NOTICE OF REFUSAL ---", build_refusal_advice(context, decision)]
    else:
        sections += [
            "--- PROCESSING NOTE ---",
            "DOCUMENTS ROUTED FOR MANUAL EXAMINATION. NO SETTLEMENT MESSAGE GENERATED.",
        ]
    return "\n".join(sections)


def _amount(value) -> str:
    try:
        number = float(str(value).replace(",", ""))
    except (ValueError, TypeError):
        return "0,00"
    return f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _swift_date(value) -> str:
    text = str(value)
    if len(text) == 10 and text[4] == "-":
        return text[2:].replace("-", "")
    return text
