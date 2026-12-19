# Evidence integration

The starter accepts normalized snapshots from infrastructure that the operator is authorized to observe. Do not import raw logs, access keys, passwords, internal URLs, user information or credentials.

Example schema:

```json
{
  "asset": "demo-kubernetes",
  "kind": "kubernetes",
  "observed_at": "2026-12-19T12:00:00Z",
  "metrics": {
    "cpu_percent": 72,
    "memory_percent": 89,
    "unhealthy_workloads": 2
  }
}
```

Use the actual timezone-aware observation timestamp, not the example timestamp. Asset identifiers may contain letters, digits, dots, hyphens and underscores (1–63 characters); local is reserved.

| Source | Suggested normalized metrics |
|---|---|
| Existing system monitoring | cpu_percent, memory_percent, disk_percent, uptime_seconds |
| Cloud billing export | monthly_cost_usd, monthly_budget_usd |
| Existing orchestrator monitoring | unhealthy_workloads, cpu_percent, memory_percent |
| CI/CD reporting | failed_jobs, total_jobs |
| Approved Terraform plan review | planned_creates, planned_updates, planned_deletes |
| Database observability | replica_lag_seconds, backup_age_hours |

Supported kinds: linux, aws, azure, gcp, kubernetes, docker, proxmox, cicd, terraform, database. At least one metric is required. Percentage fields are bounded to 0–100 and counts must be nonnegative. Cost values should use the same time window and currency. Importing new evidence for an existing asset replaces its inventory snapshot only when it is not older than the stored observation.

The starter assumes the operator has verified source provenance. It does not prove the supplied evidence is correct. Use trusted monitoring systems, independent validation and appropriate service-specific thresholds.
