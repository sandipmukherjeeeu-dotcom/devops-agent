# Architecture

```text
Dashboard / CLI
       |
Authenticated FastAPI API
       |
Role checks and schema validation
       |
Deterministic task router
       |
Local collector OR imported numerical evidence
       |
Diagnostic rules and evidence status
       |                      |
SQLite runs / audit      Optional local LLM summary
       |
Manual review proposal -> independent approve/reject
       |
Human-maintained change management (outside this service)
```

The service uses a synchronous request-scoped assessment. An optional in-process scheduler runs local health only. Repeated observations persist as distinct assessment records; the asset inventory retains the most recent accepted snapshot per asset. Clock-aware timestamp validation rejects older evidence and excessively future timestamps. Evidence older than one hour is marked stale; appropriate freshness policies for monthly billing and backup telemetry may differ.

API endpoints:

| Method/path | Access |
|---|---|
| GET /health | Liveness only, no sensitive data |
| GET /api/v1/me | Any authenticated role |
| GET /api/v1/assets | Any role |
| POST /api/v1/snapshots | Operator |
| POST /api/v1/runs | Operator |
| POST /api/v1/ask | Operator |
| GET /api/v1/runs | Any role |
| POST /api/v1/plans | Operator |
| GET /api/v1/plans | Any role |
| POST /api/v1/plans/{id}/decision | Approver |
| GET /api/v1/audit | Any role |

The API accepts only typed numerical evidence and task choices. The routing endpoint maps recognized natural-language diagnostic topics to fixed assessments; it cannot invoke arbitrary tools. The optional local model is separated from the authorization path.

The initial policy is deliberately read-only. A review plan can be generated only from an actual stored finding. A single atomic database update records a pending plan's decision and event. The audit actor is the token's role, not a personally identifiable account.

## Production roadmap

1. Replace static role credentials with organization SSO and scoped per-person authorization.
2. Establish a trusted telemetry pipeline with provenance metadata, timestamps and per-metric freshness policies.
3. Add SLO-based configurable rules, incident correlation, retention and reporting.
4. Add a durable job queue, concurrency controls, per-tenant isolation and database migrations.
5. Externalize audit events and metrics, configure encryption and verified backups.
6. Validate new integration adapters in isolated environments and use least-privilege read-only roles.
7. Keep actual production changes within existing approved deployment and change-management systems.
