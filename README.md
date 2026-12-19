# Dependency Doctor for OpenClaw

An OpenClaw skill that watches your `requirements.txt` on a schedule and
messages you a ranked bump list — urgent security bumps, drop-in upgrades,
breaking migrations — before stale pins become incidents. Nothing posts
publicly without your approval tap.

Built fresh 19 Dec 2026 for the DEV OpenClaw Challenge Round 2
(Workshop Wonders track). AI-assisted build, reviewed and tested by Sai Teja.

## Why tools-first
Most "AI dependency checker" demos send the whole file to an LLM once per
package. This skill runs deterministic parsing + knowledge-base lookup
locally (stdlib Python, offline, no network), keeps scan state so the
weekly run only surfaces what's **new**, and lets the agent make one
synthesis pass over the findings. Cheaper, faster, and the report is
grounded — unknown packages are reported as unknown, never invented CVEs.

## Install
```bash
cp -r skills/dependency-doctor ~/.openclaw/workspace/skills/
openclaw skills list   # dependency-doctor should appear
```

## Use
In chat: drop a `requirements.txt` or run `/dependency-doctor`.
Scheduled weekly scan (Mondays 09:00):
```bash
openclaw cron add --name "dependency-doctor weekly" \
  --cron "0 9 * * 1" --session isolated \
  --message "Use the dependency-doctor skill: scan <path>/requirements.txt, report only urgent/new findings in chat, prepare nothing without my approval."
```
Reply `approve <package>` → the skill prepares a PR description and stops.
Posting it is your call.

## Try the tools directly (no OpenClaw needed)
```bash
python3 skills/dependency-doctor/scripts/doctor.py scan examples/requirements-old.txt --state /tmp/state.json
python3 skills/dependency-doctor/scripts/doctor.py approve jinja2 --state /tmp/state.json
python3 -m pytest -q tests/   # offline
```
Sample output: 14 packages → 1 urgent (Jinja2), 8 drop-in, 5 breaking.

## Honest limitations
- Curated demo KB (14 well-known hazards), not a vulnerability database.
- Severity is editorial judgement, not CVSS.
- It suggests upgrade targets; it never edits your file or opens PRs itself.
