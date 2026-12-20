"""Eight-category score bounds, with unknown evidence distinct from zero."""
from dataclasses import dataclass

WEIGHTS = {
    "catalyst":20, "candle":15, "trend":15, "flow":15,
    "sector":10, "volume":10, "nxt":10, "oscillator":5,
}

@dataclass(frozen=True)
class Category:
    lower: int
    upper: int
    criteria: dict

def check(value, predicate):
    return None if value is None else bool(predicate(value))

def both(a,b,predicate):
    return None if a is None or b is None else bool(predicate(a,b))

def one_of(values):
    if any(x is True for x in values):
        return True
    return None if any(x is None for x in values) else False

def category(criteria, expected):
    assert sum(weight for weight, _ in criteria.values()) == expected
    return Category(
        sum(w for w, v in criteria.values() if v is True),
        sum(w for w, v in criteria.values() if v is not False),
        {k: {"points":w, "pass":v} for k,(w,v) in criteria.items()},
    )

def score(f, c, n, routes, turnover, cfg):
    g = lambda k: f.get(k)
    h = lambda k: c.get(k)
    x = lambda k: n.get(k)
    trend = f.get("sma", {})
    old = f.get("old_sma", {})
    macd = g("macd")
    spec = {
        "catalyst": {
            "verified": (8,h("catalyst_verified")),
            "new": (6,h("catalyst_new")),
            "relevant": (6,h("catalyst_relevant")),
        },
        "candle": {
            "clv": (7,check(g("clv"),lambda v:v>=cfg["clv_min"])),
            "bullish": (4,g("bullish")),
            "wick": (4,check(g("upper_wick"),lambda v:v<=cfg["max_upper_wick"])),
        },
        "trend": {
            "technical_route": (8,one_of(routes.values())),
            "ma20_above60": (4,both(trend.get(20),trend.get(60),lambda a,b:a>b)),
            "ma20_rising": (3,both(trend.get(20),old.get(20),lambda a,b:a>b)),
        },
        "flow": {
            "foreign_daily": (5,check(h("foreign_net"),lambda v:v>0)),
            "foreign_3d": (3,check(h("foreign_3d"),lambda v:v>0)),
            "institution_daily": (3,check(h("institution_net"),lambda v:v>0)),
            "institution_3d": (2,check(h("institution_3d"),lambda v:v>0)),
            "combined_turnover_ratio": (2,None if turnover is None or turnover<=0 else both(h("foreign_net"),h("institution_net"),lambda a,b:(a+b)/turnover>=cfg["flow_ratio_score"])),
        },
        "sector": {
            "sector_vs_market": (5,both(h("sector_return_pct"),h("market_return_pct"),lambda a,b:a>b)),
            "stock_vs_sector": (5,both(g("daily_return_pct"),h("sector_return_pct"),lambda a,b:a>b)),
        },
        "volume": {
            "rvol": (5,check(g("rvol20"),lambda v:v>=cfg["volume_score_rvol"])),
            "value_ratio": (5,check(g("turnover_ratio"),lambda v:v>=cfg["turnover_growth_score"])),
        },
        "nxt": {
            "positive_premium": (4,check(x("premium_pct"),lambda v:v>0)),
            "rising_premium": (3,check(x("premium_change_pct"),lambda v:v>0)),
            "turnover": (3,check(x("turnover"),lambda v:v>=cfg["min_nxt_turnover_krw"])),
        },
        "oscillator": {
            "rsi_band": (3,check(g("rsi"),lambda v:cfg["rsi_min"]<=v<=cfg["rsi_max"])),
            "macd_above_signal": (2,None if macd is None else macd[0]>=macd[1]),
        },
    }
    return {key:category(criteria,WEIGHTS[key]) for key,criteria in spec.items()}
