import unittest
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from devops_agent.api import create_app
from devops_agent.store import Store
from devops_agent.team.api import install_team
from devops_agent.team.store import TeamStore
from devops_agent.team.agents import qa_demo, development_demo

class TeamTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        path=self.temp.name+"/team.db"
        self.store=TeamStore(path)
        self.tokens={k:k*32 for k in ("operator","viewer","approver")}
        self.client=TestClient(install_team(create_app(Store(path),self.tokens,0),self.store))
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.temp.cleanup()
    def post(self,path,body=None,role="operator"):
        return self.client.post("/api/v1/team/"+path,json={} if body is None else body,headers={"Authorization":"Bearer "+self.tokens[role]})
    def new(self,mode="demo"):
        res=self.post("tickets",{"title":"Task","requirement":"Implement a benign feature","acceptance":["Tests pass"],"mode":mode})
        self.assertEqual(res.status_code,201)
        return res.json()["id"]
    def step(self,id,action,body=None,role="operator"):
        return self.post("tickets/"+id+"/"+action,body,role)
    def test_demo_end_to_end(self):
        id=self.new()
        self.assertEqual(self.step(id,"plan").json()["state"],"planned")
        self.assertEqual(len(self.store.get(id)["role_handoffs"]),4)
        self.assertEqual(self.step(id,"demo-develop").json()["state"],"developed")
        qa=self.step(id,"demo-qa").json()
        self.assertEqual(qa["state"],"qa_passed")
        self.assertEqual(qa["qa"]["passed"],10)
        release={"notes":"Review the demo","rollback_plan":"Keep previously approved source"}
        self.assertEqual(self.step(id,"release",release).json()["state"],"release_ready")
        decision={"approve":True,"note":"Independent review accepted"}
        self.assertEqual(self.step(id,"decision",decision).status_code,403)
        self.assertEqual(self.step(id,"decision",decision,"approver").json()["state"],"approved_for_manual_release")
        self.assertEqual(self.step(id,"decision",decision,"approver").status_code,409)
        self.assertEqual(len(self.store.events(id)),6)
    def test_project_mismatch_failure(self):
        id=self.new("project")
        self.assertEqual(self.step(id,"plan").status_code,200)
        self.assertEqual(self.step(id,"demo-develop").status_code,409)
        sha="a"*40
        self.assertEqual(self.step(id,"develop",{"commit":sha,"change_summary":"Reviewed change"}).json()["state"],"developed")
        qa={"commit":"b"*40,"ci_reference":"CI example 100","passed":5,"failed":1,"notes":"One failed","reviewed_acceptance":True}
        self.assertEqual(self.step(id,"qa",qa).status_code,409)
        qa["commit"]=sha
        self.assertEqual(self.step(id,"qa",qa).json()["state"],"qa_failed")
        self.assertEqual(self.step(id,"release",{"notes":"note","rollback_plan":"rollback"}).status_code,409)
        self.assertIn("not_independently_verified",self.store.get(id)["qa"]["evidence_origin"])
    def test_roles_and_stage(self):
        id=self.new()
        self.assertEqual(self.step(id,"demo-qa").status_code,409)
        self.assertEqual(self.step(id,"plan",role="viewer").status_code,403)
        self.assertEqual(self.step(id,"decision",{"approve":True,"note":"Review"},"approver").status_code,409)
        self.assertEqual(self.client.get("/api/v1/team/tickets").status_code,401)
        self.assertEqual(self.client.get("/team").status_code,200)
        self.assertEqual(self.client.get("/team-assets/app.js").status_code,200)
    def test_stale_record_and_demo_hash(self):
        id=self.new()
        t=self.store.get(id)
        self.store.advance(t,"planned","operator",{})
        with self.assertRaises(ValueError):self.store.advance(t,"planned","operator",{})
        self.assertEqual(qa_demo(development_demo()["sha256"])["passed"],10)
        with self.assertRaises(ValueError):qa_demo("a"*64)
