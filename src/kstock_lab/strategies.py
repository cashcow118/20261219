"""Alternative technical strategy paths from the recovered 2026-12-18 brief."""
from statistics import mean

def evaluate(bars, f, context, cfg):
    if not f:
        return {"pullback": None, "breakout": None}
    m, old, prior = f["sma"], f["old_sma"], f["prior_sma"]
    aligned = m[5] > m[10] > m[20] > m[60] and m[20] > old[20] and m[60] > old[60]
    b = bars[-1]
    pullback = False
    for n in (2,3,4):
        recent = bars[-n-1:-1]
        down = all(y.close < x.close for x,y in zip(bars[-n-2:-1], recent))
        lower_volume = mean(x.volume for x in recent) < mean(x.volume for x in bars[-n-6:-n-1])
        tolerance = cfg["support_tolerance_pct"]/100
        supported = any(
            min(x.low for x in recent) >= prior[k]*(1-tolerance)
            and min(x.low for x in recent) <= prior[k]*(1+tolerance)
            for k in (10,20)
        )
        pullback |= bool(aligned and down and lower_volume and supported
                         and f["bullish"] and bars[-2].close <= prior[5] and b.close > m[5])
    c = context or {}
    required = (f["rvol20"], f["clv"], f["upper_wick"], c.get("sector_return_pct"),
                c.get("market_return_pct"), c.get("catalyst_verified"),
                c.get("catalyst_new"), c.get("catalyst_relevant"))
    breakout = None if any(x is None for x in required) else (
        b.close > f["prior_high20"] and f["rvol20"] >= cfg["breakout_rvol_min"]
        and f["clv"] >= cfg["clv_min"] and f["upper_wick"] <= cfg["max_upper_wick"]
        and c["sector_return_pct"] > 0 and c["sector_return_pct"] > c["market_return_pct"]
        and c["catalyst_verified"] and c["catalyst_new"] and c["catalyst_relevant"]
    )
    return {"pullback": pullback, "breakout": breakout}
