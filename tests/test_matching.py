from trade_finance.utils.matching import (
    amount_overage_pct,
    days_between,
    name_ratio,
    parse_amount,
    parse_date,
    text_ratio,
)


def test_name_ratio_close_variation():
    score = name_ratio("Globex Trading Co Limited", "Globex Trading Company Limited")
    assert 82 <= score < 95


def test_name_ratio_identical():
    assert name_ratio("Apex Imports Inc", "Apex Imports Inc") == 100


def test_text_ratio_reordered():
    score = text_ratio("stainless steel pumps", "pumps stainless steel")
    assert score >= 90


def test_parse_amount_variants():
    assert parse_amount("USD 100,000.00") == 100000.0
    assert parse_amount("100,300.00") == 100300.0
    assert parse_amount("75000") == 75000.0


def test_amount_overage_pct():
    pct = amount_overage_pct(100300.0, 100000.0)
    assert round(pct, 2) == 0.3


def test_parse_date_formats():
    assert parse_date("2024-06-10").isoformat() == "2024-06-10"
    assert parse_date("10 Jun 2024").isoformat() == "2024-06-10"


def test_days_between():
    assert days_between(parse_date("2024-07-05"), parse_date("2024-06-10")) == 25
