"""Open this file in PyCharm and click Run."""
import os
import sys
import subprocess
from pathlib import Path
import uvicorn

ROOT=Path(__file__).resolve().parent
if __name__=="__main__":
    os.chdir(ROOT)
    env=ROOT/".env"
    if not env.exists():
        subprocess.run([sys.executable,"-m","devops_agent.cli","init-env"],check=True)
    for line in env.read_text().splitlines():
        line=line.strip()
        if line.startswith("DEVOPS_") and "=" in line:
            k,v=line.split("=",1)
            os.environ.setdefault(k.strip(),v.strip())
    uvicorn.run("devops_agent.team_app:app",host="127.0.0.1",port=8080,reload=True)
