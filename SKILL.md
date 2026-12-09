---
name: perp-position-checker
description: Check a perpetual futures position's liquidation and funding risk — liquidation distance in percent, effective leverage, projected equity at an expected price move, funding paid or received over the horizon, mark/index deviation, and venue audit risk — with a HOLD, TRIM, or CLOSE NOW verdict. No network, no API key.
summary: Read a perp position snapshot against liquidation distance, leverage, funding bleed, and mark deviation, score it 0 to 100, and say plainly whether to hold, trim, or close now.
version: 1.0.0
tags: [perpetuals, futures, funding-rate, liquidation, leverage, margin, DeFi, crypto, trading]
keywords: [is my perp position safe, liquidation distance, funding rate cost, should I close my long, leverage check]
use_cases:
  - Decide whether to hold, trim, or close a perp position
  - See how far price can move against you before liquidation, in percent
  - Catch funding bleed that quietly eats equity over the holding horizon
  - Tell receiving funding from paying an extreme rate
docs_url: https://github.com/mrsaepudin40/perp-position-checker
---

# Perp Position Checker

Check a perpetual futures position before the wick does:
liquidation distance, effective leverage, projected
equity at your expected price move, funding paid or
received over your horizon, mark/index deviation, and
venue audit risk — scored 0 to 100, verdict **HOLD**,
**TRIM**, or **CLOSE NOW**.

Use when the user asks whether a perp long/short is
safe, how close liquidation is, or what funding will
cost. Do NOT use it for a lending position
(lending-health-checker), a spot trade plan
(trade-plan-auditor), or staking yield
(stake-yield-checker). This answers one question: how
much room does *this position* have, and what does
holding it cost?

## What this skill does NOT do

It never opens, closes, trims, or tops up anything.
Every state-changing action needs the user's explicit
instruction for that exact venue, symbol, size, and
time. It never fetches prices, funding, or margin
itself; the agent gathers facts from the venue page
and the checker only scores the snapshot. The
liquidation price it prints is an approximation —
venues differ on fees and tiered maintenance, so
confirm the venue's own figure. A verdict is not a
promise funding or price will hold.

## Requirements

Python 3, terminal, read/write access. No network, no
API key, nothing to install. `scripts/check.py` is
standard library only.

## Workflow

### 1. Gather the position snapshot
Build one JSON object per `reference/perp-rules.md`:
`venue`, `symbol`, `side` (`long`/`short`),
`entry_price`, `mark_price`, `position_notional_usd`,
`equity_usd`, `maintenance_margin_pct`,
`funding_rate_pct_per_8h` (signed: positive = longs
pay), `horizon_days`, `expected_price_change_pct`
(e.g. `-10` = price falls 10%), `venue_audited`, and
optionally `index_price`, `can_top_up`.

Missing optional facts score no deduction and are
listed under `unknown_facts`. Refuse non-JSON or
snapshots missing required fields. Never invent a
funding rate, maintenance tier, or mark price — read
them from the venue, and ask the user for their
expected move or test scenarios (e.g. -10%, -30%)
labelled as such. Offer `examples/sample-hold.json`
as an invented test first when there is no real
snapshot.

### 2. Run the checker
```bash
python3 scripts/check.py --input snapshot.json --output report.json
```
It reads only the input file, makes no network calls.
On error, report it exactly; do not hand-write a report.

### 3. Present and get the go-ahead
Report verdict + score, every hard blocker, every flag
with deduction, green flags, unknown facts, and the
math: effective leverage, liquidation distance and
approx. liquidation price, projected equity, funding
signed USD over the horizon and as % of equity,
mark/index deviation. CLOSE NOW means trim or close
before anything else — do not wait for funding to
flip. Re-check live mark/funding right before acting.
Get explicit go-ahead first.

### 4. Execute and verify
Only after explicit instruction, act only on the named
venue/symbol/size, then read the position back and
confirm the new equity/leverage. On revert or partial
fill, stop and report; do not retry by changing inputs.

## Files
- `SKILL.md` — this workflow.
- `scripts/check.py` — checker, `--input` / `--output`.
- `reference/perp-rules.md` — schema, formulas,
  weights, hard blockers, verdict bands.
- `examples/sample-hold.json` — invented BTC long 2x,
  receiving funding → **100/100 HOLD**.
- `examples/sample-trim.json` — invented ETH long 6.7x,
  paying funding → **65/100 TRIM**.
- `examples/sample-close-now.json` — invented MOON long
  25x, extreme funding → **0/100 CLOSE NOW**.
Each has its verified `sample-report-*.json`.

## Provenance
From real perp practice: the leverage on the button is
not the leverage in the account once PnL moves equity;
funding at 0.12%/8h is ~131% APR quietly draining
margin; liquidation uses mark price, so a mark/index
gap liquidates positions the index says are fine.
Trimming early is cheap, liquidation is not.
