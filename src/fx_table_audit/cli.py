"""Command line for fx-table-audit."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import __version__
from .audit import audit


def _dec(s: str, name: str) -> Decimal:
    try:
        v = Decimal(s)
    except InvalidOperation as e:
        raise argparse.ArgumentTypeError(f"{name} is not a number") from e
    if v < 0:
        raise argparse.ArgumentTypeError(f"{name} must be >= 0")
    return v


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="fx-table-audit",
        description="Audit an FX rate table for inverse and triangle consistency, missing weekdays and large jumps.",
    )
    p.add_argument("--version", action="version", version=f"fx-table-audit {__version__}")
    p.add_argument("file")
    p.add_argument("--inverse-tol", default="0.0001", help="max |base/quote * quote/base - 1| (default 0.0001)")
    p.add_argument("--triangle-tol", default="0.0005", help="max relative error for a triangle (default 0.0005)")
    p.add_argument("--jump", default="0.20", help="warn when a pair moves more than this fraction day to day (default 0.20)")
    p.add_argument("--all-days", action="store_true", help="treat weekend gaps as missing too")
    p.add_argument("--date-col")
    p.add_argument("--base-col")
    p.add_argument("--quote-col")
    p.add_argument("--pair-col")
    p.add_argument("--rate-col")
    p.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
    p.add_argument("--format", choices=("text", "json"), default="text")
    a = p.parse_args(argv)
    try:
        inv = _dec(a.inverse_tol, "--inverse-tol")
        tri = _dec(a.triangle_tol, "--triangle-tol")
        jump = _dec(a.jump, "--jump")
    except argparse.ArgumentTypeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        rates, findings = audit(
            Path(a.file),
            inverse_tol=inv,
            triangle_tol=tri,
            jump=jump,
            weekdays_only=not a.all_days,
            date_col=a.date_col,
            base_col=a.base_col,
            quote_col=a.quote_col,
            pair_col=a.pair_col,
            rate_col=a.rate_col,
        )
    except (OSError, ValueError, UnicodeDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    errors = [f for f in findings if f.level == "error"]
    warnings = [f for f in findings if f.level == "warning"]
    pairs = {(r.base, r.quote) for r in rates}
    if a.format == "json":
        json.dump(
            {
                "rows": len(rates),
                "pairs": len(pairs),
                "errors": len(errors),
                "warnings": len(warnings),
                "findings": [f.__dict__ for f in findings],
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
    else:
        print(f"{len(rates)} rate(s), {len(pairs)} pair(s): {len(errors)} error(s), {len(warnings)} warning(s)")
        for f in findings:
            print(f"  {f.line()}")
    if errors or (a.strict and warnings):
        return 1
    return 0
