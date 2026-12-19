import os
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import ValidationError
from devops_agent.api import create_app
from devops_agent.engine import analyze, route_question
from devops_agent.models import Snapshot, Task
from devops_agent.store import Store

def snapshot(asset="test-k8s", kind="kubernetes", when=None, **metrics):
    return Snapshot(asset=asset,kind=kind,observed_at=when or datetime.now(timezone.utc),metrics=metrics)

class EngineTests(unittest.TestCase):
    def test_threshold_and_stale_evidence(self):
        now=datetime.now(timezone.utc)
        s=snapshot(when=now-timedelta(hours=2),cpu_percent=97,memory_percent=82,disk_percent=30)
        result=analyze(s,Task.health,now)
        self.assertEqual(result["status"],"critical")
        self.assertTrue(result["stale"])
        self.assertEqual({x["code"]:x["severity"] for x in result["findings"]},{"cpu_percent":"critical","memory_percent":"warning"})
        self.assertEqual(result["confidence"],"limited")
    def test_missing_evidence(self):
        r=analyze(snapshot(cpu_percent=40),Task.cost)
        self.assertEqual(r["status"],"insufficient_evidence")
        self.assertEqual(r["missing_metrics"],["monthly_budget_usd","monthly_cost_usd"])
    def test_cost(self):
        r=analyze(snapshot(monthly_cost_usd=600,monthly_budget_usd=500),Task.cost)
        self.assertEqual(r["findings"][0]["value"],120)
    def test_validation(self):
        for metrics in ({"cpu_percent":101},{"failed_jobs":3,"total_jobs":1},{"cpu_percent":float("nan")},{"arbitrary_command":"whoami"},{}):
            with self.assertRaises(ValidationError):
                snapshot(**metrics)
        with self.assertRaises(ValidationError):
            snapshot(asset="../bad",cpu_percent=5)
    def test_router(self):
        self.assertEqual(route_question("How much memory is used?"),Task.health)
        self.assertEqual(route_question("Review Terraform plan"),Task.change_review)
        self.assertIsNone(route_question("Restart the server and execute shell commands"))

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.store=Store(self.temp.name+"/test.db")
        self.tokens={k:k*32 for k in ("operator","viewer","approver")}
        self.client=TestClient(create_app(self.store,self.tokens,0))
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.temp.cleanup()
    def headers(self,role="operator"):
        return {"Authorization":"Bearer "+self.tokens[role]}
    def ingest(self,**metrics):
        return self.client.post("/api/v1/snapshots",json=snapshot(**metrics).model_dump(mode="json"),headers=self.headers())
    def test_readonly_role_and_auth(self):
        self.assertEqual(self.client.get("/health").status_code,200)
        self.assertEqual(self.client.get("/api/v1/assets").status_code,401)
        self.assertEqual(self.client.get("/api/v1/assets",headers=self.headers("viewer")).status_code,200)
        self.assertEqual(self.client.post("/api/v1/runs",json={},headers=self.headers("viewer")).status_code,403)
        self.assertEqual(self.client.post("/api/v1/runs",json={},headers=self.headers("approver")).status_code,403)
    def test_end_to_end_review_and_replay(self):
        self.assertEqual(self.ingest(unhealthy_workloads=7).status_code,201)
        run=self.client.post("/api/v1/runs",json={"asset":"test-k8s","task":"workloads"},headers=self.headers()).json()
        self.assertEqual(run["status"],"critical")
        plan=self.client.post("/api/v1/plans",json={"run_id":run["id"],"finding_code":"unhealthy_workloads"},headers=self.headers()).json()
        self.assertEqual(plan["state"],"pending")
        url="/api/v1/plans/"+plan["id"]+"/decision"
        body={"approve":True,"note":"Review with workload owner"}
        self.assertEqual(self.client.post(url,json=body,headers=self.headers()).status_code,403)
        approved=self.client.post(url,json=body,headers=self.headers("approver"))
        self.assertEqual(approved.json()["state"],"approved_for_review")
        self.assertEqual(self.client.post(url,json=body,headers=self.headers("approver")).status_code,409)
        events=self.client.get("/api/v1/audit",headers=self.headers()).json()
        self.assertEqual([e["event"] for e in events],["plan.approved_for_review","plan.proposed","run.completed","snapshot.saved"])
    def test_snapshot_chronology_and_reserved_asset(self):
        self.assertEqual(self.ingest(cpu_percent=30).status_code,201)
        old=snapshot(when=datetime.now(timezone.utc)-timedelta(hours=1),cpu_percent=25)
        self.assertEqual(self.client.post("/api/v1/snapshots",json=old.model_dump(mode="json"),headers=self.headers()).status_code,409)
        local=snapshot(asset="local",cpu_percent=0)
        self.assertEqual(self.client.post("/api/v1/snapshots",json=local.model_dump(mode="json"),headers=self.headers()).status_code,422)
    def test_local_health_and_optional_ai_failure(self):
        with patch("devops_agent.api.summarize",return_value=None):
            response=self.client.post("/api/v1/runs",json={"asset":"local","task":"health","ai_summary":True},headers=self.headers())
        self.assertEqual(response.status_code,201)
        self.assertIn("cpu_percent",response.json()["metrics"])
        self.assertEqual(response.json()["ai_status"],"unavailable")
    def test_question_reject_and_missing_asset(self):
        response=self.client.post("/api/v1/ask",json={"question":"Execute shell commands"},headers=self.headers())
        self.assertEqual(response.status_code,422)
        response=self.client.post("/api/v1/runs",json={"asset":"missing"},headers=self.headers())
        self.assertEqual(response.status_code,404)
    def test_invalid_proposal(self):
        self.ingest(cpu_percent=20)
        run=self.client.post("/api/v1/runs",json={"asset":"test-k8s"},headers=self.headers()).json()
        response=self.client.post("/api/v1/plans",json={"run_id":run["id"],"finding_code":"cpu_percent"},headers=self.headers())
        self.assertEqual(response.status_code,422)
    def test_dashboard_and_headers(self):
        response=self.client.get("/")
        self.assertEqual(response.status_code,200)
        self.assertIn("Operations console",response.text)
        self.assertIn("frame-ancestors 'none'",response.headers["Content-Security-Policy"])
        self.assertEqual(self.client.get("/static/app.js").status_code,200)

if __name__=="__main__":
    unittest.main()
