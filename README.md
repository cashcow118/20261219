# KStock-Lab

A transparent, rule-based Korean equity overnight **research** screener. The offline MVP evaluates eight categories (100 total points) and returns zero or one qualified research candidate. It does not place orders, predict guaranteed gains, or provide live data.

[한국어 안내](README.ko.md) · [Methodology](docs/methodology.md) · [Data contract](docs/data-contract.md) · [Roadmap](docs/roadmap.md)

## Quick start

Python 3.11+ is required. Create a virtual environment and install:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
python examples/make_demo.py data/demo
kstock-lab --data data/demo --as-of 2026-12-18T19:00:00+09:00 --mode demo --output output/demo.json
python -m unittest discover -s tests -v
```

The demo data are **invented**, not historical quotes. They deliberately include a qualifying, risk-blocked, and incomplete candidate. The JSON report contains score bounds, reasons, observation timestamps, source labels and the selected symbol (or null).

To research actual candidates, provide appropriately licensed, time-stamped inputs using the data contract and use `--mode research`. An operator must independently verify provenance and market session eligibility; the MVP does not verify provider licenses, purchase market data, or retrieve news automatically.

## Scope and safety
- Score weights recovered from the project brief; sub-criteria and thresholds are provisional.
- Optional read-only [Kiwoom integration](docs/kiwoom.ko.md), KIS integration and local dashboard are experimental. See [Windows setup](docs/live.ko.md). No historical NXT backtest yet.
- Scoring is **not calibrated probability**, and selection is not an order recommendation.
- Missing evidence produces score bounds and blocks selection; exact top ties yield no selection.
- No proprietary market data, secrets, or personal portfolios should be committed.
- The source is public. License selection is pending.

## Tests

The standard-library test suite is also pytest-discoverable. CI runs on Python 3.11 and 3.12.
