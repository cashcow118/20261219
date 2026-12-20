"""Point-in-time screening. Select zero or one research candidate, never send orders."""
from dataclasses import asdict
from datetime import time
from math import isfinite
from .indicators import features
from .scoring import score, one_of
from .strategies import evaluate
from .data import KST, NUMBERS, FLAGS

def validate_config(cfg):
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or not isfinite(v) or v<0
           for k,v in cfg.items() if k!="version"):
        raise ValueError("config thresholds must be nonnegative finite numbers")
    if not 0 <= cfg["minimum_score"] <= 100 or not 0 <= cfg["clv_min"] <= 1 or not 0 <= cfg["max_upper_wick"] <= 1:
        raise ValueError("invalid score or candle threshold")
    if not 0 <= cfg["rsi_min"] <= cfg["rsi_max"] <= 100:
        raise ValueError("invalid RSI interval")

def latest_versions(records, key, time_key):
    found = {}
    for record in records:
        k = key(record)
        if k not in found or time_key(record)>time_key(found[k]):
            found[k] = record
        elif time_key(record)==time_key(found[k]) and record!=found[k]:
            raise ValueError(f"conflicting same-time input: {k}")
    return found

def screen(daily, contexts, nxt, as_of, cfg, mode="demo"):
    validate_config(cfg)
    if as_of.tzinfo is None:
        raise ValueError("as_of must specify timezone")
    as_of = as_of.astimezone(KST)
    if mode not in ("demo","research"):
        raise ValueError("unsupported mode")
    if mode == "research":
        # Prevent known demo/fixture labels from silently becoming research results.
        for record in (*daily,*contexts,*nxt):
            if record.symbol.upper().startswith("DEMO-") or any(
                token in record.source.upper() for token in ("SYNTHETIC","UNVERIFIED","DEMO","FIXTURE")
            ):
                raise ValueError("demo/unverified fixture input is prohibited in research mode")
    if not time(15,40) <= as_of.time() < time(20,0):
        raise ValueError("ordinary NXT after-market research window 15:40–19:59 KST only")
    session = as_of.date()
    known = latest_versions((r for r in daily if r.available_at <= as_of and r.session<=session),
                            lambda r:(r.symbol,r.session), lambda r:r.available_at)
    con = latest_versions((r for r in contexts if r.observed_at<=as_of and r.session==session),
                          lambda r:r.symbol,lambda r:r.observed_at)
    ticks = latest_versions((r for r in nxt if r.observed_at<=as_of and r.observed_at.date()==session
                             and r.observed_at.time()>=time(15,40)),
                            lambda r:(r.symbol,r.observed_at),lambda r:r.observed_at)
    symbols = sorted({r.symbol for r in known.values()} | set(con) | {r.symbol for r in ticks.values()})
    results = []
    for symbol in symbols:
        missing, exclude, wait = [],[],[]
        hist = sorted((r for r in known.values() if r.symbol==symbol),key=lambda r:r.session)
        bar = hist[-1].bar if hist and hist[-1].session==session else None
        if bar is None or len(hist)<65 or any(not r.source.strip() for r in hist):
            missing.append("current_daily_or_65_session_history_with_provenance")
        if bar and any(r.available_at.time()<time(15,30) and r.available_at.date()==r.session for r in hist):
            missing.append("daily_close_not_final_at_ordinary_session_end")
            bar=None
        bars = [r.bar for r in hist] if bar else []
        f = features(bars)
        if not f or any(f.get(k) is None for k in ("clv","upper_wick","rvol20","turnover_ratio","rsi","macd")):
            missing.append("complete_technical_indicators")
        ctx = con.get(symbol)
        c = dict(ctx.fields) if ctx else {}
        if not ctx or not ctx.source.strip() or ctx.observed_at.date()!=session or (as_of-ctx.observed_at).total_seconds()/60>cfg["max_context_age_minutes"]:
            missing.append("fresh_context_source")
            c = {}
        for k in (*NUMBERS,*FLAGS):
            if c.get(k) is None:
                missing.append(k)
        if c.get("catalyst_verified") is True:
            t=c.get("catalyst_at")
            if t is None or t>as_of or t>ctx.observed_at or not c.get("catalyst_source"):
                missing.append("valid_catalyst_provenance")
                for k in ("catalyst_verified","catalyst_new","catalyst_relevant"):
                    c[k]=None
        elif c.get("catalyst_new") is True or c.get("catalyst_relevant") is True:
            missing.append("unverified_catalyst_flags")
            for k in ("catalyst_verified","catalyst_new","catalyst_relevant"):
                c[k]=None
        for k in ("session_open","universe_member","nxt_eligible"):
            if c.get(k) is False:
                exclude.append(k+"_false")
        if c.get("risk_blocked") is True:
            exclude.append("risk_blocked")
        if c.get("history_verified") is not True:
            missing.append("confirmed_session_history")
        seq=sorted((r for r in ticks.values() if r.symbol==symbol),key=lambda r:r.observed_at)
        n={}
        if len(seq)<2 or not all(r.source.strip() for r in seq):
            missing.append("two_or_more_nxt_observations_with_source")
        elif ((seq[-1].observed_at-seq[0].observed_at).total_seconds()/60 < cfg["min_nxt_observation_span_minutes"]
              or (as_of-seq[-1].observed_at).total_seconds()/60 > cfg["max_nxt_age_minutes"]):
            missing.append("nxt_temporal_coverage_or_freshness")
        elif any(b.turnover<a.turnover for a,b in zip(seq,seq[1:])):
            missing.append("nxt_turnover_not_monotonic")
        elif bar:
            last=seq[-1]
            n = {"last_price":last.price, "premium_pct":100*(last.price/bar.close-1),
                "premium_change_pct":100*(last.price-seq[0].price)/bar.close,
                "turnover":last.turnover, "turnover_change":last.turnover-seq[0].turnover,
                "spread_pct":100*(last.ask-last.bid)/((last.ask+last.bid)/2)}
            if n["spread_pct"]>cfg["max_spread_pct"]: wait.append("wide_spread")
            if n["premium_pct"]>cfg["max_nxt_premium_pct"]: wait.append("nxt_premium_chase")
            if n["premium_pct"]<0 and last.price<seq[-2].price: wait.append("nxt_below_krx_and_falling")
            if n["premium_change_pct"]>0 and n["turnover_change"]<=0: wait.append("price_rise_without_incremental_turnover")
            if n["turnover"]<cfg["min_nxt_turnover_krw"]: wait.append("low_nxt_turnover")
        if bar:
            if bar.turnover<cfg["min_daily_turnover_krw"]: wait.append("low_daily_turnover")
            fn, ins=c.get("foreign_net"),c.get("institution_net")
            if bar.turnover>0 and fn is not None and ins is not None and fn/bar.turnover <= -cfg["large_net_sell_ratio"] and ins/bar.turnover <= -cfg["large_net_sell_ratio"]:
                exclude.append("large_joint_net_selling")
        if f and (f["daily_return_pct"]>=cfg["max_daily_gain_pct"] or f["three_day_return_pct"]>=cfg["max_three_day_gain_pct"]):
            wait.append("price_chase")
        routes=evaluate(bars,f,c,cfg)
        strategy=one_of(routes.values())
        if strategy is not True:
            wait.append("technical_route_not_confirmed")
        ratings=score(f,c,n,routes,bar.turnover if bar else None,cfg)
        lo,hi=sum(x.lower for x in ratings.values()),sum(x.upper for x in ratings.values())
        if lo!=hi: missing.append("unscored_evidence")
        if lo<cfg["minimum_score"]: wait.append("below_provisional_score_threshold")
        state="excluded" if exclude else "insufficient_data" if missing else "watch" if wait else "research_eligible"
        results.append({"symbol":symbol,"name":c.get("name",""),"status":state,"score_lower":lo,"score_upper":hi,
                        "categories":{k:asdict(v) for k,v in ratings.items()},"strategies":routes,
                        "missing":sorted(set(missing)),"excluded_reasons":exclude,"watch_reasons":wait,
                        "features":f,"nxt":n,"krx_close":bar.close if bar else None,
                        "provenance":{"daily_sources":sorted({r.source for r in hist if r.source}),
                        "daily_available_at":hist[-1].available_at.isoformat() if hist else None,
                        "context_source":ctx.source if ctx else None,"context_observed_at":ctx.observed_at.isoformat() if ctx else None,
                        "catalyst_source":c.get("catalyst_source"),"nxt_observations":[{"time":r.observed_at.isoformat(),"source":r.source,"price":r.price,"turnover":r.turnover} for r in seq]}})
    eligible=sorted((r for r in results if r["status"]=="research_eligible"),
                    key=lambda r:(-r["score_lower"],r["nxt"]["spread_pct"],-r["nxt"]["turnover"],r["symbol"]))
    selected=None
    explanation="No fully qualified research candidate."
    if eligible:
        top=eligible[0]
        def key(r): return (r["score_lower"],r["nxt"]["spread_pct"],r["nxt"]["turnover"])
        if len(eligible)>1 and key(top)==key(eligible[1]):
            explanation="Unresolved top tie; no selection."
        else:
            selected=top["symbol"]
            explanation="Highest qualified score; spread then NXT turnover break ties."
    for r in results:
        r["selected"] = r["symbol"]==selected
    return {"mode":mode,"strategy_version":cfg["version"],"as_of":as_of.isoformat(),
            "selected":selected,"candidate_count":int(selected is not None),"reason":explanation,
            "disclaimer":"Research only; score is not probability. Input provenance is declared by the operator, not independently verified. No orders.",
            "results":sorted(results,key=lambda r:(-r["score_lower"],r["symbol"]))}
