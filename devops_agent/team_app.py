from .workflow.api import install_workflow
"""Combined infrastructure and delivery-team API."""
from .api import create_app
from .team.api import install_team
from .team.ci_scheduler import install_ci_scheduler
app=install_workflow(install_ci_scheduler(install_team(create_app())))
