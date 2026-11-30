import json
from pathlib import Path

from fx_table_audit.cli import main

EX = Path(__file__).resolve().parents[1] / "examples"


def test_clean_exit():
    assert main([str(EX / "rates-clean.csv")]) == 0


def test_messy_exit():
    assert main([str(EX / "rates-messy.csv")]) == 1


def test_json(capsys):
    assert main([str(EX / "rates-messy.csv"), "--format", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["errors"] >= 1
    assert {f["code"] for f in data["findings"]} >= {"inverse-break", "triangle-break", "duplicate", "bad-rate"}


def test_strict_on_gaps_only(tmp_path):
    # a consistent table with a weekday gap should be 0 unless --strict
    p = tmp_path / "g.csv"
    p.write_text(
        "date,base,quote,rate\n"
        "2026-11-23,EUR,USD,1.10\n"
        "2026-11-25,EUR,USD,1.11\n"  # skipped Tuesday 24th
    )
    assert main([str(p)]) == 0
    assert main([str(p), "--strict"]) == 1


def test_pair_column(tmp_path):
    p = tmp_path / "p.csv"
    p.write_text("date,pair,rate\n2026-11-30,EURUSD,1.10\n2026-11-30,USDEUR,0.909090909090909\n")
    assert main([str(p)]) == 0


def test_missing_file():
    assert main(["/no/such/rates.csv"]) == 2


def test_bad_tol():
    from pathlib import Path
    # argparse type error is handled
    assert main([str(EX / "rates-clean.csv"), "--inverse-tol", "nope"]) == 2
