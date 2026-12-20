"""Generate invented, clearly labeled demo data. These are not historical prices."""
import csv
from datetime import date, timedelta
from pathlib import Path
import argparse

def write(path,rows,fields=None):
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def generate(folder: Path):
    folder.mkdir(parents=True,exist_ok=True)
    session=date(2026,12,18)
    dates=[]
    day=session
    while len(dates)<75:
        if day.weekday()<5: dates.append(day)
        day-=timedelta(days=1)
    dates.reverse()
    daily=[]
    for symbol in ["DEMO-A","DEMO-B"]:
        for i,d in enumerate(dates):
            close=10000+i*15
            if i==len(dates)-1: close=11175
            vol=200000 if i==len(dates)-1 else 100000
            daily.append({"symbol":symbol,"session":d.isoformat(),"available_at":d.isoformat()+"T15:31:00+09:00",
                          "source":"SYNTHETIC_DEMO","open":close-35,"high":close+7,"low":close-70,"close":close,
                          "volume":vol,"turnover":close*vol})
    context=[]
    for symbol in ["DEMO-A","DEMO-B","DEMO-MISSING"]:
        row={"symbol":symbol,"name":symbol+" synthetic","session":session.isoformat(),"observed_at":session.isoformat()+"T18:50:00+09:00",
            "source":"SYNTHETIC_DEMO","session_open":"true","universe_member":"true","nxt_eligible":"true",
            "risk_blocked":"false","history_verified":"true","catalyst_verified":"true","catalyst_new":"true",
            "catalyst_relevant":"true","catalyst_source":"SYNTHETIC_EVENT_NOT_A_NEWS_SOURCE",
            "catalyst_at":session.isoformat()+"T13:00:00+09:00","foreign_net":100000000,"institution_net":50000000,
            "foreign_3d":250000000,"institution_3d":100000000,"foreign_5d":350000000,"institution_5d":150000000,
            "sector_return_pct":0.3,"market_return_pct":0.1}
        if symbol=="DEMO-B": row["risk_blocked"]="true"
        if symbol=="DEMO-MISSING": row["institution_net"]=""
        context.append(row)
    nxt=[]
    for symbol in ["DEMO-A","DEMO-B"]:
        for t,p,v in [("16:30",11175,100000000),("18:55",11210,300000000)]:
            nxt.append({"symbol":symbol,"observed_at":session.isoformat()+f"T{t}:00+09:00","source":"SYNTHETIC_DEMO",
                        "price":p,"turnover":v,"bid":p-5,"ask":p+5})
    write(folder/"daily.csv",daily)
    write(folder/"context.csv",context)
    write(folder/"nxt.csv",nxt)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    generate(p.parse_args().folder)
