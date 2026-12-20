# Phases and acceptance

## Phase 1 — foundations (local)
- Confirm brief, provider feasibility, source vs provisional rules, package layout.
- Git repository local init and meaningful commits; public repository cashcow118/20261219, license pending.
- Data contract and source review; no claim to access historical NXT snapshots.

## Phase 2 — offline engine
- CSV schema, as-of filtering, indicators, alternatives A/B, score bounds and common risk filters.
- Output one or zero research candidates with reasons and JSON report.
- CLI demo reproduces qualifying, excluded and incomplete synthetic candidates without external API.

## Phase 3 — validation
- Run local tests, including incomplete LS ELECTRIC observation, future data, ties, missing, holiday flag, chase and liquidity.
- Add broader tests (actual calendar/trading halts/adjustments), real authorized data and independent source verification.

## Phase 4 — real data and UI
- Add permitted adapters, immutable timestamp snapshots, KOSPI100 point-in-time membership, venue sessions/calendar, SQLite, Streamlit.
- Run 19:00 and 19:40 KST only on confirmed trading days.

## Phase 5 — backtesting and release
- Replay entry and next-trading-session exits with actual fill availability, fees/tax/slippage; compare 08:00/08:05 NXT and 09:00/09:05 KRX only when applicable.
- Separate chronological train/validation/final holdout, walk-forward, costs, benchmarks, drawdowns and uncertainty.
- Publish v0.1.0 after verified tests and owner authorization. No return or eligibility guarantee.

## Phase 6 — open-source maintenance
- Track substantive issues/PRs and approved upstream contributions; comply with maintainers' AI policies.
- Do not manufacture activity, claim merges not obtained, or submit code without permission.

## Completion status
Initial dev build only. No historical or live-market financial performance has been validated. Experimental local dashboard and Windows scheduler added. Live API validation pending. No automatic orders. No external PR submitted. Public license pending.
