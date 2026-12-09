# Perp Position Checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py)
[![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/perp-rules.md)

Check a perpetual futures position's liquidation and funding risk — liquidation distance in percent, effective leverage, projected equity at your expected price move, funding paid or received over your horizon, mark/index deviation, and venue audit risk — scored 0 to 100, with a **HOLD**, **TRIM**, or **CLOSE NOW** verdict.

No network calls. No API key. Python 3 standard library only.

## Quick start

```bash
python3 scripts/check.py --input snapshot.json --output report.json
```

Example output:

```
MOON-PERP long on MoonPerp: 0/100 — CLOSE NOW
Leverage 25.0x, liquidation 1.5% away (~0.7880), funding -5,400.00 USD over 30d
HARD BLOCKER: At the expected -10.0% move, projected equity $-3,000.00 hits maintenance margin $1,250.00 — that move liquidates the position.
HARD BLOCKER: Funding over 30d ($5,400.00) alone consumes all equity ($2,000.00).
-35 [liq_distance_critical] Liquidation is only 1.5% away — one wick ends it.
```

## How it works

1. Gather position facts (side, entry/mark price, notional, equity, maintenance margin %, signed funding rate per 8h, horizon, expected price move, venue audit, index price) into one JSON snapshot — see `reference/perp-rules.md`.
2. Run `scripts/check.py`; it computes effective leverage, liquidation distance, approx. liquidation price, projected equity, and funding over the horizon, scores the position, and writes a JSON report.
3. Read the verdict before acting: **HOLD** (90–100), **TRIM** (60–89), or **CLOSE NOW** (0–59, or any hard blocker).

Hard blockers — any one ends the check at CLOSE NOW:
- Equity at or below maintenance margin (already liquidatable)
- Projected equity at or below maintenance at your expected move
- Funding paid over the horizon alone consumes all equity

Deductions — score starts at 100:

| Deduction | Flag |
| --- | --- |
| −35 / −25 / −15 / −5 | Liquidation distance <5% / <10% / <20% / <35% |
| −20 / −15 / −10 / −5 | Effective leverage >20x / >10x / >5x / >3x |
| −20 / −10 / −5 | Funding paid over horizon >10% / >5% / >2% of equity |
| −10 / −5 | Paying funding rate >0.1% / >0.05% per 8h |
| −15 / −5 | Projected liquidation distance <5% / <10% after expected move |
| −15 / −10 / −5 | Mark/index deviation >1% / >0.5% / >0.2% |
| −15 | Venue/contracts not audited |
| −10 | No spare funds to top up |
| −5 | Position >20% underwater vs entry |

## Examples

- `examples/sample-hold.json` — BTC long 2x, liquidation 49.5% away, receiving funding → **100/100, HOLD**.
- `examples/sample-trim.json` — ETH long 6.7x, liquidation 14% away, paying funding → **65/100, TRIM**.
- `examples/sample-close-now.json` — MOON long 25x, liquidation 1.5% away, extreme funding, unaudited → **0/100, CLOSE NOW**.

Each example's verified report is `examples/sample-report-*.json`. Sample data is invented, not a real position.

## License

MIT — see [LICENSE](LICENSE).
