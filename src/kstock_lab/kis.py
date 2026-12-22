"""Read-only KIS REST client and point-in-time input normalization."""
import io
import json
import os
import re
import time
import zipfile
from datetime import datetime, timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from .data import KST, Daily, Nxt, Bar, required_number

HOST = 'https://openapi.koreainvestment.com:9443'
MASTER = 'https://new.real.download.dws.co.kr/common/master/kospi_code.mst.zip'

def universe(lines):
    # KIS KOSPI master has 227 fixed suffix characters before the newline.
    result = {}
    for line in lines:
        tail = line[-227:]
        if tail[19:20] == 'Y':
            code = line[:9].strip()
            if not re.fullmatch('[0-9A-Z]{6}', code) or code in result:
                raise ValueError("invalid KOSPI100 code")
            result[code] = line[21:-227].strip()
    if len(result) != 100:
        raise ValueError("unexpected KOSPI100 layout or membership")
    return result

def members():
    with urlopen(MASTER, timeout=15) as response:
        with zipfile.ZipFile(io.BytesIO(response.read())) as z:
            return universe(z.read("kospi_code.mst").decode("cp949").splitlines())

def now():
    return datetime.now(KST)

class Client:
    def __init__(self):
        key, secret = os.environ["KIS_APP_KEY"], os.environ["KIS_APP_SECRET"]
        body = dict(grant_type="client_credentials",appkey=key,appsecret=secret)
        req = Request(HOST+"/oauth2/tokenP",json.dumps(body).encode(),{"Content-Type":"application/json"})
        with urlopen(req,timeout=10) as response:
            token = json.load(response)["access_token"]
        self.headers = dict(appkey=key,appsecret=secret,authorization="Bearer "+token,custtype="P")
        self.headers["Content-Type"] = "application/json; charset=utf-8"

    def get(self, route, tr, code=None, venue="J", **params):
        if code:
            params.update(FID_COND_MRKT_DIV_CODE=venue,FID_INPUT_ISCD=code)
        url = HOST+"/uapi/domestic-stock/v1/quotations/"+route+"?"+urlencode(params)
        time.sleep(.12)
        with urlopen(Request(url,headers=dict(self.headers,tr_id=tr)),timeout=5) as response:
            data = json.load(response)
        if data.get("rt_cd")!="0":
            raise ValueError(route+" failed")
        return data

    def calendar(self, day):
        rows = self.get("chk-holiday","CTCA0903R",BASS_DT=day,CTX_AREA_FK="",CTX_AREA_NK="")["output"]
        return {r["bass_dt"]:r["opnd_yn"] for r in rows}

    def nx(self, code):
        return self.get("inquire-price","FHKST01010100",code,"NX")["output"]

    def quote(self, code):
        p = self.nx(code)
        book = self.get("inquire-asking-price-exp-ccn","FHKST01010200",code,"NX")["output1"]
        return dict(p=p,book=book,at=now().isoformat())

    def facts(self, code, day):
        chart = self.get("inquire-daily-itemchartprice","FHKST03010100",code,
            FID_INPUT_DATE_1=(day-timedelta(days=170)).strftime("%Y%m%d"),
            FID_INPUT_DATE_2=day.strftime("%Y%m%d"),FID_PERIOD_DIV_CODE="D",FID_ORG_ADJ_PRC="0")
        flow = self.get("inquire-investor","FHKST01010900",code)["output"]
        p = self.get("inquire-price","FHKST01010100",code)["output"]
        news = self.get("news-title","FHKST01011800",FID_NEWS_OFER_ENTP_CODE="",
            FID_COND_MRKT_CLS_CODE="",FID_INPUT_ISCD=code,FID_TITL_CNTT="",
            FID_INPUT_DATE_1="",FID_INPUT_HOUR_1="",FID_RANK_SORT_CLS_CODE="",FID_INPUT_SRNO="")["output"]
        return dict(chart=chart["output2"],flow=flow,p=p,news=news,at=now().isoformat())

def num(row,key):
    return required_number(row,key)

def tick(code, base, quote):
    p, book = quote["p"],quote["book"]
    at = datetime.fromisoformat(quote["at"])
    received = datetime.strptime(book["aspr_acpt_hour"],"%H%M%S").time()
    stamp = datetime.combine(at.date(),received,KST)
    if not 0 <= (at-stamp).total_seconds() <= 120 or p["stck_shrn_iscd"]!=code:
        raise ValueError("stale or mismatched NXT book")
    if p.get("temp_stop_yn")!="N":
        raise ValueError("suspended or unknown NXT status")
    value = num(p,"acml_tr_pbmn")-base
    price,bid,ask = num(p,"stck_prpr"),num(book,"bidp1"),num(book,"askp1")
    if min(price,bid,ask,value)<=0 or ask<bid or base<0:
        raise ValueError("invalid NXT snapshot")
    source = "Kiwoom NX since 16:01" if quote.get("provider")=="kiwoom" else "KIS NX since 16:01"
    return Nxt(code,at,source,price,value,bid,ask)

def daily(code, facts, sessions):
    rows = {r["stck_bsop_date"]:r for r in facts["chart"] if r.get("stck_bsop_date")}
    if len(sessions)!=65:
        raise ValueError("incomplete benchmark history")
    history = []
    for day in sessions:
        r = rows[day]
        b = Bar(*(num(r,k) for k in ("stck_clpr","stck_oprc","stck_hgpr","stck_lwpr","acml_vol","acml_tr_pbmn")))
        if not 0<b.low<=min(b.open,b.close)<=max(b.open,b.close)<=b.high or min(b.turnover,b.volume)<=0:
            raise ValueError("bad daily bar")
        history.append(Daily(code,datetime.strptime(day,"%Y%m%d").date(),
                             datetime.fromisoformat(facts["at"]),
                             "Kiwoom KRX adjusted" if facts.get("provider")=="kiwoom" else "KIS J adjusted",b))
    if history[-1].bar.close!=num(facts["p"],"stck_prpr"):
        raise ValueError("close mismatch")
    return history

def flows(facts, sessions):
    rows = {r["stck_bsop_date"]:r for r in facts["flow"] if r.get("stck_bsop_date")}
    values = {}
    for name,key in (("foreign","frgn_ntby_tr_pbmn"),("institution","orgn_ntby_tr_pbmn")):
        amounts = [num(rows[d],key)*1_000_000 for d in sessions[-5:]]
        for n,suffix in [(1,"net"),(3,"3d"),(5,"5d")]:
            values[name+"_"+suffix] = sum(amounts[-n:])
    return values

def news_signal(code, facts):
    at = datetime.fromisoformat(facts["at"])
    events = []
    risk = False
    matched = False
    for row in facts["news"]:
        if code not in [row.get(f"iscd{i}") for i in range(1,6)]:
            continue
        matched = True
        when = datetime.strptime(row["data_dt"]+row["data_tm"],"%Y%m%d%H%M%S").replace(tzinfo=KST)
        if when.date()!=at.date() or when>at:
            continue
        title = row["hts_pbnt_titl_cntt"]
        compact = ''.join(title.split())
        if re.search("해지|취소|거래정지|횡령|배임|유상증자|불성실|상장폐지|감사의견|부도|정정|철회|계약종료",compact):
            risk = True
        elif re.search("단일판매.공급계약체결|자기주식취득결정|주식소각결정",compact):
            events.append((when,title))
    if not matched:
        raise ValueError("no symbol-specific news coverage")
    when,title = max(events,default=(None,""))
    return dict(catalyst_verified=bool(events),catalyst_new=bool(events),
                catalyst_relevant=bool(events),catalyst_at=when,
                catalyst_source="KIS news-title / "+title if title else ""),risk,title
