"""Daily KST collector. Private raw snapshots stay in local SQLite."""
from collections import Counter, defaultdict
from datetime import datetime
import argparse
import json
from pathlib import Path
import sqlite3
import time
from statistics import mean
import yaml
from . import kis
from .data import Context, KST, timestamp
from .engine import screen
from .dashboard import publish

SLOTS = {"1601":"base","1825":"quote","1847":"facts","1856":"quote","1900":"report",
         "1927":"facts","1936":"quote","1940":"report"}
OUT = Path("output")
ERRORS = (KeyError,ValueError,TypeError,IndexError,OSError,OverflowError)

def record(db, day, slot, code, value):
    with db:
        db.execute("INSERT INTO samples VALUES (?,?,?,?)",
                   (day,slot,code,json.dumps(value,ensure_ascii=False,allow_nan=False)))

def read(db, day, slot):
    return {k:json.loads(v) for k,v in db.execute(
        "SELECT code,body FROM samples WHERE day=? AND slot=?",(day,slot))}

def connect(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS samples(day TEXT,slot TEXT,code TEXT,body TEXT,PRIMARY KEY(day,slot,code))")
    return db

def analyze(names, facts, ticks, cutoff, cfg):
    histories, returns, sectors = {}, {}, defaultdict(list)
    day = cutoff.strftime("%Y%m%d")
    calendars = Counter()
    for code,v in facts.items():
        if code not in names or timestamp(v["at"])>cutoff or timestamp(v["at"]).date()!=cutoff.date():
            continue
        dates = sorted({r["stck_bsop_date"] for r in v["chart"] if r.get("stck_bsop_date")})[-65:]
        if len(dates)==65 and dates[-1]==day:
            calendars[tuple(dates)] += 1
    if not calendars or calendars.most_common(1)[0][1]<=len(names)/2:
        raise ValueError("no consensus on sessions")
    sessions = calendars.most_common(1)[0][0]
    for code,v in facts.items():
        try:
            p = v["p"]
            if code not in names or p["stck_shrn_iscd"]!=code or not p["bstp_kor_isnm"].strip():
                continue
            if timestamp(v["at"])>cutoff or timestamp(v["at"]).date()!=cutoff.date():
                continue
            h = kis.daily(code,v,sessions)
            histories[code] = h
            returns[code] = 100*(h[-1].bar.close/h[-2].bar.close-1)
            sectors[p["bstp_kor_isnm"]].append(returns[code])
        except ERRORS:
            continue
    if len(returns)<.9*len(names):
        raise ValueError("insufficient market coverage")
    market = mean(returns.values())
    contexts, extra, all_ticks, bars = [], {}, [], []
    for code,name in names.items():
        v = facts.get(code)
        stamp = timestamp(v["at"]) if v else cutoff
        fields = dict(name=name,session_open=True,universe_member=True,history_verified=code in histories)
        seq = [t for t in ticks.get(code,[]) if t.observed_at<=cutoff]
        all_ticks.extend(seq)
        bars.extend(histories.get(code,[]))
        info = extra[code] = {"quote_at": "NXT "+seq[-1].observed_at.isoformat() if seq else ""}
        if code in histories:
            p = v["p"]
            try:
                flow = kis.flows(v,sessions)
                if any(abs(flow[k])>histories[code][-1].bar.turnover for k in ("foreign_net","institution_net")):
                    raise ValueError("flow units")
                fields.update(flow)
                info.update(flow)
                sector = sectors[p["bstp_kor_isnm"]]
                fields.update(market_return_pct=market,sector_return_pct=mean(sector) if len(sector)>1 else None,
                              nxt_eligible=True if seq else None)
                if not isinstance(v["news"],list) or not v["news"]:
                    raise ValueError("invalid news")
                event,risk,title = kis.news_signal(code,v)
                info["headline"] = title
                fields.update(event)
                flags = [p[k] for k in ("temp_stop_yn","invt_caful_yn","sltr_yn","mang_issu_cls_code")]
                if any(x not in ("Y","N") for x in flags) or not p["mrkt_warn_cls_code"]:
                    raise ValueError("unknown risk")
                fields["risk_blocked"] = risk or "Y" in flags or p["mrkt_warn_cls_code"]!="00"
            except ERRORS:
                fields["risk_blocked"] = None
        contexts.append(Context(code,cutoff.date(),min(stamp,cutoff),"KIS REST",fields))
    report = screen(bars,contexts,all_ticks,cutoff,cfg,"research")
    for r in report["results"]:
        r["live"] = extra[r["symbol"]]
    report["coverage"] = dict(history=len(histories),quotes=sum(bool(ticks.get(c)) for c in names))
    return report

def build(db, names, cutoff):
    day, slot = cutoff.strftime("%Y%m%d"),cutoff.strftime("%H%M")
    bases = read(db,day,"1601")
    ticks = defaultdict(list)
    for s,action in SLOTS.items():
        if action!="quote" or s>slot:
            continue
        for code,q in read(db,day,s).items():
            try:
                ticks[code].append(kis.tick(code,bases[code]["value"],q))
            except ERRORS:
                continue
    facts = read(db,day,"1847" if slot=="1900" else "1927")
    return analyze(names,facts,ticks,cutoff,yaml.safe_load(Path("configs/default.yaml").read_text()))

def run_slot(db, api, names, cutoff):
    day,slot = cutoff.strftime("%Y%m%d"),cutoff.strftime("%H%M")
    action = SLOTS[slot]
    if action=="report":
        report = build(db,names,cutoff)
        record(db,day,slot,"report",report)
        return
    cached = read(db,day,slot)
    for code in names:
        if code in cached:
            continue
        if (kis.now()-cutoff).total_seconds()>= (420 if action=="facts" else 210):
            break
        try:
            if action=="base":
                p = api.nx(code)
                if p["stck_shrn_iscd"]!=code:
                    continue
                data = dict(value=kis.num(p,"acml_tr_pbmn"),at=kis.now().isoformat())
            elif action=="quote":
                data = api.quote(code)
            else:
                data = api.facts(code,cutoff.date())
            record(db,day,slot,code,data)
        except ERRORS as exc:
            print(slot,code,type(exc).__name__,flush=True)

def display(db,day,status):
    reports = [r for slot in ("1940","1900") for r in read(db,day,slot).values()]
    publish(OUT/"dashboard.html",reports,day+" · "+status)

def run():
    OUT.mkdir(exist_ok=True)
    db = connect(OUT/"market.sqlite")
    today = kis.now()
    day = today.strftime("%Y%m%d")
    display(db,day,"연결 확인 중")
    if today.weekday()>=5:
        display(db,day,"주말 · 분석 없음")
        db.close()
        return
    try:
        api = kis.Client()
        calendar = api.calendar(day)
        if calendar[day] == "N":
            display(db,day,"휴장일 · 분석 없음")
            return
        if calendar[day]!="Y":
            raise ValueError("unconfirmed session")
        names = read(db,day,"members").get("all")
        if names is None:
            names = kis.members()
            record(db,day,"members","all",names)
        for slot,action in SLOTS.items():
            target = datetime.strptime(day+slot,"%Y%m%d%H%M").replace(tzinfo=KST)
            if (kis.now()-target).total_seconds()>=60:
                continue
            display(db,day,"다음 작업 "+slot[:2]+":"+slot[2:]+" 대기")
            while (delay:=(target-kis.now()).total_seconds())>0:
                time.sleep(min(delay,15))
            if (kis.now()-target).total_seconds()>=60:
                continue
            if action=="report" and read(db,day,slot):
                continue
            try:
                run_slot(db,api,names,target)
            except ERRORS as exc:
                print(slot,type(exc).__name__,flush=True)
                if action=="report":
                    record(db,day,slot,"report",dict(as_of=target.isoformat(),results=[],reason="data failure",selected=None))
            display(db,day,slot+" 처리 완료")
        display(db,day,"오늘 일정 종료 · 관측 누락 시 선정 보류")
    except Exception as exc:
        display(db,day,"수집 중단 · 인증, 네트워크 및 데이터 형식 확인 ("+type(exc).__name__+")")
        return 1
    finally:
        db.close()
    return 0

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if args.check:
        try:
            api = kis.Client()
            day = kis.now().strftime("%Y%m%d")
            if api.calendar(day)[day] not in ("Y","N"):
                raise ValueError("calendar")
            names = kis.members()
            code = sorted(names)[0]
            if api.get("inquire-price","FHKST01010100",code)["output"]["stck_shrn_iscd"]!=code:
                raise ValueError("quote")
            print("OK: authentication, calendar, KOSPI100 membership and KRX price. Evening data not tested.")
            return 0
        except Exception as exc:
            print("Check failed:",type(exc).__name__,"- verify KIS credentials, network and provider format.")
            return 1
    if args.demo:
        OUT.mkdir(exist_ok=True)
        report = json.loads((OUT/"demo.json").read_text(encoding="utf-8"))
        if report["mode"]!="demo":
            raise ValueError("expected demo")
        publish(OUT/"demo.html",[report],"가상 종목으로 만든 예시입니다.",True)
        return 0
    return run()

if __name__=="__main__":
    raise SystemExit(main())
