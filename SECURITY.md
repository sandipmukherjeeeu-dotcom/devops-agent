# Security boundaries

This starter is intended for authorized, defensive DevOps operations on infrastructure you own or are permitted to manage. It is not an offensive testing platform, arbitrary shell runner or automated infrastructure modification engine.

- No arbitrary commands, remote target URLs, credential discovery, SSH orchestration, socket mounts or cloud write permissions.
- Local collection and typed evidence imports only. Do not send sensitive identifiers or secrets in snapshots or decision notes.
- Three independently generated role tokens are required. Use a separate token for the review approver.
- Authorization checks are enforced server-side; browser controls are not security boundaries.
- All model output is untrusted commentary; the model cannot invoke execution tools.
- API access is bound to loopback by the supplied deployment defaults. Use an authenticated private tunnel or a secure reverse proxy.
- The software has not undergone an external security review. Before organizational rollout, conduct threat modeling, dependency scanning, security testing, identity integration, retention planning and operational readiness checks.
- Do not treat SQLite audit data as tamper-proof; protect its file access and use independent audit storage where required.
- API responses contain operational evidence, so handle access tokens and backups as sensitive data.
