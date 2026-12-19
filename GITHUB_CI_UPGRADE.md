# GitHub CI quality gate upgrade

This native PyCharm extension observes the configured repository's existing push CI workflow via the GitHub Actions read API. It does not dispatch workflows, change repository contents, create pull requests, execute arbitrary code or deploy. No webhook receiver or public HTTP listener is needed.

## Configuration

In your existing private .env, add the following once:

    DEVOPS_GITHUB_REPOSITORY=sandipmukherjeeeu-dotcom/devops-agent
    DEVOPS_GITHUB_WORKFLOW=ci.yml
    DEVOPS_GITHUB_BRANCH=main
    DEVOPS_GITHUB_POLL_INTERVAL=300

For a private repository, set DEVOPS_GITHUB_TOKEN to a fine-grained token restricted to that repository with Actions read permission. Public workflow data may be accessible without authentication. Never commit or share tokens. Set poll interval to zero to disable the scheduler; the manual refresh and release gates remain available. Use one worker. The scheduler checks up to two registered, active tickets per cycle and rotates among tickets; provider rate limits still apply.

Restart the existing main.py PyCharm Run Configuration. Visit /team, connect with the operator token and choose Your own project. Select Require verified GitHub CI. Plan the ticket, register the exact 40-character reviewed commit for the configured repository/branch, run your existing CI via the normal repository push, and click Refresh GitHub CI evidence (or wait for the scheduler). Record actual acceptance QA outcomes separately. Review release and approve using the separate approver credential.

GitHub CI is required only for new linked tickets where the checkbox is selected. Existing manual and demo tickets are unchanged. A linked ticket cannot release until fresh CI success is retrieved for the configured workflow and exact commit. The release and final approval each re-read the provider result. Failed, cancelled, pending, unknown, missing and unavailable results cannot satisfy this gate. A changed run identity/attempt after release review requires a fresh review; recording a development revision resets CI and QA evidence. No push is automatically associated with a feature ticket; the operator registers the reviewed commit. CI success verifies a workflow conclusion, not individual test counts or proof of all acceptance criteria.

The optional integration is tested with mocked GitHub responses locally, not with a live GitHub token or repository connection. Run .venv/bin/python -m unittest discover -s tests -v. Existing GitHub Actions test discovery will pick up the added tests. Keep CI files under reviewed branch protection, as this service does not establish workflow provenance or branch security. Production deployment is intentionally manual.
