# Perp Position Rules

Schema, formulas, weights, hard blockers, verdict bands for
`scripts/check.py`. No network, no API key.

## Snapshot schema (one JSON object)

Required:
- `venue` (string), `symbol` (string), `side` (`long`/`short`)
- `entry_price`, `mark_price` (numbers > 0)
- `position_notional_usd` — current notional value of the position
- `equity_usd` — current margin equity backing the position
- `maintenance_margin_pct` — venue maintenance margin, % of notional
- `funding_rate_pct_per_8h` — signed; positive = longs pay shorts,
  negative = shorts pay longs
- `horizon_days` — how long you plan to hold
- `expected_price_change_pct` — signed underlying move to stress-test
  (e.g. `-10` = price falls 10%)
- `venue_audited` (bool)

Optional (missing = listed in `unknown_facts`, no deduction):
- `index_price` — for mark/index deviation
- `can_top_up` (bool) — spare funds to add margin

## Formulas

- Effective leverage = notional / equity
- Maintenance margin USD = notional × maintenance_margin_pct / 100
- Liquidation distance % = (equity − maintenance USD) / notional × 100
  (adverse move that takes equity down to maintenance)
- Approx. liquidation price = mark × (1 − direction × distance / 100),
  direction +1 long, −1 short. Approximation: venues differ on fees,
  tiered maintenance, and partial liquidation — always confirm the
  venue's own liquidation price.
- Projected equity = equity + direction × notional × expected % / 100
- Funding over horizon = notional × |rate| / 100 × 3 × horizon_days
  (paid every 8 hours). You pay when long + positive rate, or
  short + negative rate; otherwise you receive.
- Mark/index deviation % = |mark / index − 1| × 100

## Hard blockers (any one → CLOSE NOW)

- Equity at or below maintenance margin (already liquidatable)
- Projected equity at or below maintenance at the expected move
- Funding paid over the horizon alone consumes all equity

## Deductions (score starts at 100)

| Deduction | Flag |
| --- | --- |
| −35 / −25 / −15 / −5 | Liquidation distance <5% / <10% / <20% / <35% |
| −20 / −15 / −10 / −5 | Leverage >20x / >10x / >5x / >3x |
| −20 / −10 / −5 | Funding paid over horizon >10% / >5% / >2% of equity |
| −10 / −5 | Paying funding rate >0.1% / >0.05% per 8h |
| −15 / −5 | Projected liquidation distance <5% / <10% after expected move |
| −15 / −10 / −5 | Mark/index deviation >1% / >0.5% / >0.2% |
| −15 | Venue/contracts not audited |
| −10 | No spare funds to top up |
| −5 | Position >20% underwater vs entry |

## Verdict bands

- **HOLD** 90–100
- **TRIM** 60–89 (reduce size/leverage or add margin)
- **CLOSE NOW** 0–59, or any hard blocker

A verdict is not a promise: funding flips sign, mark price wicks,
and maintenance tiers change with size. Re-check live before acting.
