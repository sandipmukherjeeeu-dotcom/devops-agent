import hmac
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from .models import Ticket, Development, QA, Release, Decision
from .store import TeamStore
from .github_ci import configuration, refresh as refresh_ci, gate as ci_gate
from .agents import plan, development_demo, qa_demo, release_manifest, source_bytes

bearer=HTTPBearer(auto_error=False)
STATIC=Path(__file__).parent/"static"
DEMO={"title":"Order pricing with discounts","requirement":"Calculate subtotal, rounded discount and total in integer cents.",
      "acceptance":["Correct subtotal and discount for valid quantities.","Half-up rounding for fractional cents.",
                    "Reject invalid types, negative values and out-of-bounds values."],
      "mode":"demo"}

def install_team(app,store=None):
    router=APIRouter(prefix="/api/v1/team",tags=["Delivery Team"])
    def db(request:Request):
        if store is not None:
            return store
        # Shared SQLite file, separate tables. Only the team engine writes delivery records.
        return TeamStore(request.app.state.store.path)

    def actor(request:Request,credentials:HTTPAuthorizationCredentials|None=Depends(bearer)):
        if credentials:
            for role,token in request.app.state.tokens.items():
                if hmac.compare_digest(credentials.credentials.encode(),token.encode()):
                    return role
        raise HTTPException(401,"Valid bearer token required")
    def require(role):
        def check(current=Depends(actor)):
            if current!=role:
                raise HTTPException(403,"This role cannot perform the requested transition")
            return current
        return check
    def get(database,id):
        ticket=database.get(id)
        if ticket is None: raise HTTPException(404,"Ticket not found")
        return ticket
    def check(ticket,*states):
        if ticket["state"] not in states: raise HTTPException(409,"Ticket not at required stage")
    def change(database,ticket,state,role,**updates):
        try:return database.advance(ticket,state,role,updates)
        except ValueError as e:raise HTTPException(409,str(e)) from None

    @router.get("/tickets")
    def list_tickets(database=Depends(db),current=Depends(actor)):
        return database.list()
    @router.post("/tickets",status_code=201)
    def create(body:Ticket,database=Depends(db),current=Depends(require("operator"))):
        payload=body.model_dump()
        if body.mode=="demo":
            payload.update(DEMO)
            payload["require_ci"]=False
        elif body.require_ci:
            try:
                if configuration() is None: raise ValueError("Configure DEVOPS_GITHUB_REPOSITORY first")
            except ValueError as e: raise HTTPException(422,str(e)) from None
        return database.create(payload,current)
    @router.get("/tickets/{id}")
    def ticket(id:str,database=Depends(db),current=Depends(actor)):
        return get(database,id)
    @router.get("/tickets/{id}/events")
    def events(id:str,database=Depends(db),current=Depends(actor)):
        get(database,id)
        return database.events(id)
    @router.post("/tickets/{id}/plan")
    def planning(id:str,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"requested")
        return change(database,t,"planned",current,role_handoffs=plan(t))
    @router.post("/tickets/{id}/demo-develop")
    def demo_dev(id:str,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"planned")
        if t["mode"]!="demo":raise HTTPException(409,"Only the bundled demo supports automatic development")
        return change(database,t,"developed",current,development=development_demo())
    @router.post("/tickets/{id}/develop")
    def develop(id:str,body:Development,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"planned","qa_failed","developed","qa_passed","release_ready")
        if t["mode"]!="project":raise HTTPException(409,"Use the demo development stage")
        if t["state"]=="qa_failed" and body.commit==t["development"]["commit"]:
            raise HTTPException(409,"Record a new reviewed revision after failed QA")
        return change(database,t,"developed",current,development=body.model_dump()|{"evidence_origin":"operator_attestation"},qa=None,release=None,ci=None,decision=None)
    @router.post("/tickets/{id}/demo-qa")
    def demo_test(id:str,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"developed")
        if t["mode"]!="demo":raise HTTPException(409,"Only the bundled demo supports automatic QA")
        try: report=qa_demo(t["development"]["sha256"])
        except ValueError as e:raise HTTPException(409,str(e)) from None
        return change(database,t,"qa_passed" if not report["failed"] else "qa_failed",current,qa=report)
    @router.post("/tickets/{id}/qa")
    def test(id:str,body:QA,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"developed")
        if t["mode"]!="project":raise HTTPException(409,"Use demo QA")
        if body.commit!=t["development"]["commit"]:raise HTTPException(409,"QA must match the recorded development commit")
        passed=body.failed==0 and body.passed>0 and body.reviewed_acceptance
        return change(database,t,"qa_passed" if passed else "qa_failed",current,qa=body.model_dump()|{"evidence_origin":"operator_attestation_not_independently_verified"})
    @router.post("/tickets/{id}/refresh-ci")
    def sync_ci(id:str,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"developed","qa_passed","qa_failed","release_ready")
        try: return refresh_ci(database,t)
        except ValueError as e: raise HTTPException(409,str(e)) from None
    @router.post("/tickets/{id}/release")
    def release(id:str,body:Release,database=Depends(db),current=Depends(require("operator"))):
        t=get(database,id);check(t,"qa_passed")
        try:
            if t.get("require_ci"): t=refresh_ci(database,t)
            ci_gate(t)
            manifest=release_manifest(t)
            if t.get("require_ci"): manifest["verified_github_ci"]=t["ci"]
        except ValueError as e:raise HTTPException(409,str(e)) from None
        return change(database,t,"release_ready",current,release=manifest|body.model_dump())
    @router.post("/tickets/{id}/decision")
    def decide(id:str,body:Decision,database=Depends(db),current=Depends(require("approver"))):
        t=get(database,id);check(t,"release_ready")
        if body.approve:
            try:
                if t.get("require_ci"): t=refresh_ci(database,t)
                ci_gate(t)
                if t.get("require_ci"):
                    previous=t["release"]["verified_github_ci"]
                    current_ci=t["ci"]
                    if (previous["run_id"],previous["run_attempt"])!=(current_ci["run_id"],current_ci["run_attempt"]):
                        raise ValueError("CI run changed; submit a fresh development and release review")
            except (ValueError,KeyError) as e: raise HTTPException(409,"Release CI gate not satisfied: "+str(e)) from None
        return change(database,t,"approved_for_manual_release" if body.approve else "rejected",current,decision=body.model_dump()|{"actor":current})
    @router.get("/tickets/{id}/demo-source")
    def demo_source(id:str,database=Depends(db),current=Depends(actor)):
        t=get(database,id)
        if t["mode"]!="demo" or not t.get("development"):raise HTTPException(404,"Demo source not available")
        from .agents import digest
        raw=source_bytes()
        if digest(raw)!=t["development"]["sha256"]:raise HTTPException(409,"Current source differs from recorded revision")
        return Response(raw,media_type="text/plain",headers={"Content-Disposition":'attachment; filename="order_quote.py"'})

    @app.get("/team",include_in_schema=False)
    def team_console():
        return FileResponse(STATIC/"index.html")
    app.mount("/team-assets",StaticFiles(directory=STATIC),name="team-assets")
    app.include_router(router)
    return app
