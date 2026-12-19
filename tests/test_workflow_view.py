import unittest
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from devops_agent.api import create_app
from devops_agent.store import Store
from devops_agent.team.api import install_team
from devops_agent.team.store import TeamStore
from devops_agent.workflow.api import install_workflow

class WorkflowViewTests(unittest.TestCase):
    def test_workflow_static_and_auth_boundaries(self):
        with TemporaryDirectory() as tmp:
            store=Store(tmp+"/agent.db")
            app=install_workflow(install_team(create_app(store,{"viewer":"v"*32,"operator":"o"*32,"approver":"a"*32},0),TeamStore(store.path)))
            with TestClient(app) as client:
                page=client.get("/workflow")
                self.assertEqual(page.status_code,200)
                self.assertIn("Workflow canvas",page.text)
                self.assertEqual(client.get("/workflow-assets/app.js").status_code,200)
                self.assertEqual(client.get("/workflow-assets/style.css").status_code,200)
                self.assertEqual(client.get("/api/v1/team/tickets").status_code,401)
                self.assertEqual(client.get("/api/v1/team/tickets",headers={"Authorization":"Bearer "+"v"*32}).status_code,200)
