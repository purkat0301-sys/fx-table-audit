"""Audit an FX rate table for inverse and triangle consistency, gaps and jumps."""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_EVEN, InvalidOperation
from pathlib import Path

PAIR_RE = re.compile(r"^([A-Za-z]{3})[\/_\-]?([A-Za-z]{3})$")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
CCY_RE = re.compile(r"^[A-Za-z]{3}$")


@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    message: str
    date: str = ""
    pair: str = ""

    def line(self) -> str:
        loc = " / ".join(x for x in (self.date, self.pair) if x) or "table"
        return f"{loc}: {self.level}: {self.code}: {self.message}"


@dataclass(frozen=True)
class Rate:
    day: date
    base: str
    quote: str
    rate: Decimal
    row: int

    @property
    def pair(self) -> str:
        return f"{self.base}/{self.quote}"


def parse_day(s: str) -> date | None:
    m = DATE_RE.match(s.strip())
    if not m:
        return None
    y, mo, d = map(int, m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def parse_pair(base: str, quote: str, pair: str) -> tuple[str, str] | None:
    if base.strip() and quote.strip():
        b, q = base.strip().upper(), quote.strip().upper()
        if CCY_RE.match(b) and CCY_RE.match(q) and b != q:
            return b, q
        return None
    m = PAIR_RE.match((pair or "").strip())
    if not m:
        return None
    b, q = m.group(1).upper(), m.group(2).upper()
    if b == q:
        return None
    return b, q


def _dec(s: str) -> Decimal | None:
    t = s.strip().replace(" ", "").replace(",", "")
    if not t:
        return None
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None
    if v.is_nan() or v.is_infinite():
        return None
    return v


def _open(path: Path) -> io.StringIO:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return io.StringIO(data.decode("utf-16"))
    return io.StringIO(data.decode("utf-8-sig"))


def _col(headers: list[str], aliases: tuple[str, ...], explicit: str | None) -> str | None:
    if explicit:
        lower = {h.lower(): h for h in headers}
        return lower.get(explicit.lower()) if explicit not in headers else explicit
    lower = {h.lower().strip().replace(" ", "_"): h for h in headers}
    for a in aliases:
        if a in lower:
            return lower[a]
    return None


def load_rates(
    path: Path,
    *,
    date_col: str | None = None,
    base_col: str | None = None,
    quote_col: str | None = None,
    pair_col: str | None = None,
    rate_col: str | None = None,
) -> tuple[list[Rate], list[Finding]]:
    findings: list[Finding] = []
    rates: list[Rate] = []
    with _open(path) as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"{path}: no header row")
        headers = list(reader.fieldnames)
        c_date = _col(headers, ("date", "day", "valuedate", "value_date", "asof", "as_of"), date_col)
        c_base = _col(headers, ("base", "base_ccy", "base_currency", "from", "ccy_from"), base_col)
        c_quote = _col(headers, ("quote", "quote_ccy", "quote_currency", "to", "ccy_to", "counter"), quote_col)
        c_pair = _col(headers, ("pair", "ccy_pair", "symbol", "instrument"), pair_col)
        c_rate = _col(headers, ("rate", "fx", "fx_rate", "price", "mid"), rate_col)
        if c_date is None or c_rate is None:
            raise ValueError(f"{path}: need a date column and a rate column")
        if c_base is None and c_quote is None and c_pair is None:
            raise ValueError(f"{path}: need base and quote columns, or a pair column")
        for i, rec in enumerate(reader, start=1):
            raw_d = (rec.get(c_date) or "").strip()
            day = parse_day(raw_d)
            if day is None:
                findings.append(Finding("error", "bad-date", f"row {i}: {raw_d!r} is not YYYY-MM-DD", raw_d, ""))
                continue
            pair = parse_pair(rec.get(c_base or "", "") or "", rec.get(c_quote or "", "") or "", rec.get(c_pair or "", "") or "")
            if pair is None:
                findings.append(Finding("error", "bad-pair", f"row {i}: could not read a currency pair", raw_d, ""))
                continue
            rate = _dec(rec.get(c_rate) or "")
            if rate is None or rate <= 0:
                findings.append(Finding("error", "bad-rate", f"row {i}: rate must be a positive number", raw_d, f"{pair[0]}/{pair[1]}"))
                continue
            rates.append(Rate(day, pair[0], pair[1], rate, i))
    return rates, findings


def _index(rates: list[Rate]) -> tuple[dict[tuple[date, str, str], Rate], list[Finding]]:
    idx: dict[tuple[date, str, str], Rate] = {}
    findings: list[Finding] = []
    for r in rates:
        key = (r.day, r.base, r.quote)
        if key in idx:
            findings.append(Finding("error", "duplicate", f"rows {idx[key].row} and {r.row} both have this pair", r.day.isoformat(), r.pair))
        else:
            idx[key] = r
    return idx, findings


def audit_inverses(idx: dict[tuple[date, str, str], Rate], tol: Decimal) -> list[Finding]:
    out: list[Finding] = []
    seen: set[tuple[date, str, str]] = set()
    for (day, base, quote), r in idx.items():
        key = (day, min(base, quote), max(base, quote))
        if key in seen:
            continue
        inv = idx.get((day, quote, base))
        if inv is None:
            continue
        seen.add(key)
        product = r.rate * inv.rate
        # |product - 1| / 1, plus a relative view
        err = abs(product - 1)
        if err > tol:
            out.append(
                Finding(
                    "error",
                    "inverse-break",
                    f"{r.pair}={r.rate} and {inv.pair}={inv.rate} multiply to {product.normalize()} (tolerance {tol})",
                    day.isoformat(),
                    r.pair,
                )
            )
    return out


def audit_triangles(idx: dict[tuple[date, str, str], Rate], tol: Decimal) -> list[Finding]:
    out: list[Finding] = []
    # Group currencies present on each day (as either base or quote)
    by_day: dict[date, set[str]] = defaultdict(set)
    for day, base, quote in idx:
        by_day[day].add(base)
        by_day[day].add(quote)

    def rate(day: date, a: str, b: str) -> Decimal | None:
        if a == b:
            return Decimal(1)
        direct = idx.get((day, a, b))
        if direct:
            return direct.rate
        inv = idx.get((day, b, a))
        if inv:
            return (Decimal(1) / inv.rate)
        return None

    reported: set[tuple] = set()
    for day, ccys in by_day.items():
        codes = sorted(ccys)
        for i, a in enumerate(codes):
            for j, b in enumerate(codes):
                if j <= i:
                    continue
                for c in codes:
                    if c == a or c == b:
                        continue
                    ab, bc, ac = rate(day, a, b), rate(day, b, c), rate(day, a, c)
                    if ab is None or bc is None or ac is None:
                        continue
                    implied = ab * bc
                    if ac == 0:
                        continue
                    rel = abs(implied - ac) / ac
                    if rel > tol:
                        trip = tuple(sorted((a, b, c)))
                        mark = (day, trip)
                        if mark in reported:
                            continue
                        reported.add(mark)
                        out.append(
                            Finding(
                                "error",
                                "triangle-break",
                                f"{a}/{c} is {ac} but {a}/{b} x {b}/{c} implies {implied.normalize()} (relative error {rel:.4f}, tolerance {tol})",
                                day.isoformat(),
                                f"{a}/{c}",
                            )
                        )
    return out


def audit_gaps(rates: list[Rate], weekdays_only: bool = True) -> list[Finding]:
    out: list[Finding] = []
    by_pair: dict[tuple[str, str], list[date]] = defaultdict(list)
    for r in rates:
        by_pair[(r.base, r.quote)].append(r.day)
    for (base, quote), days in by_pair.items():
        days = sorted(set(days))
        if len(days) < 2:
            continue
        expected = []
        d = days[0]
        while d <= days[-1]:
            if not weekdays_only or d.weekday() < 5:
                expected.append(d)
            d += timedelta(days=1)
        have = set(days)
        missing = [x for x in expected if x not in have]
        if not missing:
            continue
        # report a compact range
        shown = ", ".join(x.isoformat() for x in missing[:5])
        extra = f" and {len(missing) - 5} more" if len(missing) > 5 else ""
        out.append(
            Finding(
                "warning",
                "gap",
                f"{len(missing)} missing {'weekday' if weekdays_only else 'day'}(s) between {days[0]} and {days[-1]}: {shown}{extra}",
                "",
                f"{base}/{quote}",
            )
        )
    return out


def audit_jumps(rates: list[Rate], threshold: Decimal) -> list[Finding]:
    out: list[Finding] = []
    by_pair: dict[tuple[str, str], list[Rate]] = defaultdict(list)
    for r in rates:
        by_pair[(r.base, r.quote)].append(r)
    for (base, quote), items in by_pair.items():
        items = sorted(items, key=lambda r: r.day)
        for prev, cur in zip(items, items[1:]):
            if prev.rate == 0:
                continue
            change = abs(cur.rate - prev.rate) / prev.rate
            if change > threshold:
                out.append(
                    Finding(
                        "warning",
                        "jump",
                        f"rate moved from {prev.rate} on {prev.day} to {cur.rate} on {cur.day} ({(change * 100).quantize(Decimal('0.1'))}%)",
                        cur.day.isoformat(),
                        f"{base}/{quote}",
                    )
                )
    return out


def audit(
    path: Path,
    *,
    inverse_tol: Decimal = Decimal("0.0001"),
    triangle_tol: Decimal = Decimal("0.0005"),
    jump: Decimal = Decimal("0.20"),
    weekdays_only: bool = True,
    date_col: str | None = None,
    base_col: str | None = None,
    quote_col: str | None = None,
    pair_col: str | None = None,
    rate_col: str | None = None,
) -> tuple[list[Rate], list[Finding]]:
    rates, findings = load_rates(
        path, date_col=date_col, base_col=base_col, quote_col=quote_col, pair_col=pair_col, rate_col=rate_col
    )
    idx, dup = _index(rates)
    findings.extend(dup)
    findings.extend(audit_inverses(idx, inverse_tol))
    findings.extend(audit_triangles(idx, triangle_tol))
    findings.extend(audit_gaps(rates, weekdays_only=weekdays_only))
    findings.extend(audit_jumps(rates, jump))
    return rates, findings
