import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from driftguard.dashboard import render
from driftguard.demo import run, benchmark
from driftguard.monitor import Policy, bh_adjust, distribution, monitor, psi, read_csv
from driftguard.store import save, history


class MonitorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {r["batch_id"]:r for r in run()}

    def test_bh(self):
        np.testing.assert_allclose(bh_adjust([.04,.01,.03,.2]),[.05333333,.04,.05333333,.2])

    def test_empty_bh(self):
        self.assertEqual(bh_adjust([]),[])

    def test_policy_validation(self):
        with self.assertRaises(ValueError):
            Policy(alpha=1)
        with self.assertRaises(ValueError):
            Policy(min_samples=1)

    def test_constant_psi(self):
        a=np.zeros(100)
        self.assertEqual(psi(a,a),0)
        self.assertGreater(psi(a,np.ones(100)),1)

    def test_insufficient(self):
        result=distribution(np.zeros(10),np.zeros(10),Policy())
        self.assertIsNone(result["ks"])
        self.assertEqual(result["drift"],"insufficient")

    def test_all_missing(self):
        result=distribution(np.zeros(120),np.full(120,np.nan),Policy())
        self.assertTrue(result["missing_alert"])
        self.assertIsNone(result["current_mean"])

    def test_stable(self):
        self.assertEqual(self.reports["stable"]["status"],"clear")

    def test_covariate(self):
        r=self.reports["covariate_shift"]
        self.assertIn({"type":"distribution","subject":"nuisance"},r["alerts"])
        self.assertFalse(r["performance"]["degradation"])

    def test_concept(self):
        r=self.reports["concept_shift"]
        self.assertTrue(r["performance"]["degradation"])
        self.assertFalse(any(a["type"]=="distribution" for a in r["alerts"]))

    def test_missingness(self):
        self.assertIn({"type":"missingness","subject":"signal_a"},self.reports["missingness"]["alerts"])

    def test_delayed(self):
        r=self.reports["delayed_labels"]
        self.assertEqual(r["status"],"limited")
        self.assertIsNone(r["performance"]["degradation"])

    def test_no_labels_and_one_class(self):
        d={"x":np.arange(120),"p":np.full(120,.5)}
        r=monitor(d,d,["x"],"p","y","m","b")
        self.assertIsNone(r["performance"]["current"]["auc"])
        d["y"]=np.ones(120)
        r=monitor(d,d,["x"],"p","y","m","b")
        self.assertIsNone(r["performance"]["current"]["auc"])
        self.assertEqual(r["performance"]["current"]["status"],"limited")

    def test_invalid_probability(self):
        d={"x":np.arange(120),"p":np.full(120,1.2)}
        with self.assertRaises(ValueError):
            monitor(d,d,["x"],"p","y","m","b")

    def test_invalid_label(self):
        d={"x":np.arange(120),"p":np.full(120,.5),"y":np.full(120,2)}
        with self.assertRaises(ValueError):
            monitor(d,d,["x"],"p","y","m","b")

    def test_misaligned(self):
        d={"x":np.arange(120),"p":np.ones(119)}
        with self.assertRaises(ValueError):
            monitor(d,d,["x"],"p","y","m","b")

    def test_duplicate_features(self):
        d={"x":np.arange(120),"p":np.ones(120)}
        with self.assertRaises(ValueError):
            monitor(d,d,["x","x"],"p","y","m","b")

    def test_csv_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/"x.csv"
            f.write_text("x,p\n1,.5\n,.7\n")
            d=read_csv(f,["x","p"],"y")
            self.assertTrue(np.isnan(d["x"][1]))
            self.assertTrue(np.isnan(d["y"]).all())
            for content in ("x,x,p\n1,2,.5\n","x,p\n1\n","x,p\n1,inf\n",
                            "x,p\n1,.5,extra\n","x,p\nfoo,.5\n","x\n1\n","x,p\n"):
                f.write_text(content)
                with self.subTest(content=content),self.assertRaises(ValueError):
                    read_csv(f,["x","p"],"y")

    def test_history(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/"history.sqlite"
            r=self.reports["stable"]
            self.assertEqual(save(f,r),save(f,r))
            self.assertEqual(history(f),[r])
            with self.assertRaises(ValueError):
                save(f,{**r,"status":"alert"})
            self.assertEqual(history(f),[r])

    def test_dashboard_escapes(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/"dashboard.html"
            render([{**self.reports["stable"],"batch_id":"</script><img src=x>"}],f)
            self.assertNotIn("</script><img",f.read_text())

    def test_reproducibility(self):
        self.assertEqual(self.reports,{r["batch_id"]:r for r in run()})
        json.dumps(self.reports,allow_nan=False)

    def test_benchmark(self):
        b=benchmark(range(3))
        self.assertEqual(b["covariate_shift"]["distribution_alert"],3)
        self.assertEqual(b["concept_shift"]["performance_alert"],3)
        self.assertEqual(b["missingness"]["missingness_alert"],3)
        self.assertEqual(b["delayed_labels"]["performance_comparable"],0)


if __name__=="__main__":
    unittest.main()
