# 0005 — Python 3.12 and a public GitHub repo

- **Date:** 2026-12-03
- **Status:** Accepted
- **Phase:** 0

## Context
Syakir's PC has Python 3.14. Databricks serverless runs an older Python, and libraries like LightGBM and PySpark often lag behind new Python releases. The repo is a portfolio piece but uses unofficial JPS endpoints with no stated licence.

## Options
| Option | Pros | Cons |
|---|---|---|
| Python 3.14 (latest) | Newest features | Library wheels may be missing; differs from Databricks |
| **Python 3.12, pinned** | Close to Databricks; wide library support | Not the newest |
| Private repo until the end | Hides work in progress | Loses CI minutes advantage and the "built in public" story |
| **Public repo from day one** | Free CI; recruiters see real history and PRs | Must never commit data, keys or `.env` |

## Decision
Pin **Python 3.12** (`.python-version`, `requires-python = ">=3.11,<3.13"`). Keep the repo **public** from day one.

## Why
Matching the runtime avoids "works on my machine" bugs between the PC and Databricks; this is standard practice. A public repo with a clean PR history shows how Syakir works, not only the final result. Data stays out of Git (`.gitignore`, pre-commit large-file and private-key checks, GitGuardian scan), which also respects JPS's unclear licence.

## Consequences
- Re-check the Databricks serverless Python version in Phase 2; widen the pin if needed.
- Every PR is public: keep descriptions professional (no tool attribution lines).
- Never commit raw JPS data; show derived results only.
