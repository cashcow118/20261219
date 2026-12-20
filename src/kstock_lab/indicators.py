"""Pure indicator calculations; all rolling baselines exclude current day where specified."""
from dataclasses import dataclass
from statistics import mean
from typing import Sequence


@dataclass(frozen=True)
class Bar:
    close: float
    open: float
    high: float
    low: float
    volume: float
    turnover: float


def sma(values: Sequence[float], n: int) -> float | None:
    return mean(values[-n:]) if len(values) >= n else None


def ema_series(values: Sequence[float], n: int) -> list[float]:
    if len(values) < n:
        return []
    result = [mean(values[:n])]
    alpha = 2 / (n + 1)
    for value in values[n:]:
        result.append(alpha * value + (1 - alpha) * result[-1])
    return result


def rsi(values: Sequence[float], n: int = 14) -> float | None:
    if len(values) < n + 1:
        return None
    delta = [b - a for a, b in zip(values, values[1:])]
    gains, losses = [max(x, 0) for x in delta], [max(-x, 0) for x in delta]
    gain, loss = mean(gains[:n]), mean(losses[:n])
    for g, l in zip(gains[n:], losses[n:]):
        gain, loss = (gain * (n - 1) + g) / n, (loss * (n - 1) + l) / n
    if loss == 0:
        return 50.0 if gain == 0 else 100.0
    return 100.0 - 100.0 / (1 + gain / loss)


def macd(values: Sequence[float]) -> tuple[float, float] | None:
    fast, slow = ema_series(values, 12), ema_series(values, 26)
    if not slow:
        return None
    line = [a - b for a, b in zip(fast[-len(slow):], slow)]
    signal = ema_series(line, 9)
    return (line[-1], signal[-1]) if signal else None


def features(bars: Sequence[Bar]) -> dict:
    if len(bars) < 65:
        return {}
    c = [b.close for b in bars]
    b = bars[-1]
    span = b.high - b.low
    avg_volume = mean(x.volume for x in bars[-21:-1])
    avg_value = mean(x.turnover for x in bars[-21:-1])
    m = {n: sma(c, n) for n in (5, 10, 20, 60)}
    prior = {n: sma(c[:-1], n) for n in (5, 10, 20, 60)}
    old = {n: sma(c[:-5], n) for n in (20, 60)}
    return {
        "sma": m, "prior_sma": prior, "old_sma": old,
        "clv": (b.close-b.low)/span if span > 0 else None,
        "upper_wick": (b.high-max(b.open,b.close))/span if span > 0 else None,
        "bullish": b.close > b.open,
        "daily_return_pct": 100*(b.close/c[-2]-1),
        "three_day_return_pct": 100*(b.close/c[-4]-1),
        "disparity20": 100*b.close/m[20],
        "rvol20": b.volume/avg_volume if avg_volume > 0 else None,
        "turnover_ratio": b.turnover/avg_value if avg_value > 0 else None,
        "prior_high20": max(x.high for x in bars[-21:-1]),
        "rsi": rsi(c), "macd": macd(c),
    }
