import base64, copy, json, unittest
from pathlib import Path
from riyue_evidence.revenue import verify_vouchers
from riyue_evidence.ledger import reconcile
from riyue_evidence.common import Denied

ROOT=Path(__file__).resolve().parents[1]
PERIOD=["2026-01-01","2026-03-31"]

def checked(text): return verify_vouchers(PERIOD,base64.b64encode(text.encode()).decode())

class RevenueTests(unittest.TestCase):
    def setUp(self):self.csv=(ROOT/"examples/revenue.csv").read_text()
    def test_reconcile(self):
        r=checked(self.csv); self.assertEqual(r["value"],200000); self.assertEqual(len(r["refs"]),3)
    def test_zero_distinguished(self):self.assertEqual(checked(self.csv)["inputs"][1]["value"],0)
    def test_duplicate(self):
        with self.assertRaises(Denied):checked(self.csv.replace("SIM-FEB","SIM-JAN"))
    def test_gap(self):
        with self.assertRaises(Denied):checked(self.csv.replace("2026-02-01","2026-02-02"))
    def test_overlap(self):
        with self.assertRaises(Denied):checked(self.csv.replace("2026-02-01","2026-01-31"))
    def test_wrong_period(self):
        with self.assertRaises(Denied):checked(self.csv.replace("2026-03-31","2026-04-01"))
    def test_precision(self):
        with self.assertRaises(Denied):checked(self.csv.replace("799.50","799.501"))
    def test_invalid_date(self):
        with self.assertRaises(Denied):checked(self.csv.replace("2026-02-28","2026-02-31"))
    def test_wrong_header(self):
        with self.assertRaises(Denied):checked(self.csv.replace("营业收入（元）","金额"))
    def test_hash_stable(self):self.assertEqual(checked(self.csv)["sha256"],checked(self.csv)["sha256"])

class LedgerTests(unittest.TestCase):
    def setUp(self):self.obj=json.loads((ROOT/"examples/synthetic-ledger.json").read_text())
    def run_case(self):return reconcile(self.obj["spec"],self.obj["packets"])
    def test_review(self):
        r=self.run_case();self.assertEqual(r["status"],"PASS"); self.assertEqual(r["facts"]["revenue"]["value"],195000); self.assertEqual(r["facts"]["gross"]["value"],95000);self.assertEqual(r["facts"]["profit"]["value"],60000);self.assertEqual(r["facts"]["net_receipts"]["value"],175000)
    def test_missing(self):
        self.obj["packets"][0]["coverage"].remove("cost");self.obj["packets"][0]["records"]=[r for r in self.obj["packets"][0]["records"] if r["kind"]!="cost"];r=self.run_case();self.assertEqual(r["status"],"PARTIAL");self.assertIn("cost",r["missing"]);self.assertNotIn("profit",r["facts"])
    def test_tamper(self):
        self.obj["packets"][0]["records"][0]["amount"]+=1
        with self.assertRaises(Denied):self.run_case()
    def test_duplicate(self):
        self.obj["packets"][0]["records"].append(copy.deepcopy(self.obj["packets"][0]["records"][0]))
        with self.assertRaises(Denied):self.run_case()
    def test_subject_mismatch(self):
        self.obj["packets"][0]["records"][0]["subject"]="SIM-OTHER"
        with self.assertRaises(Denied):self.run_case()
    def test_excludes_real_accounts(self):
        self.obj["spec"]["source"]="own"
        with self.assertRaises(Denied):self.run_case()
    def test_split_batches(self):
        records=self.obj["packets"][0]["records"]; self.obj["packets"]=[dict(coverage=[r["kind"] for r in group],records=group) for group in (records[:2],records[2:])]
        self.assertEqual(self.run_case()["status"],"PASS")
    def test_duplicate_coverage(self):
        self.obj["packets"].append(copy.deepcopy(self.obj["packets"][0]))
        with self.assertRaises(Denied):self.run_case()
    def test_blank(self):
        self.obj["packets"]=[];r=self.run_case();self.assertEqual(r["status"],"PARTIAL");self.assertEqual(r["facts"],{})
