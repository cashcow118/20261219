import datetime as dt
import sqlite3
import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
from kstock_lab import kis,live,dashboard
from kstock_lab.data import timestamp

def clock(hm):
    return timestamp("2026-12-18T"+hm+":00+09:00")

def sample(code,group,close):
    rows = []
    for i in range(65):
        c = 10000+i*15 if i<64 else close
        rows.append(dict(stck_bsop_date=(clock("19:00")-dt.timedelta(days=64-i)).strftime("%Y%m%d"),
            stck_clpr=c,stck_oprc=c-35,stck_hgpr=c+7,stck_lwpr=c-70,
            acml_vol=200000 if i==64 else 100000,acml_tr_pbmn=c*(200000 if i==64 else 100000),
            frgn_ntby_tr_pbmn="100",orgn_ntby_tr_pbmn="50"))
    return dict(chart=rows,flow=rows[-5:],p=dict(stck_shrn_iscd=code,bstp_kor_isnm=group,
        stck_prpr=close,temp_stop_yn="N",invt_caful_yn="N",sltr_yn="N",mang_issu_cls_code="N",
        mrkt_warn_cls_code="00"),at=clock("18:48").isoformat(),news=[dict(iscd1=code,
        data_dt="20261218",data_tm="170000",hts_pbnt_titl_cntt="주식소각 결정")])

def quote(hm,price,total):
    return dict(at=clock(hm).isoformat(),p=dict(stck_shrn_iscd="000001",temp_stop_yn="N",stck_prpr=price,acml_tr_pbmn=total),
        book=dict(aspr_acpt_hour=hm.replace(":","")+"00",bidp1=price-5,askp1=price+5))

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.db = live.connect(":memory:")
        self.addCleanup(self.db.close)
        self.names = {"000001":"<A>","000002":"B","000003":"C"}
        for code,g,c in zip(self.names,"XXY",[11030,10960,10800]):
            live.record(self.db,"20261218","1847",code,sample(code,g,c))
        self.add("1601",dict(value=100,at=clock("16:01").isoformat()))
        self.add("1825",quote("18:25",11030,140000000))
        self.add("1856",quote("18:56",11055,200000000))

    def add(self,slot,data):
        live.record(self.db,"20261218",slot,"000001",data)

    def scan(self):
        return live.build(self.db,self.names,clock("19:00"))

    def test_selection_and_html(self):
        report = self.scan()
        self.assertEqual(report["selected"],"000001")
        html = dashboard.render([report],"ok")
        self.assertIn("&lt;A&gt;",html)
        self.assertNotIn("<A>",html)
        self.assertIn("★ 선정",html)
        self.assertEqual(report["results"][0]["live"]["foreign_net"],100000000)

    def test_second_run_changes_selection(self):
        for code,v in live.read(self.db,"20261218","1847").items():
            v["at"]=clock("19:28").isoformat()
            live.record(self.db,"20261218","1927",code,v)
        self.add("1936",quote("19:36",11500,300000000))
        self.assertIsNone(live.build(self.db,self.names,clock("19:40"))["selected"])
        self.assertEqual(self.scan()["selected"],"000001")

    def test_no_reuse_of_previous_context(self):
        with self.assertRaises(ValueError):
            live.build(self.db,self.names,clock("19:40"))

    def test_no_overwrites(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("1825",{})

    def test_stale_book(self):
        q = quote("18:56",100,200)
        q["book"]["aspr_acpt_hour"]="175000"
        with self.assertRaises(ValueError):
            kis.tick("000001",0,q)

    def test_master(self):
        lines = [f"{i:06d}   "+("x"*12)+"name"+" "*19+"Y"+" "*207 for i in range(100)]
        self.assertEqual(kis.universe(lines)["000001"],"name")
        with self.assertRaises(ValueError):
            kis.universe(lines[1:])

    def test_future_headline(self):
        v = sample("000001","X",11030)
        v["news"][0]["data_tm"]="190100"
        self.assertFalse(kis.news_signal("000001",v)[0]["catalyst_verified"])

    def test_negative_headline(self):
        v = sample("000001","X",11030)
        v["news"][0]["hts_pbnt_titl_cntt"]="공급계약 해지"
        self.assertTrue(kis.news_signal("000001",v)[1])

    def test_holiday(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(live,"OUT",Path(tmp)),              patch.object(kis,"now",return_value=clock("16:00")), patch.object(kis,"Client") as api,              patch.object(kis,"members") as members:
            api.return_value.calendar.return_value={"20261218":"N"}
            live.run()
            members.assert_not_called()
            self.assertIn("휴장일",(Path(tmp)/"dashboard.html").read_text(encoding="utf8"))

    def test_missing_news_does_not_score(self):
        v = sample("000001","X",11030)
        v["news"]=[]
        with self.assertRaises(ValueError):
            kis.news_signal("000001",v)

    def test_suspension(self):
        q=quote("18:56",100,200)
        q["p"]["temp_stop_yn"]="Y"
        with self.assertRaises(ValueError):
            kis.tick("000001",0,q)

    def test_daily_schedule(self):
        current=[clock("15:58")]
        def advance(seconds):
            current[0]+=dt.timedelta(seconds=seconds)
        calls=[]
        def capture(db,api,names,target):
            self.assertEqual(current[0],target)
            calls.append(target.strftime("%H%M"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(live,"OUT",Path(tmp)), patch.object(
                kis,"now",side_effect=lambda:current[0]), patch.object(kis,"Client") as api, patch.object(
                kis,"members",return_value=self.names), patch.object(live.time,"sleep",side_effect=advance), patch.object(
                live,"run_slot",side_effect=capture):
            api.return_value.calendar.return_value={"20261218":"Y"}
            self.assertEqual(live.run(),0)
        self.assertEqual(calls,["1601","1825","1847","1856","1900","1927","1936","1940"])

    def test_kiwoom_pipeline(self):
        with self.db:
            self.db.execute("DELETE FROM samples WHERE slot='1847'")
        for code,g,c in zip(self.names,"XXY",[11030,10960,10800]):
            v=sample(code,g,c)
            v["provider"]="kiwoom"
            v["news"][0]["receipt"]="20261218000001"
            live.record(self.db,"20261218","1847",code,v)
        report=self.scan()
        self.assertEqual(report["selected"],"000001")
        self.assertEqual(report["results"][0]["provenance"]["context_source"],"Kiwoom REST")
        self.assertIn("dart.fss.or.kr",dashboard.render([report],"ok"))
