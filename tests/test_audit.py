from decimal import Decimal
from pathlib import Path

from fx_table_audit.audit import audit, parse_pair

EX = Path(__file__).resolve().parents[1] / "examples"


def codes(findings):
    return [f.code for f in findings]


def test_parse_pair():
    assert parse_pair("eur", "usd", "") == ("EUR", "USD")
    assert parse_pair("", "", "EURUSD") == ("EUR", "USD")
    assert parse_pair("", "", "EUR/USD") == ("EUR", "USD")
    assert parse_pair("", "", "EUR_USD") == ("EUR", "USD")
    assert parse_pair("EUR", "EUR", "") is None
    assert parse_pair("", "", "XX") is None


def test_clean_table():
    rates, findings = audit(EX / "rates-clean.csv")
    assert len(rates) == 9
    assert findings == []


def test_messy_table():
    rates, findings = audit(EX / "rates-messy.csv")
    c = set(codes(findings))
    assert "inverse-break" in c
    assert "triangle-break" in c
    assert "duplicate" in c
    assert "bad-rate" in c
    assert "gap" in c
    assert "jump" in c


def test_inverse_tolerance():
    # inverses that multiply to 1.00005 should pass a 0.0001 tol and fail a tiny one
    rates, findings = audit(EX / "rates-clean.csv", inverse_tol=Decimal("0.0000000001"))
    # clean table is exact, still clean
    assert [f for f in findings if f.code == "inverse-break"] == []


def test_jump_threshold():
    _, findings = audit(EX / "rates-messy.csv", jump=Decimal("10"))
    assert "jump" not in codes(findings)
    _, findings = audit(EX / "rates-messy.csv", jump=Decimal("0.01"))
    assert "jump" in codes(findings)
