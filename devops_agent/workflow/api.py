from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC=Path(__file__).parent/"static"

def install_workflow(app):
    @app.get("/workflow",include_in_schema=False)
    def workflow_console():
        return FileResponse(STATIC/"index.html")
    app.mount("/workflow-assets",StaticFiles(directory=STATIC),name="workflow-assets")
    return app
