#!/usr/bin/env python3
"""Check a perpetual futures position's liquidation and funding risk.

Reads one JSON snapshot, scores it 0-100, writes a JSON report.
Standard library only. No network, no API key.
"""
import argparse
import json
import sys

REQUIRED = [
    "venue", "symbol", "side", "entry_price", "mark_price",
    "position_notional_usd", "equity_usd", "maintenance_margin_pct",
    "funding_rate_pct_per_8h", "horizon_days",
    "expected_price_change_pct", "venue_audited",
]
OPTIONAL = ["index_price", "can_top_up"]


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    try:
        with open(args.input, encoding="utf-8") as fh:
            snap = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read input JSON: {exc}")
    if not isinstance(snap, dict):
        fail("input must be a JSON object")
    missing = [k for k in REQUIRED if k not in snap]
    if missing:
        fail(f"missing required fields: {', '.join(missing)}")
    if snap["side"] not in ("long", "short"):
        fail("side must be 'long' or 'short'")
    for key in ("entry_price", "mark_price", "position_notional_usd",
                "equity_usd", "maintenance_margin_pct", "horizon_days"):
        if not isinstance(snap[key], (int, float)) or snap[key] <= 0:
            fail(f"{key} must be a positive number")

    direction = 1 if snap["side"] == "long" else -1
    notional = float(snap["position_notional_usd"])
    equity = float(snap["equity_usd"])
    maint_usd = notional * float(snap["maintenance_margin_pct"]) / 100.0
    leverage = notional / equity
    # Adverse price move (%) that takes equity down to maintenance margin.
    liq_distance_pct = (equity - maint_usd) / notional * 100.0
    approx_liq_price = float(snap["mark_price"]) * (
        1 - direction * liq_distance_pct / 100.0)
    unrealized_pct = direction * (
        float(snap["mark_price"]) / float(snap["entry_price"]) - 1) * 100.0

    expected = float(snap["expected_price_change_pct"])
    projected_equity = equity + direction * notional * expected / 100.0
    projected_liq_distance_pct = (
        (projected_equity - maint_usd) / notional * 100.0)

    # Positive funding: longs pay shorts. Negative: shorts pay longs.
    rate = float(snap["funding_rate_pct_per_8h"])
    paying = (snap["side"] == "long" and rate > 0) or (
        snap["side"] == "short" and rate < 0)
    payments = 3 * float(snap["horizon_days"])  # every 8 hours
    funding_usd = notional * abs(rate) / 100.0 * payments
    funding_signed_usd = -funding_usd if paying else funding_usd
    funding_pct_of_equity = funding_usd / equity * 100.0
    funding_apr_pct = abs(rate) * 3 * 365

    unknown = [k for k in OPTIONAL if k not in snap]
    deviation_pct = None
    if "index_price" in snap:
        if not isinstance(snap["index_price"], (int, float)) or snap["index_price"] <= 0:
            fail("index_price must be a positive number")
        deviation_pct = abs(float(snap["mark_price"]) / float(snap["index_price"]) - 1) * 100.0

    score = 100
    flags = []
    green = []
    blockers = []

    def deduct(points, code, message):
        nonlocal score
        score -= points
        flags.append({"code": code, "deduction": points, "message": message})

    if equity <= maint_usd:
        blockers.append(
            f"Equity ${equity:,.2f} is at or below maintenance margin "
            f"${maint_usd:,.2f} — the position is already liquidatable.")
    if projected_equity <= maint_usd:
        blockers.append(
            f"At the expected {expected:+.1f}% move, projected equity "
            f"${projected_equity:,.2f} hits maintenance margin "
            f"${maint_usd:,.2f} — that move liquidates the position.")
    if paying and funding_usd >= equity:
        blockers.append(
            f"Funding over {snap['horizon_days']}d (${funding_usd:,.2f}) "
            f"alone consumes all equity (${equity:,.2f}).")

    if liq_distance_pct < 5:
        deduct(35, "liq_distance_critical",
               f"Liquidation is only {liq_distance_pct:.1f}% away — one wick ends it.")
    elif liq_distance_pct < 10:
        deduct(25, "liq_distance_thin",
               f"Liquidation is {liq_distance_pct:.1f}% away — a normal volatile day reaches it.")
    elif liq_distance_pct < 20:
        deduct(15, "liq_distance_moderate",
               f"Liquidation is {liq_distance_pct:.1f}% away.")
    elif liq_distance_pct < 35:
        deduct(5, "liq_distance_ok",
               f"Liquidation is {liq_distance_pct:.1f}% away.")
    else:
        green.append(f"Liquidation is {liq_distance_pct:.1f}% away.")

    if leverage > 20:
        deduct(20, "leverage_extreme", f"Effective leverage {leverage:.1f}x.")
    elif leverage > 10:
        deduct(15, "leverage_high", f"Effective leverage {leverage:.1f}x.")
    elif leverage > 5:
        deduct(10, "leverage_elevated", f"Effective leverage {leverage:.1f}x.")
    elif leverage > 3:
        deduct(5, "leverage_moderate", f"Effective leverage {leverage:.1f}x.")
    else:
        green.append(f"Effective leverage {leverage:.1f}x.")

    if paying:
        if funding_pct_of_equity > 10:
            deduct(20, "funding_bleed_heavy",
                   f"Funding bleeds ${funding_usd:,.2f} over {snap['horizon_days']}d "
                   f"({funding_pct_of_equity:.1f}% of equity, ~{funding_apr_pct:.1f}% APR).")
        elif funding_pct_of_equity > 5:
            deduct(10, "funding_bleed",
                   f"Funding costs ${funding_usd:,.2f} over {snap['horizon_days']}d "
                   f"({funding_pct_of_equity:.1f}% of equity).")
        elif funding_pct_of_equity > 2:
            deduct(5, "funding_cost",
                   f"Funding costs ${funding_usd:,.2f} over {snap['horizon_days']}d "
                   f"({funding_pct_of_equity:.1f}% of equity).")
        if abs(rate) > 0.1:
            deduct(10, "funding_rate_extreme",
                   f"Funding rate {rate:+.4f}%/8h is extreme and you are paying it.")
        elif abs(rate) > 0.05:
            deduct(5, "funding_rate_high",
                   f"Funding rate {rate:+.4f}%/8h is high and you are paying it.")
    elif rate != 0:
        green.append(
            f"You receive funding: +${funding_usd:,.2f} over {snap['horizon_days']}d "
            f"at the current rate.")

    if projected_liq_distance_pct < 5 and projected_equity > maint_usd:
        deduct(15, "projected_thin",
               f"After the expected {expected:+.1f}% move, liquidation would be "
               f"only {projected_liq_distance_pct:.1f}% away.")
    elif projected_liq_distance_pct < 10 and projected_equity > maint_usd:
        deduct(5, "projected_moderate",
               f"After the expected {expected:+.1f}% move, liquidation would be "
               f"{projected_liq_distance_pct:.1f}% away.")

    if deviation_pct is not None:
        if deviation_pct > 1:
            deduct(15, "mark_deviation_high",
                   f"Mark price deviates {deviation_pct:.2f}% from index — "
                   "liquidation uses mark, not index.")
        elif deviation_pct > 0.5:
            deduct(10, "mark_deviation",
                   f"Mark price deviates {deviation_pct:.2f}% from index.")
        elif deviation_pct > 0.2:
            deduct(5, "mark_deviation_small",
                   f"Mark price deviates {deviation_pct:.2f}% from index.")
        else:
            green.append(f"Mark/index deviation only {deviation_pct:.2f}%.")

    if not snap["venue_audited"]:
        deduct(15, "venue_unaudited", "Venue/contracts are not audited.")
    if snap.get("can_top_up") is False:
        deduct(10, "no_top_up", "No spare funds to top up margin.")
    if unrealized_pct < -20:
        deduct(5, "deep_underwater",
               f"Position is {unrealized_pct:.1f}% underwater vs entry.")

    score = max(0, min(100, score))
    if blockers or score < 60:
        verdict = "CLOSE NOW"
    elif score < 90:
        verdict = "TRIM"
    else:
        verdict = "HOLD"

    report = {
        "venue": snap["venue"],
        "symbol": snap["symbol"],
        "side": snap["side"],
        "score": score,
        "verdict": verdict,
        "hard_blockers": blockers,
        "flags": flags,
        "green_flags": green,
        "unknown_facts": unknown,
        "math": {
            "effective_leverage": round(leverage, 2),
            "maintenance_margin_usd": round(maint_usd, 2),
            "liquidation_distance_pct": round(liq_distance_pct, 2),
            "approx_liquidation_price": round(approx_liq_price, 6),
            "unrealized_pnl_pct_vs_entry": round(unrealized_pct, 2),
            "projected_equity_usd": round(projected_equity, 2),
            "projected_liquidation_distance_pct": round(projected_liq_distance_pct, 2),
            "funding_paying": paying,
            "funding_signed_usd_over_horizon": round(funding_signed_usd, 2),
            "funding_pct_of_equity_over_horizon": round(funding_pct_of_equity, 2),
            "funding_apr_pct": round(funding_apr_pct, 2),
            "mark_index_deviation_pct": (
                round(deviation_pct, 4) if deviation_pct is not None else None),
        },
    }
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
        fh.write("\n")

    print(f"{snap['symbol']} {snap['side']} on {snap['venue']}: {score}/100 — {verdict}")
    print(f"Leverage {leverage:.1f}x, liquidation {liq_distance_pct:.1f}% away "
          f"(~{approx_liq_price:,.4f}), funding {funding_signed_usd:+,.2f} USD "
          f"over {snap['horizon_days']}d")
    for blocker in blockers:
        print(f"HARD BLOCKER: {blocker}")
    for flag in flags:
        print(f"-{flag['deduction']} [{flag['code']}] {flag['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
