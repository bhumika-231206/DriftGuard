import tempfile
import unittest
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from driftguard.advanced import advanced_report, compare_models, incident_markdown, subgroup_audit
from driftguard.api import create_app
from driftguard.monitor import Policy


class AdvancedTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(2)
        x=rng.normal(size=200)
        y=(x>0).astype(float)
        p=1/(1+np.exp(-x))
        self.ref={"x":x,"p":p,"y":y,"q":1-p}
        self.cur={**self.ref,"y":1-y}
        self.policy=Policy(min_samples=30)

    def report(self,cur=None,groups=None):
        return advanced_report(self.ref,self.cur if cur is None else cur,["x"],"p","y","m","b",self.policy,groups,50)

    def test_uncertainty_and_triage(self):
        r=self.report()
        self.assertGreater(r["uncertainty"]["auc_drop"]["lower"],.9)
        self.assertIn("performance_degradation",[x["signal"] for x in r["triage"]["findings"]])
        self.assertIn("95% interval",incident_markdown(r))

    def test_repeatability(self):
        self.assertEqual(self.report(),self.report())

    def test_no_labels(self):
        r=self.report({**self.cur,"y":np.full(200,np.nan)})
        self.assertIsNone(r["uncertainty"]["auc_drop"])
        self.assertEqual(r["triage"]["findings"][0]["signal"],"label_coverage")

    def test_small_class(self):
        d={**self.ref,"y":np.r_[np.ones(3),np.zeros(197)]}
        r=advanced_report(d,d,["x"],"p","y","m","b",self.policy,draws=50)
        self.assertEqual(r["uncertainty"]["status"],"insufficient_class_support")

    def test_subgroup_suppression(self):
        g=np.array(["tiny"]*5+["large"]*195)
        r=self.report(groups=(g,g))
        tiny=next(x for x in r["subgroups"]["groups"] if x["group"]=="tiny")
        self.assertIsNone(tiny["current_n"])
        self.assertEqual(tiny["status"],"suppressed")
        self.assertIsNone(r["subgroups"]["current_max_minus_min"]["tpr"])

    def test_groups_alignment(self):
        with self.assertRaises(ValueError):
            self.report(groups=(["x"],["x"]))

    def test_group_shift(self):
        a=np.array(["a"]*100+["b"]*100)
        b=np.array(["a"]*140+["b"]*60)
        r=subgroup_audit(self.ref,self.cur,a,b,["x"],"p","y",self.policy)
        self.assertAlmostEqual(r["groups"][0]["share_delta"],.2)

    def test_model_comparison(self):
        r=compare_models(self.ref,self.cur,["x"],{"a":"p","b":"q"},"y",self.policy)
        self.assertEqual(r["current_n"],200)
        self.assertGreater(r["models"][1]["current"]["auc"],r["models"][0]["current"]["auc"])

    def test_comparison_complete_case(self):
        q=self.cur["q"].copy();q[:100]=np.nan
        r=compare_models(self.ref,{**self.cur,"q":q},["x"],{"a":"p","b":"q"},"y",self.policy)
        self.assertEqual(r["status"],"limited")
        self.assertEqual(r["current_n"],100)

    def test_api_lifecycle(self):
        with tempfile.TemporaryDirectory() as temp:
            client=TestClient(create_app(Path(temp)/"db.sqlite"))
            self.assertEqual(client.get("/health").status_code,200)
            self.assertEqual(client.get("/v1/reports").json(),[])
            data={"model_id":"model","batch_id":"b","features":["x"],"probability":"p","label":"y",
                  "reference":{k:v.tolist() for k,v in self.ref.items() if k!="q"},
                  "current":{k:v.tolist() for k,v in self.cur.items() if k!="q"},"bootstrap_draws":50}
            a=client.post("/v1/reports",json=data)
            self.assertEqual(a.status_code,201,a.text)
            self.assertEqual(client.post("/v1/reports",json=data).json()["digest"],a.json()["digest"])
            self.assertEqual(client.get("/v1/reports/model/b").status_code,200)
            self.assertEqual(client.get("/v1/reports/model/missing").status_code,404)
            self.assertIn("incident report",client.get("/v1/reports/model/b/incident").text)
            self.assertIn("model",client.get("/dashboard").text)
            data["current"]=data["reference"]
            self.assertEqual(client.post("/v1/reports",json=data).status_code,409)
            data["batch_id"]="invalid"
            data["current"]={**data["current"],"p":[1.5]*200}
            self.assertEqual(client.post("/v1/reports",json=data).status_code,422)
            self.assertEqual(client.post("/v1/reports",json={**data,"extra":1}).status_code,422)

    def test_unsafe_group_markup(self):
        r=self.report(groups=(["<script>"]*200,["<script>"]*200))
        self.assertIn("subgroups",r)


if __name__=="__main__":
    unittest.main()
