"""Combined infrastructure and delivery-team API."""
from .api import create_app
from .team.api import install_team
app=install_team(create_app())
