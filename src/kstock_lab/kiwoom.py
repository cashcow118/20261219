"""Read-only Kiwoom production REST adapter. No account or order endpoints."""
from collections import defaultdict
from datetime import datetime
import json
import os
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import kis
from .data import KST, required_number

ROUTES = {"ka10081":"chart", "ka10004":"mrkcond", "ka10059":"stkinfo", "ka10099":"stkinfo"}
HOST = "https://api.kiwoom.com"

def post(path, body, headers):
    request = Request(HOST+path,json.dumps(body).encode(),
                      {"Content-Type":"application/json;charset=UTF-8",**headers})
    with urlopen(request,timeout=5) as response:
        result = json.load(response)
        if str(result.get("return_code")) != "0":
            raise ValueError("Kiwoom rejected request")
        return result,response.headers

def disclosures(day):
    """Capture actual observation time, never infer an intraday filing time from date."""
    key = os.environ.get("DART_API_KEY")
    if not key:
        return None
    events = defaultdict(list)
    for page in range(1,101):
        params = dict(crtfc_key=key,bgn_de=day,end_de=day,corp_cls="Y",page_count=100,page_no=page)
        with urlopen("https://opendart.fss.or.kr/api/list.json?"+urlencode(params),timeout=8) as res:
            data = json.load(res)
        if data["status"]=="013" and page==1:
            return events
        if data["status"]!="000" or int(data["page_no"])!=page:
            raise ValueError("incomplete disclosure feed")
        seen = kis.now()
        for row in data["list"]:
            if row["rcept_dt"]!=day or seen.strftime("%Y%m%d")!=day:
                raise ValueError("disclosure session mismatch")
            code = row["stock_code"].strip()
            if code:
                events[code].append(dict(iscd1=code,data_dt=day,data_tm=seen.strftime("%H%M%S"),
                    hts_pbnt_titl_cntt=row["report_nm"],receipt=row["rcept_no"]))
        if page==int(data["total_page"]):
            return events
    raise ValueError("disclosure pagination overflow")

def signal(code,facts):
    if facts["news"] is None:
        raise ValueError("missing DART coverage")
    if not facts["news"]:
        return dict(catalyst_verified=False,catalyst_new=False,catalyst_relevant=False,
                    catalyst_at=None,catalyst_source=""),False,""
    event,risk,title = kis.news_signal(code,facts)
    if title:
        row = next(r for r in reversed(facts["news"]) if r["hts_pbnt_titl_cntt"]==title)
        if not re.fullmatch(r"\d{14}",row["receipt"]):
            raise ValueError("invalid DART receipt")
        event["catalyst_source"]="https://dart.fss.or.kr/dsaf001/main.do?rcpNo="+row["receipt"]
    return event,risk,title

def bar(row):
    names = {"stck_clpr":"cur_prc","stck_oprc":"open_pric","stck_hgpr":"high_pric","stck_lwpr":"low_pric"}
    values = {k:abs(required_number(row,v)) for k,v in names.items()}
    return dict(stck_bsop_date=row["dt"],acml_vol=required_number(row,"trde_qty"),
                acml_tr_pbmn=required_number(row,"trde_prica")*1_000_000,**values)

def status(info):
    state = info["state"].strip()
    if not state or not str(info["orderWarning"]).strip():
        raise ValueError("missing trading status")
    risk = bool(re.search("관리종목|거래정지|정리매매|투자주의|투자위험|투자경고|불성실|단기과열",state))
    return dict(temp_stop_yn="Y" if "거래정지" in state else "N",
                invt_caful_yn="Y" if risk else "N",sltr_yn="Y" if "정리매매" in state else "N",
                mang_issu_cls_code="Y" if "관리종목" in state else "N",
                mrkt_warn_cls_code="00" if str(info["orderWarning"])=="0" else "01")

class Client:
    def __init__(self):
        body = dict(grant_type="client_credentials",appkey=os.environ["KIWOOM_APP_KEY"],
                    secretkey=os.environ["KIWOOM_SECRET_KEY"])
        self.token = post("/oauth2/token",body,{"api-id":"au10001"})[0]["token"]
        if not self.token:
            raise ValueError("missing access token")
        self.info = {}
        self.events = None

    def query(self,tr,body,key=""):
        headers = {"api-id":tr,"authorization":"Bearer "+self.token,
                   "cont-yn":"Y" if key else "N","next-key":key}
        time.sleep(.25)
        return post("/api/dostk/"+ROUTES[tr],body,headers)

    def refresh(self):
        key, info = "", {}
        for _ in range(30):
            result,headers = self.query("ka10099",{"mrkt_tp":"0"},key)
            for row in result["list"]:
                info[row["code"]]=row
            if headers.get("cont-yn")!="Y":
                if not info:
                    raise ValueError("empty KOSPI master")
                self.info=info
                return
            key=headers["next-key"]
            if not key:
                raise ValueError("missing pagination key")
        raise ValueError("incomplete KOSPI master")

    def prepare(self,action,day):
        self.refresh()
        if action=="facts":
            self.events = None
            try:
                self.events = disclosures(day)
            except (KeyError,ValueError,OSError,TypeError):
                print("DART unavailable; selection blocked",flush=True)

    def chart(self,code,day,adjust="1"):
        data,_ = self.query("ka10081",dict(stk_cd=code,base_dt=day,upd_stkpc_tp=adjust))
        if data["stk_cd"] not in (code,code.removesuffix("_NX")):
            raise ValueError("symbol mismatch")
        return data["stk_dt_pole_chart_qry"]

    def calendar(self,day):
        # Require same-day KRX activity before starting any evening collection.
        dates = [self.chart(c,day)[0]["dt"] for c in ("005930","000660")]
        if all(d==day for d in dates):
            return {day:"Y"}
        if all(d<day for d in dates):
            return {day:"N"}
        raise ValueError("session not confirmed")

    def nx(self,code):
        info = self.info[code]
        flags = status(info)
        if info["nxtEnable"]!="Y" or "Y" in flags.values() or flags["mrkt_warn_cls_code"]!="00":
            raise ValueError("NXT not enabled")
        day = kis.now().strftime("%Y%m%d")
        row = self.chart(code+"_NX",day,"0")[0]
        if row["dt"]!=day:
            raise ValueError("stale NX bar")
        return dict(stck_shrn_iscd=code,stck_prpr=abs(required_number(row,"cur_prc")),
                    acml_tr_pbmn=required_number(row,"trde_prica")*1_000_000,temp_stop_yn="N")

    def quote(self,code):
        p = self.nx(code)
        b,_ = self.query("ka10004",dict(stk_cd=code+"_NX"))
        book = dict(aspr_acpt_hour=b["bid_req_base_tm"],bidp1=abs(required_number(b,"buy_fpr_bid")),
                    askp1=abs(required_number(b,"sel_fpr_bid")))
        return dict(p=p,book=book,at=kis.now().isoformat(),provider="kiwoom")

    def facts(self,code,day):
        date = day.strftime("%Y%m%d")
        info = self.info[code]
        rows = self.chart(code,date)
        if rows[0]["dt"]!=date:
            raise ValueError("missing current KRX session")
        chart = [bar(r) for r in rows[:65]]
        p = dict(stck_shrn_iscd=code,bstp_kor_isnm=info["upName"],stck_prpr=chart[0]["stck_clpr"],**status(info))
        flow = []
        try:
            data,_ = self.query("ka10059",dict(dt=date,stk_cd=code,amt_qty_tp="1",trde_tp="0",unit_tp="1"))
            flow = [dict(stck_bsop_date=r["dt"],frgn_ntby_tr_pbmn=r["frgnr_invsr"],
                         orgn_ntby_tr_pbmn=r["orgn"]) for r in data["stk_invsr_orgn"][:5]]
        except (KeyError,ValueError,TypeError,OSError):
            print(code,"flow unavailable",flush=True)
        return dict(provider="kiwoom",chart=chart,flow=flow,p=p,at=kis.now().isoformat(),
                    news=None if self.events is None else self.events.get(code,[]))
