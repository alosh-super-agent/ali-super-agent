# Isolated executable review base

This fixture-oriented source snapshot is derived from the public [unified-assistant commit dc6441a](https://github.com/aliwakkaf103-collab/unified-assistant/commit/dc6441acdeb41ed7cffb95e406d7ed6bca74a5d9). It preserves the coordination repository's README and does not import upstream Git history. It is a base for isolated engineering review branches, not the coordination repository's `main` and not a deployment target.

The allowlist covers product source and local build definitions for the API, worker and web app, shared packages/contracts, migrations, deterministic evaluation inputs and selected defensive and fixture tests. It excludes deployment and automation files, environment files, secrets and recorded account data, operator runbooks, generated reports and unrelated upstream notes. The public implementation files `apps/api/app/services/crypto_vault.py`, `apps/api/app/backup_status.py` and `apps/api/app/agent_definition_ops.py` are retained because the API test graph imports them. They are code, not stored vault entries or operational artifacts. Background credential maintenance modules are excluded. Do not start a full deployment from this subset.

Use synthetic data, fixture providers and network isolation. A fixture result does not imply production behavior, live integration, or approval to link a real account.
