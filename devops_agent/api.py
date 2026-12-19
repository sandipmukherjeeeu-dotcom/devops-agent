import asyncio
from contextlib import asynccontextmanager, suppress
import hmac
import os
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from . import __version__
from .advisor import summarize
from .collectors import local_snapshot
from .engine import analyze, route_question, review_plan
from .models import Snapshot, RunRequest, AskRequest, PlanRequest, Decision, Task
from .store import Store

ROLES = ("viewer", "operator", "approver")
bearer = HTTPBearer(auto_error=False)
STATIC = Path(__file__).parent / "static"

def load_tokens():
    tokens = {role:os.environ.get("DEVOPS_"+role.upper()+"_TOKEN","") for role in ROLES}
    if any(len(t)<32 for t in tokens.values()) or len(set(tokens.values())) != len(tokens):
        raise RuntimeError("Configure three distinct tokens of at least 32 characters.")
    return tokens

def create_app(store=None, tokens=None, interval=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = store or Store(os.getenv("DEVOPS_DB_PATH","./data/devops.sqlite3"))
        app.state.tokens = tokens if tokens is not None else load_tokens()
        delay = interval if interval is not None else int(os.getenv("DEVOPS_HEALTH_INTERVAL","0"))
        if delay != 0 and delay < 60:
            raise RuntimeError("DEVOPS_HEALTH_INTERVAL must be 0 or at least 60 seconds.")
        async def scheduler():
            while True:
                try:
                    await asyncio.to_thread(perform, app.state.store, RunRequest(task=Task.health), "scheduler")
                except Exception:
                    # Do not include operator data or credentials in logs.
                    import logging
                    logging.getLogger(__name__).exception("Scheduled health check failed")
                await asyncio.sleep(delay)
        task = asyncio.create_task(scheduler()) if delay else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(title="DevOps Agent", version=__version__, lifespan=lifespan)
    def role(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if credentials:
            for role_name, token in request.app.state.tokens.items():
                if hmac.compare_digest(credentials.credentials.encode(), token.encode()):
                    return role_name
        raise HTTPException(401,"Valid bearer token required",headers={"WWW-Authenticate":"Bearer"})
    def require(*roles):
        def check(current=Depends(role)):
            if current not in roles:
                raise HTTPException(403,"Role not permitted")
            return current
        return check
    def db(request:Request):
        return request.app.state.store

    @app.middleware("http")
    async def headers(request, call_next):
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["Cache-Control"]="no-store"
        if not request.url.path.startswith("/docs") and request.url.path != "/redoc":
            response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        return response

    @app.get("/health")
    def health():
        return {"status":"ok","version":__version__}

    @app.get("/api/v1/me")
    def me(current=Depends(role)):
        return {"role":current}
    @app.get("/api/v1/assets")
    def assets(database=Depends(db),current=Depends(role)):
        return database.assets()
    @app.post("/api/v1/snapshots", status_code=201)
    def ingest(snapshot: Snapshot, database=Depends(db),current=Depends(require("operator"))):
        if snapshot.asset == "local":
            raise HTTPException(422,"local is reserved for the runtime collector")
        try:
            database.save_snapshot(snapshot,current)
        except ValueError as e:
            raise HTTPException(409,str(e)) from None
        return {"asset":snapshot.asset,"status":"saved"}
    @app.post("/api/v1/runs",status_code=201)
    def run(body: RunRequest, database=Depends(db),current=Depends(require("operator"))):
        return perform(database,body,current)
    @app.post("/api/v1/ask",status_code=201)
    def ask(body:AskRequest,database=Depends(db),current=Depends(require("operator"))):
        task=route_question(body.question)
        if task is None:
            raise HTTPException(422,"Choose a read-only task: health, workloads, pipeline, change review, database, cost, or overview.")
        return perform(database,RunRequest(task=task,asset=body.asset,ai_summary=body.ai_summary),current)
    @app.get("/api/v1/runs")
    def runs(database=Depends(db),current=Depends(role)):
        return database.runs()
    @app.post("/api/v1/plans",status_code=201)
    def propose(body:PlanRequest,database=Depends(db),current=Depends(require("operator"))):
        result=database.run(body.run_id)
        if result is None:
            raise HTTPException(404,"Run not found")
        try:
            plan=review_plan(result,body.finding_code)
        except ValueError as e:
            raise HTTPException(422,str(e)) from None
        return database.save_plan(body.run_id,plan,current)
    @app.get("/api/v1/plans")
    def plans(database=Depends(db),current=Depends(role)):
        return database.plans()
    @app.post("/api/v1/plans/{plan_id}/decision")
    def decide(plan_id:str,body:Decision,database=Depends(db),current=Depends(require("approver"))):
        try:
            return database.decide(plan_id,body.approve,body.note,current)
        except ValueError as e:
            raise HTTPException(409,str(e)) from None
    @app.get("/api/v1/audit")
    def audit(database=Depends(db),current=Depends(role)):
        return database.events()
    @app.get("/",include_in_schema=False)
    def index():
        return FileResponse(STATIC/"index.html")
    app.mount("/static",StaticFiles(directory=STATIC),name="static")
    return app

def perform(store,request,actor):
    if request.asset=="local":
        snapshot=local_snapshot()
        store.save_snapshot(snapshot,actor)
    else:
        snapshot=store.snapshot(request.asset)
        if snapshot is None:
            raise HTTPException(404,"No snapshot found for this asset")
    result=analyze(snapshot,request.task)
    if request.ai_summary:
        result["ai_summary"]=summarize(result)
        result["ai_status"]="generated" if result["ai_summary"] else "unavailable"
    else:
        result["ai_status"]="disabled"
    return store.save_run(result,actor)

app=create_app()
