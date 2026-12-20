# Data contract / source evaluation

UTF-8 CSV inputs named daily.csv, context.csv, nxt.csv. Use six-digit stock code as a string for real inputs; do not strip leading zeros. ISO date, ISO timestamps with explicit UTC offset, KRW amounts, returns in percent (1 means 1%). True/false flags; blank = unknown. Demo codes use DEMO prefixes and synthetic labels.

## daily.csv

symbol,session,available_at,source,open,high,low,close,volume,turnover

Provide completed daily bars, at least 65 actual trading sessions including scan date, consistent adjustment convention and no gaps (externally verified). Same-symbol/session corrections must have actual availability timestamps; the latest available by the scan cutoff is chosen. This is NOT the time a current historical API was downloaded retroactively. Invalid OHLC and nonfinite values fail closed.

## context.csv

symbol,name,session,observed_at,source,session_open,universe_member,nxt_eligible,risk_blocked,history_verified,catalyst_verified,catalyst_new,catalyst_relevant,catalyst_at,catalyst_source,foreign_net,institution_net,foreign_3d,institution_3d,foreign_5d,institution_5d,sector_return_pct,market_return_pct

The single latest point-in-time record must be complete; stale/missing fields block. All risk flags, membership, calendar and history continuity must be verified against permitted sources. Risk blocked covers trading suspension, listing risk, material adverse events and other user-specified risks. Include publication timestamp and source for catalyst if verified true; if no eligible catalyst after verified search, all three catalyst flags false. Otherwise leave unknown. Source should identify provider and collection record. Do not use late revisions in historical scans.

## nxt.csv

symbol,observed_at,source,price,turnover,bid,ask

Actual timestamped trade price and observed best quotes; turnover is cumulative after-market KRW, not KRX value. At least two real observations spanning 20+ minutes and latest not older than 10 min by default. No interpolated/synthetic observations in research mode. No out-of-session or future observations used. Exact duplicate rows are allowed; conflicting same-time rows abort.

## Provider review (2026-12-19)
- NXT official trading-system documentation: https://www.nextrade.co.kr/menu/transactionSys.do — ordinary pre-market 08:00–08:50, after-market execution 15:40–20:00. Official notices may change timing (e.g., special days); official tradability and holidays must be checked separately.
- FinanceDataReader repository: https://github.com/FinanceData/FinanceDataReader — MIT code library for financial prices, indices, listings. MIT code license is not a market-data redistribution grant.
- PyKrx README: https://github.com/sharebook-kr/pykrx/blob/master/README.md — KRX/Naver scraping library. Its README distinguishes data ownership, limits excessive calls and warns about source terms. No production adapter activated pending permission review.
- Official KRX information portal: https://data.krx.co.kr/ — prospective source for calendar/membership/records; access, redistribution and API conditions must be confirmed before integration.
- Verified historical NXT order-book and timestamp-series access has not been secured. No provider entitlement/API credentials held. Use lawful user exports or licensed API, not invented records.

No dependency on PyKrx or FinanceDataReader in this MVP. Do not redistribute any proprietary market records in the repository. Check actual provider terms and rate limits before integrating.
