# Evaluation rules — 1.0-provisional

## Recovered vs proposed
The project brief fixes the eight total weights, alternative first-pullback and 20-day breakout strategy families, breakout volume ratio >=1.5, and a zero-or-one candidate policy. All detailed scoring allocations, thresholds in configs/default.yaml, and algorithmic translations below are proposed research assumptions. Do not interpret the score as a probability.

| Category | Points | Provisional implementation |
|---|---:|---|
| Catalyst | 20 | 8 source-verified, 6 new, 6 relevant |
| Candle | 15 | 7 CLV threshold, 4 bullish, 4 upper-wick threshold |
| Trend | 15 | 8 strategy A or B, 4 SMA20>SMA60, 3 SMA20 rising |
| Flow | 15 | 5 foreign daily positive, 3 foreign 3-day positive, 3 institution daily positive, 2 institution 3-day positive, 2 combined daily flow / turnover threshold |
| Sector | 10 | 5 sector return > market, 5 stock return > sector |
| Volume | 10 | 5 RVOL20 threshold, 5 turnover ratio threshold |
| NXT | 10 | 4 positive premium, 3 rising premium, 3 minimum cumulative turnover |
| Oscillator | 5 | 3 RSI band, 2 MACD line >= signal |

A false criterion earns zero; unknown earns a 0-to-weight interval and blocks eligibility. A source label does not prove provenance. Catalyst verification flags are human-supplied and may not be inferred from an unverified headline. Investor and program flows are not added together; program flow is deferred. Foreign/institution 5-day totals are required context but not extra score.

A: SMA5>10>20>60, SMA20 and SMA60 increase over five sessions, previous 2–4 sessions declining close and reduced mean volume vs preceding five sessions, low within tolerance of prior 10/20-day support, bullish current candle and 5-day MA recovery. B: close exceeds high of prior 20 sessions, RVOL20 >=1.5, CLV>=0.65, bounded upper wick, positive sector return exceeding market, verified new relevant catalyst. These translation details are provisional, not a verbatim reconstruction.

SMA uses close. RVOL20 and turnover ratio use preceding 20 sessions excluding current. CLV=(close-low)/(high-low); flat bar undefined. Upper wick=(high-max(open,close))/(high-low). RSI14 uses Wilder smoothing with initial simple mean; EMA uses SMA seed; MACD=EMA12-EMA26 with EMA9 signal. At least 65 sessions required. NXT premium=(last NXT price/KRX close−1)*100; change compares first and last same-day snapshots, not unobserved intraday prices. Spread=(ask-bid)/midpoint*100. NXT turnover must be cumulative and nondecreasing. This MVP does not claim to detect true tick-level lows.

Eligibility includes session/tradability/risk flags, complete timestamped inputs, confirmed daily history, strategy A or B, normal after-market 15:40–20:00 window, turnover, spread, gap, chase and flow filters, and >=80 points. All quantitative thresholds are configurable experimental assumptions. Large joint selling uses separate foreign and institution sell/turnover tests; it does not imply future performance. Ties use lower spread then higher cumulative turnover; identical top metrics yield zero candidates. Selected candidate is still research only; cost-adjusted trade/exit feasibility is not implemented.

## Known calendar limitation
The MVP has a normal-session time-window safeguard, does not automatically fetch holidays/special sessions and requires verified session and history flags, including actual point-in-time index membership. Special trading sessions need an authoritative calendar adapter before live use.
