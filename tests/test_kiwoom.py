from datetime import date,datetime
import os
from unittest import TestCase
from unittest.mock import patch
from kstock_lab import kiwoom as kw,kis
from kstock_lab.data import KST

DAY="20261218"
CODE="000001"
NOW=datetime(2026,12,18,18,56,tzinfo=KST)
ROW=dict(dt=DAY,cur_prc="-15000",open_pric="+14700",high_pric="15100",low_pric="14600",
         trde_qty="100000",trde_prica="1500")
INFO=dict(code=CODE,state="증거금20%",orderWarning="0",upName="전기",nxtEnable="Y")

class KiwoomTests(TestCase):
    def setUp(self):
        self.api=object.__new__(kw.Client)
        self.api.info={CODE:INFO}
        self.api.events={}

    def test_token_and_read_only(self):
        with patch.dict(os.environ,KIWOOM_APP_KEY="example",KIWOOM_SECRET_KEY="example"), patch.object(
                kw,"post",return_value=({"token":"test"},{})) as call, patch.object(kw.time,"sleep"):
            api=kw.Client()
            self.assertEqual(call.call_args.args[0],"/oauth2/token")
            with self.assertRaises(KeyError):
                api.query("kt10000",{})
            self.assertEqual(call.call_count,1)

    def test_pagination(self):
        results=[({"list":[INFO]},{"cont-yn":"Y","next-key":"more"}),
                 ({"list":[dict(INFO,code="000002")]},{})]
        with patch.object(self.api,"query",side_effect=results) as q:
            self.api.refresh()
            self.assertEqual(q.call_args.args[2],"more")
            self.assertEqual(len(self.api.info),2)

    def test_krx_and_signed_flows(self):
        data={"stk_invsr_orgn":[dict(dt=DAY,frgnr_invsr="-10",orgn="+15")]}
        with patch.object(self.api,"chart",return_value=[ROW]),patch.object(self.api,"query",return_value=(data,{})) as q:
            facts=self.api.facts(CODE,NOW.date())
            self.assertEqual(q.call_args.args[1]["trde_tp"],"0")
            self.assertEqual(facts["chart"][0]["stck_clpr"],15000)
            self.assertEqual(facts["chart"][0]["acml_tr_pbmn"],1500000000)
            self.assertEqual(kis.flows(facts,[DAY])["foreign_net"],-10000000)

    def test_nxt(self):
        data=[(dict(stk_cd=CODE+"_NX",stk_dt_pole_chart_qry=[ROW]),{}),
              (dict(bid_req_base_tm="185559",buy_fpr_bid="-14990",sel_fpr_bid="+15010"),{})]
        with patch.object(self.api,"query",side_effect=data) as q,patch.object(kis,"now",return_value=NOW):
            tick=kis.tick(CODE,1000000000,self.api.quote(CODE))
            for call in q.call_args_list:
                self.assertEqual(call.args[1]["stk_cd"],CODE+"_NX")
            self.assertEqual((tick.turnover,tick.bid,tick.ask),(500000000,14990,15010))
            self.assertIn("Kiwoom",tick.source)

    def test_ineligible(self):
        self.api.info[CODE]=dict(INFO,nxtEnable="N")
        with self.assertRaises(ValueError):
            self.api.nx(CODE)

    def test_stale_date(self):
        with patch.object(self.api,"chart",return_value=[dict(ROW,dt="20261217")]),patch.object(kis,"now",return_value=NOW):
            with self.assertRaises(ValueError):
                self.api.nx(CODE)
            self.assertEqual(self.api.calendar(DAY)[DAY],"N")

    def test_missing_vs_empty_disclosures(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(kw.disclosures(DAY))
        with self.assertRaises(ValueError):
            kw.signal(CODE,dict(news=None))
        self.assertFalse(kw.signal(CODE,dict(news=[]))[0]["catalyst_verified"])

    def test_receipt(self):
        row=dict(iscd1=CODE,data_dt=DAY,data_tm="180000",hts_pbnt_titl_cntt="주식소각결정",receipt="20261218000001")
        result=kw.signal(CODE,dict(news=[row],at=NOW.isoformat()))
        self.assertTrue(result[0]["catalyst_source"].endswith(row["receipt"]))

    def test_warning(self):
        self.assertEqual(kw.status(dict(INFO,orderWarning="2"))["mrkt_warn_cls_code"],"01")
