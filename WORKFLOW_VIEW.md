# Visual delivery workflow

Install after the engineering team upgrade. If using the optional GitHub CI upgrade, install it first. The raw installer adds the workflow module, modifies the known team_app.py entry point and navigation, and backs up existing changed files.

Stop the running PyCharm application, apply the installer from your devops-agent-starter project, run the unittest suite, then Run main.py or team_main.py. Visit http://127.0.0.1:8080/workflow and connect using the same operator, viewer or approver role token.

Choose a work item from the list (create one via Delivery team if none exists). Use the workflow canvas to inspect Product Manager, Developer, QA, GitHub CI, release review, human approval and the failure/revision branch. Click nodes to reveal evidence and permitted actions. Operator users can execute the existing fixed demo planning and test actions from the canvas, and refresh CI evidence when the GitHub upgrade is present. Project code and external QA evidence, release notes and final approval continue to be recorded through the Delivery team page. GitHub Actions polling only exists if the optional GitHub CI upgrade was installed. This view refreshes application state every 15 seconds while connected.

Fit, zoom and drag the background to pan. No custom executable nodes, arbitrary commands or external deployment actions are provided. All access control and stage transitions remain enforced by the existing backend; the visual view does not make independent release decisions.

The UI is original and uses vanilla JavaScript plus Canvas connectors with accessible HTML node buttons. It needs no npm package or additional Python dependencies. The API/static tests and JavaScript syntax checks passed; a headless browser could not launch in the validation environment, so visual rendering and interactive browser behavior still need checking on your own Mac.
