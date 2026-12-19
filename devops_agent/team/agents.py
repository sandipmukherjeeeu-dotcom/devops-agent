"""Role-specific planning and deterministic delivery evidence.

Only a self-contained, bundled feature is exercised automatically. Arbitrary
project code and model outputs are never executed by this application.
"""
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from . import demo_feature

def source_bytes():
    return Path(demo_feature.__file__).read_bytes()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def advisory(role, ticket):
    model = os.environ.get("DEVOPS_OLLAMA_MODEL", "").strip()
    if not model:
        return {"status":"unavailable","text":None}
    prompts = {
        "product_manager":"Summarize scope, acceptance criteria and unresolved requirements.",
        "developer":"Suggest an implementation approach and review concerns. No credentials, commands, or executable code.",
        "qa_engineer":"Suggest positive, negative, boundary and regression test cases; do not claim tests were executed.",
        "devops_engineer":"Suggest release readiness checks, safe rollback criteria and verification. Do not provide commands or deployment instructions."
    }
    payload = {"model":model,"stream":False,"options":{"temperature":0.2,"num_predict":220},
               "messages":[{"role":"system","content":prompts[role]+" Keep it concise. You are an advisory participant only."},
                           {"role":"user","content":json.dumps({k:ticket[k] for k in ("title","requirement","acceptance")})}]}
    try:
        request=Request("http://127.0.0.1:11434/api/chat",headers={"Content-Type":"application/json"},
                        data=json.dumps(payload).encode(),method="POST")
        with urlopen(request,timeout=15) as res:
            result=json.loads(res.read(65536))
        content=result["message"]["content"]
        return {"status":"generated","text":content[:1800]} if isinstance(content,str) else {"status":"unavailable","text":None}
    except (OSError,ValueError,KeyError,TypeError):
        return {"status":"unavailable","text":None}

def plan(ticket):
    agents = [
        {"role":"product_manager","deliverable":"Scope and acceptance criteria","items":[ticket["requirement"],*ticket["acceptance"]]},
        {"role":"developer","deliverable":"Implementation and review evidence","items":["Work against a defined requirement.","Review the implementation and link the exact commit.","Document the changes and their limitations."]},
        {"role":"qa_engineer","deliverable":"Test plan and regression evidence","items":["Validate each acceptance criterion.","Exercise positive, boundary and invalid input cases.","Record test outcomes against the same revision."]},
        {"role":"devops_engineer","deliverable":"Release readiness and rollback review","items":["Confirm the tested artifact identity.","Record release and rollback criteria.","Request independent approval; deployment is not part of this pipeline."]},
    ]
    if ticket["ai_advice"]:
        for agent in agents:
            agent["advisory"]=advisory(agent["role"],ticket)
    return agents

def development_demo():
    source=source_bytes()
    return {"source":"bundled order quote feature","sha256":digest(source),"change_summary":
            "Integer-cent subtotal, half-up discount rounding, bounded input validation.","evidence_origin":"bundled_source"}

def qa_demo(expected_digest):
    # Fixed, bundled local test cases; never evaluate submitted code.
    if digest(source_bytes()) != expected_digest:
        raise ValueError("demo source changed after development stage")
    f=demo_feature.order_quote
    cases=[
        ("standard order", (250,4,10), {"subtotal_cents":1000,"discount_cents":100,"total_cents":900}),
        ("zero discount", (100,2,0), {"subtotal_cents":200,"discount_cents":0,"total_cents":200}),
        ("full discount", (199,3,100), {"subtotal_cents":597,"discount_cents":597,"total_cents":0}),
        ("half cent rounding", (5,1,10), {"subtotal_cents":5,"discount_cents":1,"total_cents":4}),
        ("zero quantity", (300,0,15), {"subtotal_cents":0,"discount_cents":0,"total_cents":0}),
        ("negative price",(-1,1,0),ValueError),
        ("negative quantity",(100,-1,0),ValueError),
        ("discount beyond bounds",(100,1,101),ValueError),
        ("non integer",(100,True,0),ValueError),
        ("quantity limit",(100,10001,0),ValueError),
    ]
    results=[]
    for name,args,expected in cases:
        try:
            actual=f(*args)
            success=expected is not ValueError and actual==expected
        except ValueError:
            success=expected is ValueError
        except Exception:
            success=False
        results.append({"case":name,"passed":success})
    passed=sum(r["passed"] for r in results)
    return {"source_sha256":expected_digest,"tests":results,"passed":passed,"failed":len(results)-passed,
            "reviewed_acceptance":passed==len(results),"evidence_origin":"bundled_tests_executed_locally"}

def release_manifest(ticket):
    dev,qa=ticket["development"],ticket["qa"]
    if ticket["mode"]=="demo":
        if dev["sha256"]!=qa["source_sha256"] or dev["sha256"]!=digest(source_bytes()):
            raise ValueError("demo artifact differs from tested source")
        revision=dev["sha256"]
    else:
        if dev["commit"]!=qa["commit"]:
            raise ValueError("development and QA commits differ")
        revision=dev["commit"]
    if qa["failed"] or not qa["reviewed_acceptance"] or not qa["passed"]:
        raise ValueError("QA gate not satisfied")
    return {"revision":revision,"passed":qa["passed"],"failed":qa["failed"],
            "evidence_origin":qa["evidence_origin"],"release_state":"review_ready",
            "release_action":"No deployment performed"}
