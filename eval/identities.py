#!/usr/bin/env python3
"""Re-check the example tables with straightforward Decimal identities."""
from decimal import Decimal
from pathlib import Path
import csv, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fx_table_audit.audit import audit

def main() -> int:
    rates, findings = audit(ROOT / "examples/rates-clean.csv")
    assert findings == [], findings
    # inverses
    by = {(r.day, r.base, r.quote): r.rate for r in rates}
    for (day, a, b), rate in list(by.items()):
        inv = by.get((day, b, a))
        if inv is not None:
            assert abs(rate * inv - 1) < Decimal("0.0000001"), (day, a, b, rate, inv)
    _, messy = audit(ROOT / "examples/rates-messy.csv")
    codes = {f.code for f in messy}
    assert {"inverse-break", "triangle-break", "duplicate", "bad-rate", "gap", "jump"} <= codes, codes
    print("identities: clean table exact; messy table has all expected finding codes")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
