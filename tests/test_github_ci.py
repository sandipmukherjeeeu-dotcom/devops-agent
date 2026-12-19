import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from datetime import datetime, timezone, timedelta
from devops_agent.api import create_app
from devops_agent.store import Store
from devops_agent.team.store import TeamStore
from devops_agent.team.api import install_team
from devops_agent.team.github_ci import Config, evaluate, normalized, gate

CFG=Config("owner/project")
SHA="a"*40

def run(number=3,conclusion="success",status="completed",sha=SHA,branch="main",attempt=1):
    return {"id":number,"run_number":number,"run_attempt":attempt,"head_sha":sha,"head_branch":branch,
            "event":"push","repository":{"full_name":"owner/project"},"head_repository":{"full_name":"owner/project"},
            "path":".github/workflows/ci.yml","status":status,"conclusion":conclusion}

class CIProviderTests(unittest.TestCase):
    def test_exact_revision_and_latest_run(self):
        result=evaluate(CFG,SHA,{"workflow_runs":[run(2),run(3,"failure"),run(4,sha="b"*40)]})
        self.assertEqual(result["state"],"failure")
        self.assertEqual(result["run_id"],3)
        self.assertEqual(evaluate(CFG,SHA,{"workflow_runs":[run(3,branch="dev")]})["state"],"pending")
    def test_rerun_and_in_progress(self):
        result=evaluate(CFG,SHA,{"workflow_runs":[run(3),run(3,None,"in_progress",attempt=2)]})
        self.assertEqual(result["state"],"pending")
    def test_stale_gate(self):
        ticket={"require_ci":True,"development":{"commit":SHA},"ci":normalized(CFG,SHA,"success")}
        gate(ticket,CFG)
        ticket["ci"]["checked_at"]=(datetime.now(timezone.utc)-timedelta(minutes=11)).isoformat()
        with self.assertRaises(ValueError):gate(ticket,CFG)

class CIVerifiedWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        path=self.temp.name+"/team.db"
        self.store=TeamStore(path)
        self.tokens={k:k*32 for k in ("operator","viewer","approver")}
        self.client=TestClient(install_team(create_app(Store(path),self.tokens,0),self.store))
        self.client.__enter__()
        self.config=patch.dict("os.environ",{"DEVOPS_GITHUB_REPOSITORY":"owner/project","DEVOPS_GITHUB_WORKFLOW":"ci.yml","DEVOPS_GITHUB_BRANCH":"main"})
        self.config.start()
        self.fetch=patch("devops_agent.team.github_ci.retrieve",return_value=evaluate(CFG,SHA,{"workflow_runs":[]}))
        self.mock_fetch=self.fetch.start()
    def tearDown(self):
        self.fetch.stop()
        self.config.stop()
        self.client.__exit__(None,None,None)
        self.temp.cleanup()
    def post(self,path,body=None,role="operator"):
        return self.client.post("/api/v1/team/"+path,json={} if body is None else body,headers={"Authorization":"Bearer "+self.tokens[role]})
    def test_verified_ci_release_gate(self):
        c=self.post("tickets",{"title":"Task","requirement":"A feature","acceptance":["Tests pass"],"mode":"project","require_ci":True})
        self.assertEqual(c.status_code,201)
        prefix="tickets/"+c.json()["id"]+"/"
        self.assertEqual(self.post(prefix+"plan").status_code,200)
        self.assertEqual(self.post(prefix+"develop",{"commit":SHA,"change_summary":"Reviewed code"}).status_code,200)
        qa={"commit":SHA,"ci_reference":"QA report 1","passed":2,"failed":0,"reviewed_acceptance":True,"notes":"Acceptance reviewed"}
        self.assertEqual(self.post(prefix+"qa",qa).json()["state"],"qa_passed")
        rel={"notes":"Release review","rollback_plan":"Retain previous known-good artifact"}
        self.assertEqual(self.post(prefix+"release",rel).status_code,409)
        self.mock_fetch.return_value=evaluate(CFG,SHA,{"workflow_runs":[run(3,"failure")]})
        self.assertEqual(self.post(prefix+"refresh-ci").json()["ci"]["state"],"failure")
        self.assertEqual(self.post(prefix+"release",rel).status_code,409)
        self.mock_fetch.return_value=evaluate(CFG,SHA,{"workflow_runs":[run(3)]})
        self.assertEqual(self.post(prefix+"refresh-ci").json()["ci"]["state"],"success")
        self.assertEqual(self.post(prefix+"release",rel).json()["release"]["verified_github_ci"]["run_id"],3)
        decision={"approve":True,"note":"Release evidence reviewed"}
        self.mock_fetch.return_value=evaluate(CFG,SHA,{"workflow_runs":[run(4,None,"in_progress")]})
        # Final approval fetches current evidence itself.
        self.assertEqual(self.post(prefix+"decision",decision,"approver").status_code,409)
        self.mock_fetch.return_value=evaluate(CFG,SHA,{"workflow_runs":[run(3)]})
        self.assertEqual(self.post(prefix+"decision",decision,"approver").json()["state"],"approved_for_manual_release")
