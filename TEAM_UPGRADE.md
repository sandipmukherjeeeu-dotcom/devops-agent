# DevOps Agent — delivery team extension

Stop the old application in PyCharm, extract this archive into the existing devops-agent-starter directory, and run team_main.py from PyCharm. It uses the existing .env and Python environment. The extension does not replace main.py, original source, credentials or database. Visit http://127.0.0.1:8080/team and connect with DEVOPS_OPERATOR_TOKEN. The original infrastructure console is still at /.

## Runnable demo

Create the order-quote demo work item. Run planning, prepare development evidence, execute ten actual fixed local QA cases, and create a release review with release notes and rollback criteria. Connect separately with DEVOPS_APPROVER_TOKEN to record a decision. Release approval does not deploy anything. Download the bundled demo source after development.

## Your own project

Create a work item with real requirements and acceptance criteria. Four role components create handoffs. Use your own authorized development tools and CI system, then record the reviewed exact Git commit, change summary, CI run reference and actual test counts. Failed QA prevents release review. A revised commit can invalidate prior evidence and restart QA. The platform does not autonomously write arbitrary project code, execute model output, verify external CI, or deploy software. External evidence is operator-attested, clearly labeled.

Optional local Ollama advice can add separate role-specific recommendations. Enable it only for non-sensitive ticket text. If a model is not available the deterministic plans still work. Model output cannot execute actions. The live model path has not been tested.

Test using python -m unittest discover -s tests -v. The original CI workflow discovers the new test file automatically. This is a native PyCharm update; the original Docker entrypoint still starts the base console. Before production deployment, use per-person SSO, scoped roles, independent CI evidence verification, secure audit storage and protected release tooling. Team role labels represent planning components, not individually authenticated human staff.
