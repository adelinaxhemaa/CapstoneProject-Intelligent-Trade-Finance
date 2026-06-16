import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture(scope="session")
def all_states():
    from trade_finance.pipeline import run_all

    states = run_all()
    return {state["bundle"].bundle_id: state for state in states}
