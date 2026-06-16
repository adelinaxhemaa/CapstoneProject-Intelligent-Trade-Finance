from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _load_env() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    import os

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and value and key not in os.environ:
            os.environ[key] = value


_load_env()


from trade_finance.bundles import list_bundles
from trade_finance.pipeline import run_all, run_pipeline
from trade_finance.run_context import runs_root

DECISION_LABEL = {
    "HONOUR": "HONOUR PAYMENT",
    "REFUSE": "REFUSE (Art. 16 advice)",
    "REVIEW": "MANUAL REVIEW",
    "FREEZE": "PROCESSING FREEZE",
}

BAR = "=" * 78


def _print_header(title: str) -> None:
    print(BAR)
    print(title)
    print(BAR)


def _summarise(state) -> None:
    decision = state["decision"]
    metrics = state["metrics"]
    bundle = state["bundle"]
    expected = bundle.expected_decision
    label = DECISION_LABEL.get(decision.action.value, decision.action.value)

    status = ""
    if expected:
        status = "  [matches expected]" if expected == decision.action.value else f"  [expected {expected}]"

    print()
    print(f"BUNDLE  : {bundle.bundle_id}")
    print(f"DECISION: {label}{status}")
    print(
        f"RISK    : {decision.risk_score:.0f}/100   sanctions_clear={decision.sanctions_clear}   review={decision.requires_manual_review}"
    )
    print(
        f"METRICS : {metrics.documents_processed} docs | {metrics.fields_extracted} fields "
        f"| conf {metrics.mean_extraction_confidence:.2f} | {metrics.discrepancies_total} discrepancies "
        f"({metrics.discrepancies_major} major / {metrics.discrepancies_minor} minor)"
    )
    if decision.rationale:
        print("RATIONALE:")
        for line in decision.rationale:
            print(f"   - {line}")
    if decision.discrepancies:
        print("DISCREPANCIES:")
        for d in decision.discrepancies:
            print(f"   [{d.severity.value}] {d.category}: {d.description}")
    print(f"ARTIFACTS: {runs_root() / bundle.bundle_id}")


def run_one(bundle_id: str) -> int:
    if bundle_id not in list_bundles():
        print(f"Unknown bundle '{bundle_id}'. Available: {', '.join(list_bundles())}")
        return 1
    _print_header("INTELLIGENT TRADE FINANCE  —  SINGLE BUNDLE RUN")
    state = run_pipeline(bundle_id)
    _summarise(state)
    return 0


def run_everything() -> int:
    _print_header("INTELLIGENT TRADE FINANCE  —  MULTI-AGENT EXAMINATION DEMO")
    states = run_all()
    matches = 0
    rows = []
    for state in states:
        _summarise(state)
        decision = state["decision"]
        bundle = state["bundle"]
        expected = bundle.expected_decision
        if expected and expected == decision.action.value:
            matches += 1
        rows.append((bundle.bundle_id, decision.action.value, expected or "-"))

    print()
    _print_header("SUMMARY")
    print(f"{'BUNDLE':38s} {'DECISION':10s} {'EXPECTED':10s}")
    for bid, got, exp in rows:
        marker = "" if exp == "-" else ("  ok" if exp == got else "  <-- differs")
        print(f"{bid:38s} {got:10s} {exp:10s}{marker}")
    expected_total = sum(1 for _, _, exp in rows if exp != "-")
    print()
    print(f"Decisions matching expected scenario outcomes: {matches}/{expected_total}")
    print(f"All run artifacts written under: {runs_root()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Intelligent Trade Finance multi-agent demo")
    parser.add_argument("--bundle", help="Run a single bundle by id (default: run all)")
    parser.add_argument("--list", action="store_true", help="List available bundles and exit")
    parser.add_argument("--json", action="store_true", help="Print the final decision as JSON (single bundle only)")
    args = parser.parse_args()

    if args.list:
        for bid in list_bundles():
            print(bid)
        return 0

    if args.bundle:
        if args.json:
            state = run_pipeline(args.bundle)
            print(json.dumps(state["decision"].model_dump(mode="json"), indent=2, sort_keys=True))
            return 0
        return run_one(args.bundle)

    return run_everything()


if __name__ == "__main__":
    raise SystemExit(main())
