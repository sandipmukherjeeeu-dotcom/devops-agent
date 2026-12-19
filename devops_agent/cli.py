import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def main():
    p=argparse.ArgumentParser(description="DevOps Agent CLI")
    sub=p.add_subparsers(dest="cmd",required=True)
    init=sub.add_parser("init-env",help="Create local credentials without overwriting an existing file")
    init.add_argument("--file",default=".env")
    sub.add_parser("health",help="Check local API availability")
    r=sub.add_parser("run",help="Run a read-only diagnostic")
    r.add_argument("--task",choices=["health","workloads","pipeline","change_review","database","cost","overview"],default="overview")
    r.add_argument("--asset",default="local")
    r.add_argument("--ai-summary",action="store_true")
    q=sub.add_parser("ask",help="Route a diagnostic question")
    q.add_argument("question")
    q.add_argument("--asset",default="local")
    imp=sub.add_parser("import-snapshot",help="Import a normalized evidence file")
    imp.add_argument("file")
    for cmd in ("runs","assets","plans","audit"):
        sub.add_parser(cmd)
    args=p.parse_args()
    if args.cmd=="init-env":
        path=Path(args.file)
        try:
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        except FileExistsError:
            p.error("File already exists; refusing to overwrite")
        with os.fdopen(fd,"w") as f:
            for role in ("VIEWER","OPERATOR","APPROVER"):
                f.write(f"DEVOPS_{role}_TOKEN={secrets.token_urlsafe(40)}\n")
            f.write("DEVOPS_DB_PATH=./data/devops.sqlite3\nDEVOPS_HEALTH_INTERVAL=0\nDEVOPS_OLLAMA_MODEL=\n")
        print(f"Created {path} with mode 0600. Keep it private.")
        return
    token=os.getenv("DEVOPS_TOKEN",os.getenv("DEVOPS_OPERATOR_TOKEN",""))
    path="/health" if args.cmd=="health" else "/api/v1/"+args.cmd
    payload=None
    if args.cmd=="run":
        path="/api/v1/runs"
        payload={"task":args.task,"asset":args.asset,"ai_summary":args.ai_summary}
    elif args.cmd=="ask":
        payload={"question":args.question,"asset":args.asset}
    elif args.cmd=="import-snapshot":
        path="/api/v1/snapshots"
        payload=json.loads(Path(args.file).read_text())
    request=Request("http://127.0.0.1:8080"+path,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                    data=json.dumps(payload).encode() if payload is not None else None)
    try:
        with urlopen(request,timeout=35) as response:
            print(json.dumps(json.load(response),indent=2))
    except HTTPError as err:
        print(f"HTTP {err.code}: {err.read(4096).decode(errors='replace')}",file=sys.stderr)
        sys.exit(1)
    except OSError as err:
        print(f"API unavailable: {err}",file=sys.stderr)
        sys.exit(1)

if __name__=="__main__":
    main()
