# DevOps Agent

**Evidence-driven infrastructure operations, with human governance.**

A working DevOps assistant for a controlled Linux runtime and evidence imported from an organization's existing monitoring and change-management systems. The v0.1 starter includes an API, browser console, command-line client, deterministic diagnostics, optional local AI narratives, scheduled checks, persistent evidence, review proposals and an audit trail.

## Capabilities

| Domain | What the starter actually does |
|---|---|
| Linux | Samples local CPU, memory, filesystem use and uptime through psutil |
| AWS, Azure, GCP | Reviews normalized snapshots supplied by authorized operators; compares reported costs and budgets |
| Kubernetes, Docker, Proxmox | Analyzes supplied workload counts and resource metrics |
| CI/CD | Analyzes supplied failed/total pipeline jobs |
| Terraform | Reviews supplied counts of additions, changes and deletions |
| Database | Reviews supplied replication lag and backup age |
| Incident response | Records evidence, severity, uncertainties and manual review recommendations |
| AI | Optional Ollama narrative over structured findings; no execution permissions |
| Governance | Separate operator/approver tokens, single-decision approval records and audit trail |
| Delivery | FastAPI, CLI, web console, SQLite, Docker Compose and GitHub Actions |

This is an extensible starter, not a fully managed production service. Cloud systems are **not** contacted automatically. This agent does not provision, SSH, run arbitrary commands, troubleshoot by exploitation, deploy or apply infrastructure changes. Approvals authorize human review only; they never trigger infrastructure changes.

## 1. Start on Ubuntu (Docker recommended)

Requirements: Python 3.11+ for token generation, Git, Docker Engine and Docker Compose v2.

Run in the repository directory:

```bash
python3 -m devops_agent.cli init-env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/health
```

The init command creates three independent, random bearer tokens in `.env` (mode 0600). It refuses to overwrite an existing file. The file is ignored by Git. The container runs as a non-root user, drops Linux capabilities, has a read-only root filesystem and persists its database in a named volume. Its published port is bound to loopback.

Local console: http://127.0.0.1:8080
API docs: http://127.0.0.1:8080/docs

On a remote Ubuntu machine, use an authenticated SSH tunnel from your workstation if you already have legitimate SSH access:

```bash
ssh -N -L 8080:127.0.0.1:8080 your-admin-user@your-server
```

Then open the console from your workstation. Retrieve the applicable token securely from the Ubuntu `.env` file. Do not send tokens in chat, commit them or expose the plain HTTP console to the internet.

## 2. Native Python installation (optional)

Run from a dedicated non-root account on the Ubuntu server:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
devops-agent init-env
set -a
source .env
set +a
uvicorn devops_agent.api:app --host 127.0.0.1 --port 8080
```

Do not repeat init-env if .env already exists. In a second authenticated terminal, activate the virtual environment and source the same local environment file to use the CLI.

## 3. Run an assessment

Sign in to the web console with the operator token and choose an asset and task. When a question is entered, it takes precedence over the dropdown and maps to one of the permitted diagnostic topics.

CLI examples (the CLI also works from the source directory with `python3 -m devops_agent.cli`):

```bash
set -a
source .env
set +a
python3 -m devops_agent.cli health
python3 -m devops_agent.cli run --task health
python3 -m devops_agent.cli ask "How is memory utilization?"
python3 -m devops_agent.cli runs
```

Use the `DEVOPS_TOKEN` environment variable to select a different role for the CLI; otherwise it uses DEVOPS_OPERATOR_TOKEN. Never embed a token in a committed script or command history.

## 4. Import evidence (optional)

For a clearly labeled synthetic demonstration:

```bash
python3 examples/demo_snapshot.py > /tmp/devops-demo.json
python3 -m devops_agent.cli import-snapshot /tmp/devops-demo.json
python3 -m devops_agent.cli run --asset demo-kubernetes --task workloads
```

Example generators contain fictitious metrics. They do not connect to real systems. For real data, export normalized metrics from your existing authorized observability pipelines and use the snapshot endpoint or CLI. See [integration contract](docs/integrations.md).

The reserved asset named local is sampled by the runtime itself. In Docker, psutil may report container filesystem or host-visible values rather than workload-specific cgroup metrics. It does not monitor other machines or containers.

## 5. Review workflow

1. An operator runs an evidence assessment.
2. For an observed finding, the operator selects **Propose review**.
3. An independent reviewer connects with the approver token and records an approval or rejection with a note.
4. The service owner performs any separately authorized action using the organization's change-management procedures.
5. Take another snapshot, compare evidence and document the results.

The approval route changes only a review record. Duplicate approval decisions are rejected. Role tokens are service-level credentials, not individual user accounts; a real deployment needs identity-provider-backed per-person authentication for stronger separation of duties.

## 6. Optional local AI summary

The deterministic engine works without an LLM. If Ollama is already installed on the same machine and a supported model is available locally, set `DEVOPS_OLLAMA_MODEL` to its installed model name when launching the **native** Python service. Then select the AI summary option or use `--ai-summary`.

The optional advisor sends only fixed-schema numerical evidence and findings to the loopback Ollama endpoint, not raw logs, tokens, asset names or free-form prompts. Output is unverified text, not commands or actions. The endpoint has a 20-second timeout and the core assessment remains available when inference fails.

With the provided container deployment, the container's loopback is isolated from host Ollama; leave this option disabled unless deploying an appropriately isolated model inside the same network namespace. No host networking is enabled by default.

## 7. Scheduled checks

Set `DEVOPS_HEALTH_INTERVAL=300` in .env and restart the service to sample the local runtime every five minutes. Zero disables scheduling. Use one process/worker: a multi-worker deployment would run duplicate schedules. Imported asset evidence does not auto-refresh.

## 8. Automated tests

```bash
python -m pip install -e '.[test]'
python -m unittest discover -s tests -v
```

Tests validate metric schemas, stale/missing evidence, role access, local monitoring, audit events, durable review decisions, replay rejection and dashboard serving. CI runs the suite on Python 3.11–3.13. Local verification was on Python 3.12; the CI matrix itself has not been executed on GitHub.

## 9. Deployment boundaries

- Keep the API on loopback or behind private, authenticated, TLS-protected infrastructure.
- Store tokens in a secret manager in real environments; use separate per-person identity and authorization.
- SQLite is appropriate for a single-node prototype, not HA. Back up the database and restrict filesystem access.
- Audit rows are append-only through the API but privileged database users can alter them; export to a suitably protected audit system for production.
- Findings are threshold-based observations, not verified incident root causes. Thresholds are starter heuristics and stale data is explicitly marked. Missing data is never interpreted as proof of health.
- No direct cloud credentials or privileged orchestration sockets are required.
- For production: implement identity-based access, retention and backups, rate limits, observability, trusted telemetry ingestion, integration testing and organization-specific SLO policies.

See [architecture](docs/architecture.md), [integration contract](docs/integrations.md) and [security boundaries](SECURITY.md).
