"""Optional local LLM: a bounded narrative only, never callable tools."""
import json
import os
from urllib.request import Request, urlopen

def summarize(result: dict) -> str | None:
    model = os.environ.get("DEVOPS_OLLAMA_MODEL", "").strip()
    if not model:
        return None
    # No asset identifiers, raw logs, secrets, free-form user input or credentials.
    evidence = {key: result[key] for key in ("task", "kind", "status", "stale", "metrics", "missing_metrics", "findings")}
    payload = {"model": model, "stream":False, "options":{"temperature":0.2, "num_predict":250},
        "messages":[{"role":"system","content":"You summarize DevOps health observations for a human reviewer. Do not provide commands or invent facts, and do not claim root cause. Explain uncertainty, symptoms and priorities in at most 100 words."},
        {"role":"user","content":json.dumps(evidence)}]}
    request = Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urlopen(request, timeout=20) as response:
            reply = json.loads(response.read(65536))
        content = reply["message"]["content"]
        return content[:1800] if isinstance(content, str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
