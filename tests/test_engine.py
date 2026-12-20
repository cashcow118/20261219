import dataclasses
import datetime as dt
from pathlib import Path
import sys
import tempfile
import unittest
import yaml
from kstock_lab.data import load_folder, timestamp, number, Context
from kstock_lab.engine import screen
from kstock_lab.indicators import rsi, macd, sma, features, Bar
from kstock_lab.scoring import WEIGHTS
from kstock_lab.strategies import evaluate

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
from make_demo import generate

class ScreeningTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path=Path(self.temp.name)
        generate(path)
        self.daily,self.context,self.nxt=load_folder(path)
        self.cfg=yaml.safe_load((ROOT/"configs/default.yaml").read_text())
        self.as_of=timestamp("2026-12-18T19:00:00+09:00")

    def run_scan(self,daily=None,context=None,nxt=None,as_of=None):
        return screen(self.daily if daily is None else daily,
                      self.context if context is None else context,
                      self.nxt if nxt is None else nxt,
                      as_of or self.as_of,self.cfg)

    def candidate(self,r,symbol="DEMO-A"):
        return next(x for x in r["results"] if x["symbol"]==symbol)

    def test_total_weights(self):
        self.assertEqual(sum(WEIGHTS.values()),100)

    def test_one_candidate(self):
        r=self.run_scan()
        self.assertEqual(r["selected"],"DEMO-A")
        self.assertEqual(r["candidate_count"],1)
        self.assertEqual(self.candidate(r,"DEMO-B")["status"],"excluded")

    def test_partial_data_not_zero_filled(self):
        c=self.candidate(self.run_scan(),"DEMO-MISSING")
        self.assertEqual(c["status"],"insufficient_data")
        self.assertLess(c["score_lower"],c["score_upper"])

    def test_missing_institution_and_volume_ls_electric_fixture(self):
        # Unverified report observations are deliberately incomplete and not converted into history.
        context=[Context("010120",self.as_of.date(),self.as_of-dt.timedelta(minutes=2),
                         "UNVERIFIED_PREVIOUS_REPORT",{"name":"LS ELECTRIC","foreign_net":15000000000})]
        r=self.run_scan(daily=[],context=context,nxt=[])
        c=self.candidate(r,"010120")
        self.assertEqual(r["candidate_count"],0)
        self.assertEqual(c["status"],"insufficient_data")
        self.assertIn("institution_net",c["missing"])
        self.assertIn("complete_technical_indicators",c["missing"])

    def test_future_context_is_ignored(self):
        future=dataclasses.replace(self.context[0],observed_at=self.as_of+dt.timedelta(minutes=10),
                                   fields={**self.context[0].fields,"risk_blocked":True})
        self.assertEqual(self.run_scan(context=self.context+[future]),self.run_scan())

    def test_future_nxt_is_ignored(self):
        future=dataclasses.replace(self.nxt[1],observed_at=self.as_of+dt.timedelta(minutes=10),price=20000)
        self.assertEqual(self.run_scan(nxt=self.nxt+[future]),self.run_scan())

    def test_future_daily_is_ignored(self):
        future=dataclasses.replace(self.daily[-1],session=self.as_of.date()+dt.timedelta(days=3),
                                   available_at=self.as_of+dt.timedelta(days=3))
        self.assertEqual(self.run_scan(daily=self.daily+[future]),self.run_scan())

    def with_context(self,**changes):
        return [dataclasses.replace(x,fields={**x.fields,**changes}) if x.symbol=="DEMO-A" else x for x in self.context]

    def test_no_selection_on_holiday(self):
        r=self.run_scan(context=self.with_context(session_open=False))
        self.assertEqual(r["candidate_count"],0)

    def test_no_selection_without_nxt(self):
        self.assertEqual(self.run_scan(nxt=[])["candidate_count"],0)

    def test_stale_nxt(self):
        r=self.run_scan(as_of=self.as_of+dt.timedelta(minutes=40))
        self.assertEqual(self.candidate(r)["status"],"insufficient_data")

    def test_nxt_chase_limit(self):
        arr=[dataclasses.replace(x,price=11500,bid=11495,ask=11505) if x.symbol=="DEMO-A" and x.observed_at.hour==18 else x for x in self.nxt]
        r=self.run_scan(nxt=arr)
        self.assertIn("nxt_premium_chase",self.candidate(r)["watch_reasons"])
        self.assertIsNone(r["selected"])

    def test_spread_limit(self):
        arr=[dataclasses.replace(x,bid=11000,ask=11400) if x.symbol=="DEMO-A" and x.observed_at.hour==18 else x for x in self.nxt]
        self.assertIsNone(self.run_scan(nxt=arr)["selected"])

    def test_unverified_catalyst_cannot_pass(self):
        r=self.run_scan(context=self.with_context(catalyst_source=""))
        self.assertEqual(self.candidate(r)["status"],"insufficient_data")

    def test_future_catalyst_cannot_pass(self):
        r=self.run_scan(context=self.with_context(catalyst_at=self.as_of+dt.timedelta(days=1)))
        self.assertEqual(self.candidate(r)["status"],"insufficient_data")

    def test_unresolved_tie(self):
        context=[dataclasses.replace(x,fields={**x.fields,"risk_blocked":False}) if x.symbol=="DEMO-B" else x for x in self.context]
        r=self.run_scan(context=context)
        self.assertIsNone(r["selected"])
        self.assertIn("tie",r["reason"])

    def test_flow_block(self):
        r=self.run_scan(context=self.with_context(foreign_net=-1000000000,institution_net=-1000000000))
        self.assertIn("large_joint_net_selling",self.candidate(r)["excluded_reasons"])

    def test_empty_input(self):
        self.assertEqual(self.run_scan(daily=[],context=[],nxt=[])["candidate_count"],0)

    def test_reject_bad_numbers(self):
        for bad in ["NaN","Inf","-Inf"]:
            with self.assertRaises(ValueError): number(bad)

    def test_reject_naive_as_of(self):
        with self.assertRaises(ValueError):
            self.run_scan(as_of=dt.datetime(2026,12,18,19))

    def test_price_rise_without_turnover(self):
        arr=[dataclasses.replace(x,turnover=100000000) if x.symbol=="DEMO-A" else x for x in self.nxt]
        r=self.run_scan(nxt=arr)
        self.assertIn("price_rise_without_incremental_turnover",self.candidate(r)["watch_reasons"])

    def test_conflicting_observations(self):
        conflict=dataclasses.replace(self.nxt[0],price=11500)
        with self.assertRaises(ValueError): self.run_scan(nxt=self.nxt+[conflict])

    def test_research_mode_rejects_demo(self):
        with self.assertRaisesRegex(ValueError,"fixture"):
            screen(self.daily,self.context,self.nxt,self.as_of,self.cfg,mode="research")

    def test_historical_preclose_bar_is_not_used(self):
        row=self.daily[0]
        premature=dataclasses.replace(row,available_at=row.available_at.replace(hour=12))
        r=self.run_scan(daily=[premature,*self.daily[1:]])
        self.assertIsNone(r["selected"])
        self.assertIn("daily_close_not_final_at_ordinary_session_end",self.candidate(r)["missing"])

    def test_pullback_strategy_positive_case(self):
        closes=[100+i*.2 for i in range(70)]+[113.6,113.3,113.0,114.1]
        bars=[Bar(close=c,open=c-.1,high=c+.1,low=c-.1,volume=500 if 70<=i<=72 else 1000,turnover=c*1000) for i,c in enumerate(closes)]
        f=features(bars)
        self.assertTrue(evaluate(bars,f,{},self.cfg)["pullback"])

    def test_indicators(self):
        self.assertEqual(sma([1,2,3],2),2.5)
        self.assertIsNone(sma([1,2],3))
        self.assertEqual(rsi([5]*15),50)
        self.assertEqual(rsi(list(range(1,16))),100)
        self.assertEqual(macd([5]*50),(0,0))
        self.assertIsNone(macd([1]*20))


if __name__=="__main__":
    unittest.main()
