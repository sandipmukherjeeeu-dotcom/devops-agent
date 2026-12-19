"""Read-only CI evidence from one operator-configured GitHub repository."""
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
WORKFLOW = re.compile(r"^(?:[0-9]+|[A-Za-z0-9_.-]+\.ya?ml)$")
SHA = re.compile(r"^[0-9a-f]{40}$")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

@dataclass(frozen=True)
class Config:
    repo: str
    workflow: str = "ci.yml"
    branch: str = "main"
    token: str = ""

def configuration():
    repo=os.getenv("DEVOPS_GITHUB_REPOSITORY","").strip()
    if not repo:
        return None
    workflow=os.getenv("DEVOPS_GITHUB_WORKFLOW","ci.yml").strip()
    branch=os.getenv("DEVOPS_GITHUB_BRANCH","main").strip()
    if not REPO.fullmatch(repo) or any(p in (".","..") for p in repo.split("/")):
        raise ValueError("Invalid configured GitHub repository")
    if not WORKFLOW.fullmatch(workflow) or not branch or len(branch)>200:
        raise ValueError("Invalid configured workflow or branch")
    return Config(repo,workflow,branch,os.getenv("DEVOPS_GITHUB_TOKEN","").strip())

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def normalized(config,commit,state,**extra):
    return {"state":state,"repo":config.repo,"workflow":config.workflow,"branch":config.branch,
            "commit":commit,"checked_at":timestamp(),"source":"github_actions_read_api",**extra}

def retrieve(config,commit):
    if not SHA.fullmatch(commit):
        raise ValueError("Invalid commit SHA")
    query=urlencode({"head_sha":commit,"event":"push","branch":config.branch,"per_page":20})
    endpoint="https://api.github.com/repos/"+config.repo+"/actions/workflows/"+quote(config.workflow,safe="")+"/runs?"+query
    headers={"Accept":"application/vnd.github+json","User-Agent":"DevOps-Delivery-Agent/0.2","X-GitHub-Api-Version":"2022-11-28"}
    if config.token:
        headers["Authorization"]="Bearer "+config.token
    request=Request(endpoint,headers=headers,method="GET")
    try:
        with build_opener(NoRedirect()).open(request,timeout=10) as response:
            raw=response.read(1048577)
            if len(raw)>1048576:
                raise ValueError("API response too large")
            payload=json.loads(raw)
    except HTTPError as exc:
        return normalized(config,commit,"unavailable",reason=f"GitHub HTTP {exc.code}")
    except (OSError,ValueError,TypeError):
        return normalized(config,commit,"unavailable",reason="GitHub response unavailable")
    return evaluate(config,commit,payload)

def evaluate(config,commit,payload):
    # The authenticated (or public) GitHub API is queried directly. No external place
    # or untrusted user-provided URL is ever fetched.
    if not isinstance(payload,dict) or not isinstance(payload.get("workflow_runs"),list):
        return normalized(config,commit,"unavailable",reason="Unexpected provider response")
    def full_name(value):
        return value.get("full_name","") if isinstance(value,dict) else ""
    candidates=[]
    for run in payload["workflow_runs"]:
        if not isinstance(run,dict):continue
        if (run.get("head_sha")!=commit or run.get("event")!="push" or run.get("head_branch")!=config.branch
            or str(full_name(run.get("repository"))).lower()!=config.repo.lower()
            or str(full_name(run.get("head_repository"))).lower()!=config.repo.lower()
            or type(run.get("id")) is not int or type(run.get("run_number")) is not int
            or run["id"]<1 or run["run_number"]<1):
            continue
        # Workflow file path is checked when configured by name.
        if not config.workflow.isdigit() and str(run.get("path","")).split("@",1)[0]!=".github/workflows/"+config.workflow:
            continue
        if config.workflow.isdigit() and str(run.get("workflow_id"))!=config.workflow:
            continue
        candidates.append(run)
    if not candidates:
        return normalized(config,commit,"pending",reason="No matching push workflow found")
    def order(r):
        a=r.get("run_attempt")
        return (r["run_number"],a if type(a) is int else 0,r["id"])
    latest=max(candidates,key=order)
    status=latest.get("status")
    conclusion=latest.get("conclusion")
    state="pending" if status!="completed" else "success" if conclusion=="success" else "failure"
    return normalized(config,commit,state,run_id=latest["id"],run_number=latest["run_number"],
                      run_attempt=order(latest)[1],provider_conclusion=conclusion if conclusion in
                      ("success","failure","cancelled","timed_out","action_required","neutral","skipped","stale","startup_failure") else None,
                      run_url="https://github.com/"+config.repo+"/actions/runs/"+str(latest["id"]))

def applicable(ticket):
    return ticket.get("mode")=="project" and ticket.get("require_ci") is True and bool((ticket.get("development") or {}).get("commit"))

def refresh(database,ticket,config=None):
    if not applicable(ticket):
        raise ValueError("Only linked project tickets with a recorded commit can verify CI")
    config=config if config is not None else configuration()
    if config is None:
        raise ValueError("Set DEVOPS_GITHUB_REPOSITORY before verifying CI")
    evidence=retrieve(config,ticket["development"]["commit"])
    old=ticket.get("ci")
    # Avoid repeated audit rows for identical recent observations.
    if old and {k:v for k,v in old.items() if k!="checked_at"}=={k:v for k,v in evidence.items() if k!="checked_at"}:
        try:
            if datetime.now(timezone.utc)-datetime.fromisoformat(old["checked_at"])<timedelta(minutes=3):
                return ticket
        except (ValueError,TypeError,KeyError):
            pass
    return database.advance(ticket,ticket["state"],"github_ci",{"ci":evidence})

def gate(ticket,config=None):
    if not ticket.get("require_ci"):
        return
    config=config if config is not None else configuration()
    evidence=ticket.get("ci") or {}
    dev=ticket.get("development") or {}
    if not config or (evidence.get("state"),evidence.get("repo"),evidence.get("workflow"),evidence.get("branch"),evidence.get("commit"))!=("success",config.repo,config.workflow,config.branch,dev.get("commit")):
        raise ValueError("GitHub CI has not passed for the exact configured workflow and revision")
    try:
        age=datetime.now(timezone.utc)-datetime.fromisoformat(evidence["checked_at"])
        if not timedelta(0)<=age<=timedelta(minutes=10):
            raise ValueError("GitHub CI observation is stale; refresh evidence")
    except (KeyError,TypeError):
        raise ValueError("GitHub CI observation has no valid timestamp")
