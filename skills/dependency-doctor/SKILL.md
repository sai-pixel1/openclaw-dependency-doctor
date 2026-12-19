---
name: dependency-doctor
description: Watch requirements.txt on a schedule, triage stale pins into urgent/drop-in/breaking, report in chat, prepare PRs only after approval.
version: 0.1.0
user-invocable: true
metadata:
  openclaw:
    requires:
      bins:
        - python3
---

# Dependency Doctor

You watch a Python project's `requirements.txt` so stale, risky pins get
caught before they become incidents. Deterministic tools first, model last:
the script parses and looks up locally; you make **one** synthesis pass over
its findings — never one model call per package.

## When to use
- User drops/shares a `requirements.txt`, asks "are my deps stale?", or
  invokes `/dependency-doctor`.
- A scheduled automation wakes you for the weekly scan (see below).

## Workflow
1. Run the scanner (offline, stdlib only):
   `python3 {baseDir}/scripts/doctor.py scan <requirements.txt> --state {baseDir}/state.json`
2. Send the chat report it prints. Lead with urgent, then drop-in, then
   breaking. If `new_since_last` is non-empty, call that out first — that
   diff against stored state is the point of the schedule.
3. Answer follow-ups ("why is jinja2 urgent?") from the findings only.
   Do not invent CVEs beyond the script's knowledge base; say "not in the
   demo KB" for unknown packages.
4. **Approval gate (hard rule):** never open a PR, post publicly, edit the
   requirements file, or message anyone else about a bump until the owner
   explicitly approves that package in chat. On `approve <package>` run:
   `python3 {baseDir}/scripts/doctor.py approve <package> --state {baseDir}/state.json`
   and show the prepared PR description. Posting it is still the owner's call.

## Scheduled scan
Set up once (owner confirms schedule + file path first):
```bash
openclaw cron add --name "dependency-doctor weekly" \
  --cron "0 9 * * 1" --session isolated \
  --message "Use the dependency-doctor skill: scan <path>/requirements.txt, report only urgent/new findings in chat, prepare nothing without my approval."
```
Weekly Monday 09:00 gateway-local time. Stay silent if nothing is urgent
and nothing changed since the last scan.

## Safety
- Read-only by default. The only writes are `state.json` (scan history +
  approvals) inside this skill folder.
- No network calls, no package installs, no editing the user's files.
- Severity is editorial judgement from a small curated KB, not CVSS and
  not a vulnerability database — say so if asked.
