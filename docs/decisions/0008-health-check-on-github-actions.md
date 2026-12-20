# 0008 — Health check for the raw layer, on GitHub Actions

- **Date:** 2026-12-20
- **Status:** Accepted
- **Phase:** 1

## Context
From 18 Dec 00:10 to 19 Dec 18:10 Databricks started no collector run at all: 13 runs missed in 42 hours. No run failed, so no failure email was sent. The logs rule out JPS, the stations and our code. The likely cause is that nobody had used the workspace for about 4 days, but this is not proven. Nothing was lost, because the next run covered the gap, but a stop of more than about 3 days would leave a gap in recent rain.

We need a warning when files stop arriving, whatever the reason.

## Options
**Where it runs**

| Option | Pros | Cons |
|---|---|---|
| Databricks job | Easiest, no login to manage | Stops together with the collector |
| Syakir's PC | Outside Databricks | Works only when the PC is on |
| **GitHub Actions** | Outside Databricks, free for a public repo, emails on failure | Needs a Databricks login; can start late |

**How it logs in**

| Option | Pros | Cons |
|---|---|---|
| GitHub identity, no stored secret (OIDC) | Best practice | Needs account-level access, which Free Edition does not have |
| Syakir's personal token | Quick | If it leaks, it can do everything Syakir can |
| **Service principal with a secret** | Can be limited to reading one Volume | The secret expires and must be renewed |

## Decision
A workflow runs `collector/check_health.py` every 6 hours with a read-only service principal. It fails, and GitHub sends an email, when:
- the newest recent file of any key station is more than **7 hours** old, for river or rain, or
- a history file of the last finished month is missing. This is checked from the 3rd, because the monthly job runs on the 2nd.

## Why
- **Check the result, not the job.** "Is there a new file?" catches every cause: a run that never started, a crash, a wrong folder or a deleted job.
- **7 hours:** normally the newest file is up to 3 hours old. One missed run makes it 6 hours, and the next run repairs that. 7 hours means two missed runs in a row.
- **Every 6 hours:** the worst case is a warning about 13 hours after the last file. Rain can be refilled for about 3 days, so checking more often only adds repeated emails.

## Consequences
- The age comes from the file name (the collector's run time), so no file is opened or downloaded.
- It does not check that the readings inside are good. That belongs to the clean layer (Phase 2).
- GitHub turns off schedules in a public repo after 60 days without repo activity.
- When the secret expires the check fails, which also sends an email.
- The plan said "no new file for 1 hour". That was written before the collector was set to every 3 hours.
