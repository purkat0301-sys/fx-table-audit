# Changelog

## 0.1.0 - 2026-11-30

- Audit a dated FX rate CSV for inverse consistency, currency triangles, duplicate rows, non-positive rates, weekday gaps and large jumps.
- Accepts `base`+`quote` columns or a `pair` column (`EURUSD` / `EUR/USD`).
- `--inverse-tol`, `--triangle-tol`, `--jump`, `--all-days`, `--strict`, `--format json`.
- Zero runtime dependencies. Tests and example outputs are checked on Python 3.10-3.13.
