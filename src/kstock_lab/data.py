"""Strict CSV reader and time-aware input schema. No network requests."""
from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import date, datetime
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo
from .indicators import Bar

KST = ZoneInfo("Asia/Seoul")

def timestamp(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("timestamp requires UTC offset")
    return result.astimezone(KST)

def number(value: str | None) -> float | None:
    if value in (None, ""):
        return None
    result = float(value)
    if not isfinite(result):
        raise ValueError("numeric values must be finite")
    return result

def boolean(value: str | None) -> bool | None:
    if value in (None, ""):
        return None
    if value.lower() not in ("true", "false", "1", "0"):
        raise ValueError("boolean must be true/false/1/0")
    return value.lower() in ("true", "1")

def required_number(row: dict, key: str) -> float:
    result = number(row.get(key))
    if result is None:
        raise ValueError(f"missing {key}")
    return result

def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"invalid CSV header: {path.name}")
        return list(reader)

@dataclass(frozen=True)
class Daily:
    symbol: str
    session: date
    available_at: datetime
    source: str
    bar: Bar

@dataclass(frozen=True)
class Nxt:
    symbol: str
    observed_at: datetime
    source: str
    price: float
    turnover: float
    bid: float
    ask: float

@dataclass(frozen=True)
class Context:
    symbol: str
    session: date
    observed_at: datetime
    source: str
    fields: dict

NUMBERS = ("foreign_net", "institution_net", "foreign_3d", "institution_3d",
           "foreign_5d", "institution_5d", "sector_return_pct", "market_return_pct")
FLAGS = ("session_open", "universe_member", "nxt_eligible", "risk_blocked",
         "history_verified", "catalyst_verified", "catalyst_new", "catalyst_relevant")

def read_daily(path: Path) -> list[Daily]:
    result = []
    for row in rows(path):
        values = {k: required_number(row, k) for k in ("open","high","low","close","volume","turnover")}
        b = Bar(**values)
        if min(b.open,b.high,b.low,b.close) <= 0 or b.volume < 0 or b.turnover < 0 or not b.low <= min(b.open,b.close) <= max(b.open,b.close) <= b.high:
            raise ValueError(f"invalid OHLCV: {row.get('symbol')} {row.get('session')}")
        session, available = date.fromisoformat(row["session"]), timestamp(row["available_at"])
        if available.date() < session:
            raise ValueError("daily data available before session")
        result.append(Daily(row["symbol"],session,available,row["source"],b))
    return result

def read_nxt(path: Path) -> list[Nxt]:
    result = []
    for row in rows(path):
        values = {k: required_number(row,k) for k in ("price","turnover","bid","ask")}
        if min(values["price"], values["bid"], values["ask"]) <= 0 or values["ask"] < values["bid"] or values["turnover"] < 0:
            raise ValueError("invalid NXT price, spread or turnover")
        result.append(Nxt(row["symbol"],timestamp(row["observed_at"]),row["source"],**values))
    return result

def read_context(path: Path) -> list[Context]:
    result = []
    for row in rows(path):
        fields = {k: number(row.get(k)) for k in NUMBERS}
        fields.update({k: boolean(row.get(k)) for k in FLAGS})
        fields["name"] = row.get("name","")
        fields["catalyst_source"] = row.get("catalyst_source","")
        fields["catalyst_at"] = timestamp(row["catalyst_at"]) if row.get("catalyst_at") else None
        session, observed = date.fromisoformat(row["session"]), timestamp(row["observed_at"])
        if observed.date() < session:
            raise ValueError("context available before session")
        result.append(Context(row["symbol"], session, observed, row["source"], fields))
    return result

def load_folder(path: Path) -> tuple[list[Daily],list[Context],list[Nxt]]:
    return read_daily(path/"daily.csv"), read_context(path/"context.csv"), read_nxt(path/"nxt.csv")
