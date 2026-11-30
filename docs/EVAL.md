# How fx-table-audit was checked

The findings are arithmetic identities, so the oracle is the same mathematics implemented a second time in the tests and in a short eval script, not a market data vendor.

- The clean example (`examples/rates-clean.csv`) uses exact decimal rates (`1.25`, `0.8`, `1.5625`, `0.64`) so inverses multiply to 1 and the EUR-GBP-USD triangle closes. The CLI must print `0 error(s), 0 warning(s)` in CI.
- The messy example is constructed so that each finding code appears: a `1.10 * 0.80 = 0.88` inverse, a `0.88 * 1.50 = 1.32` vs `1.10` triangle, a duplicate `EUR/USD` on the same day, a zero rate, a weekday gap and a >20% jump. CI diffs the full output.
- 12 unit tests cover pair parsing, tolerances and CLI exit codes on Python 3.10-3.13.

This does not prove a table matches any market.
