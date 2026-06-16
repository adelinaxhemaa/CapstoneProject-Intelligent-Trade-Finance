from __future__ import annotations

from datetime import date, datetime

from rapidfuzz import fuzz


def name_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return float(fuzz.token_sort_ratio(_normalize(a), _normalize(b)))


def text_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return float(fuzz.token_set_ratio(_normalize(a), _normalize(b)))


def _normalize(value: str) -> str:
    return " ".join(value.lower().replace(",", " ").replace(".", " ").split())


def parse_amount(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.replace(",", "").replace("USD", "").replace("EUR", "").replace("GBP", "").replace("$", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def amount_overage_pct(invoice_amount: float, credit_amount: float) -> float:
    if credit_amount <= 0:
        return 0.0
    return round((invoice_amount - credit_amount) / credit_amount * 100.0, 4)


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    formats = ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%d %B %Y", "%Y/%m/%d"]
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def days_between(later: date, earlier: date) -> int:
    return (later - earlier).days
