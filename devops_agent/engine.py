from datetime import datetime, timezone
from .models import Task, Snapshot

TASK_METRICS = {
    Task.health: {"cpu_percent", "memory_percent", "disk_percent", "uptime_seconds"},
    Task.workloads: {"unhealthy_workloads"},
    Task.pipeline: {"failed_jobs", "total_jobs"},
    Task.change_review: {"planned_creates", "planned_updates", "planned_deletes"},
    Task.database: {"replica_lag_seconds", "backup_age_hours"},
    Task.cost: {"monthly_cost_usd", "monthly_budget_usd"},
}
RULES = (
    ("cpu_percent", 80, 95, "percent", "Sustained CPU pressure may affect service latency.", "Review utilization trends and workload demand before considering capacity changes."),
    ("memory_percent", 80, 95, "percent", "Memory pressure may lead to degraded performance.", "Review memory trends and application resource requests; validate available headroom."),
    ("disk_percent", 80, 95, "percent", "Reduced disk headroom may affect writes and availability.", "Review storage growth, retention policies and capacity; validate backups before cleanup."),
    ("unhealthy_workloads", 1, 5, "count", "One or more workloads are reported unhealthy.", "Review deployment history, workload health conditions and service-level impact."),
    ("failed_jobs", 1, 5, "count", "Pipeline failures were reported.", "Review the failed stage, recent approved changes, and the CI provider's sanitized summaries."),
    ("planned_deletes", 1, 5, "count", "An infrastructure plan contains proposed deletions.", "Review the approved infrastructure diff, dependencies, backups and rollback readiness before any apply."),
    ("replica_lag_seconds", 30, 300, "seconds", "Replication lag exceeds the starter threshold.", "Review replication health, write pressure and database observability with the database owner."),
    ("backup_age_hours", 24, 72, "hours", "The last reported backup is older than the starter threshold.", "Confirm the backup policy, recent backup outcomes and a tested recovery procedure."),
)
ALL_METRICS = set().union(*TASK_METRICS.values())
def route_question(question: str) -> Task | None:
    q = question.lower()
    # Only recognizes diagnostic topics; no free-form external tool or command execution.
    if any(w in q for w in ("delete", "restart", "execute", "run command", "shell", "ssh", "exploit", "scan", "attack", "password", "secret", "apply", "deploy", "bypass")):
        return None
    for task, keys in (
        (Task.cost, ("cost", "budget", "spend")),
        (Task.change_review, ("terraform", "change review", "plan")),
        (Task.database, ("database", "backup", "replica", "postgres")),
        (Task.pipeline, ("pipeline", "jenkins", "ci/cd", "github actions")),
        (Task.workloads, ("workload", "pod", "container", "kubernetes")),
        (Task.health, ("cpu", "memory", "disk", "linux", "uptime", "health", "resource")),
        (Task.overview, ("overview", "status", "summary", "incident", "diagnose", "report")),
    ):
        if any(key in q for key in keys):
            return task
    return None

def analyze(snapshot: Snapshot, task: Task, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    raw = snapshot.metrics.model_dump(exclude_none=True)
    expected = ALL_METRICS if task == Task.overview else TASK_METRICS[task]
    data = {k: v for k, v in raw.items() if k in expected}
    findings = []
    for code, warn, critical, unit, detail, next_step in RULES:
        v = data.get(code)
        if v is not None and v >= warn:
            findings.append({"code": code, "severity": "critical" if v >= critical else "warning", "value": v,
                             "unit": unit, "detail": detail, "recommended_review": next_step})
    cost, budget = data.get("monthly_cost_usd"), data.get("monthly_budget_usd")
    if cost is not None and budget is not None and budget > 0 and cost >= budget:
        findings.append({"code":"budget_exceeded", "severity":"warning", "value":round(cost / budget * 100, 1),
                         "unit":"percent of budget", "detail":"Reported monthly cost meets or exceeds budget.",
                         "recommended_review":"Review approved billing dashboards and service usage with the cost owner."})
    age = max(0, (now - snapshot.observed_at).total_seconds())
    stale = age > 3600
    status = "insufficient_evidence" if not data else "critical" if any(f["severity"] == "critical" for f in findings) else "warning" if findings else "no_threshold_breach"
    return {"asset": snapshot.asset, "kind": snapshot.kind.value, "task": task.value,
            "observed_at": snapshot.observed_at.isoformat(), "age_seconds": round(age), "stale": stale,
            "status": status, "metrics":data, "missing_metrics":sorted(expected - data.keys()),
            "findings":findings, "confidence":"limited" if stale or not data else "snapshot_only",
            "limitations":["One observation is not proof of root cause or sustained conditions.",
                          "Thresholds are starter heuristics; adapt them to your SLOs and workloads.",
                          "Stale, absent or imported evidence requires independent validation."]}

def review_plan(result: dict, code: str) -> dict:
    finding = next((f for f in result["findings"] if f["code"] == code), None)
    if finding is None:
        raise ValueError("finding is not present in this run")
    return {"asset":result["asset"], "finding":finding, "scope":"review_only",
            "steps":[finding["recommended_review"], "Confirm current evidence and business impact with the service owner.",
                     "Document an approved change, rollback strategy and verification checklist in your existing change system."],
            "verification":["Obtain a fresh health snapshot.", "Compare relevant symptoms and service SLOs.", "Record the outcome in the existing change system."],
            "execution":"Manual only. Approval does not execute commands or modify infrastructure."}
