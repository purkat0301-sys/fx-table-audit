> **Need to know a rate table is internally consistent before you revalue a ledger? Start here.**
> fx-table-audit reads a CSV of dated FX rates and reports inverse pairs that do not multiply to 1, currency triangles that do not close, missing weekdays, duplicate rows, non-positive rates and large day-to-day jumps.

<div align="center">

# fx-table-audit

**Is this FX table consistent with itself?**

[![CI](https://github.com/purkat0301-sys/fx-table-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/fx-table-audit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

<img src="docs/messy.svg" alt="fx-table-audit reporting an inverse break, a triangle break, a duplicate, a bad rate, a weekday gap and a jump" width="900">

<sub>Real output on the fictional table in <a href="examples">examples/</a>. Made with <a href="https://github.com/purkat0301-sys/readme-shots">readme-shots</a>.</sub>

</div>

---

## Why

A typo in one pair (`USD/EUR` entered as 0.80 next to `EUR/USD` 1.10) will not show up if you only look at each row. The table can still be used to revalue invoices or landed costs. fx-table-audit looks at the table as a whole.

It does **not** fetch live market rates and does not say whether a rate is a good price. It only checks that the numbers you already have agree with each other.

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/fx-table-audit

fx-table-audit rates.csv
```

Accepted layouts: `date,base,quote,rate` or `date,pair,rate` where `pair` is `EURUSD` or `EUR/USD`. Dates are `YYYY-MM-DD`.

## What it checks

| Code | Level | Meaning |
|---|---|---|
| `bad-date`, `bad-pair`, `bad-rate` | error | Not `YYYY-MM-DD`, not a three-letter pair, or a rate that is not a positive number |
| `duplicate` | error | The same date and pair appears twice |
| `inverse-break` | error | `A/B * B/A` differs from 1 by more than `--inverse-tol` (default `0.0001`) |
| `triangle-break` | error | For currencies A, B, C on the same day, `A/C` differs from `A/B * B/C` by more than `--triangle-tol` (default `0.0005` relative) |
| `gap` | warning | A weekday (or any day with `--all-days`) is missing between a pair's first and last date |
| `jump` | warning | A pair moved more than `--jump` (default `0.20`, i.e. 20%) from one dated row to the next |

A missing inverse is not an error: many tables only store one direction. The other direction is used when a triangle needs it (`1/rate`). `--strict` fails the run on warnings too.

Exit codes: `0` clean, `1` errors (or warnings with `--strict`), `2` usage or read error.

## Use it in CI

```yaml
- run: pip install git+https://github.com/purkat0301-sys/fx-table-audit
- run: fx-table-audit rates.csv --strict
```

## Limitations

- It never looks at an external market feed. A table can be perfectly consistent and still be wrong.
- Triangle and inverse checks run per calendar date. A rate on Monday is not compared with a rate on Tuesday except by the jump warning.
- Currency codes are checked only as three letters, not against a live ISO 4217 list.
- Gap detection uses weekdays by default and does not know your market holidays.
- Arithmetic uses Python `Decimal`. Tested on made-up tables, not on a production market-data dump.

## Compared with other options

A GitHub search on 2026-11-30 found no dedicated "FX rate table" auditor of this kind. Trading bots that look for triangular *market* arbitrage are a different job: this tool audits a file you already have. Spreadsheet cross-checks work for a handful of pairs; this one is for a CSV in CI.

## Develop

```bash
python -m pip install -r requirements-dev.txt -e .
python -m pytest
```

Dependencies are pinned in `requirements-dev.txt`, and the workflow actions are pinned to commit SHAs. Plan: [ROADMAP.md](ROADMAP.md). Changes: [CHANGELOG.md](CHANGELOG.md). How it was checked: [docs/EVAL.md](docs/EVAL.md).

Related: [landed-cost](https://github.com/purkat0301-sys/landed-cost), [localtime-audit](https://github.com/purkat0301-sys/localtime-audit).

## License

MIT, see [LICENSE](LICENSE).
