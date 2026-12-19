#!/usr/bin/env python3
"""Dependency Doctor for OpenClaw: deterministic tools first, one synthesis.

Offline, stdlib only. Subcommands:
  scan <requirements.txt> [--state state.json] [--json]
  approve <package> --state state.json   # approval gate: prepares PR text, posts nothing
  report --state state.json              # chat-ready markdown from last scan
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(==|>=|<=|~=|!=|>|<)?\s*([A-Za-z0-9.!+*-]+)?")

# Curated upgrade hazards: below -> (severity, kind, upgrade_to, why)
# kind: urgent | drop-in | breaking. Demo KB, not a vuln database.
KB = {
 "jinja2": ((3,1,6),"urgent","urgent",">=3.1.6","Sandbox-escape fixes landed after this pin; leaf dep, cheap to bump."),
 "werkzeug": ((3,0,3),"high","drop-in",">=3.0.3","Debugger/multipart fixes; bump with Flask."),
 "cryptography": ((42,),"high","drop-in",">=42","Old bundled OpenSSL; usually drop-in."),
 "pillow": ((10,3),"high","drop-in",">=10.3","Image-decoder CVEs fixed after 9.x."),
 "urllib3": ((2,2),"high","drop-in",">=2.2","1.x is EOL; pair with requests."),
 "python-multipart": ((0,0,9),"high","drop-in",">=0.0.9","Multipart DoS fixes after 0.0.6."),
 "pyyaml": ((6,0,1),"medium","drop-in",">=6.0.1","Build fixes; always safe_load."),
 "requests": ((2,32),"medium","drop-in",">=2.32","Upgrade with urllib3."),
 "uvicorn": ((0,29),"medium","drop-in",">=0.29","Routine bump."),
 "flask": ((3,0),"medium","breaking",">=3.0","Flask 3 drops old Python/itsdangerous; plan it."),
 "pydantic": ((2,0),"high","breaking","2.x (migration)","v2 rewrote core: BaseSettings moved, .dict()->.model_dump(), validators changed. Budget migration time."),
 "fastapi": ((0,110),"medium","breaking",">=0.110","Pre-0.100 pins pydantic v1; upgrade together."),
 "sqlalchemy": ((2,0),"medium","breaking","2.x (migration)","2.0 removes legacy Query patterns."),
 "starlette": ((0,37),"medium","breaking","via FastAPI","Let FastAPI choose Starlette."),
}
RANK = {"urgent":0,"high":1,"medium":2,"ok":3,"unknown":4}

def parse(text):
    out=[]
    for line in text.splitlines():
        line=line.split("#",1)[0].strip()
        if not line or line.startswith("-"): continue
        m=REQ.match(line)
        if m: out.append({"name":m.group(1),"key":m.group(1).lower().replace("_","-"),
                          "spec":m.group(2) or "","version":m.group(3) or ""})
    return out

def vt(v):
    p=[]
    for c in re.split(r"[.!+*-]",v):
        if c.isdigit(): p.append(int(c))
        else: break
    return tuple(p) or (0,)

def triage(reqs):
    findings=[]
    for r in reqs:
        e=KB.get(r["key"])
        if e is None:
            findings.append({**r,"severity":"unknown","kind":"unknown","upgrade_to":"","why":"Not in demo KB; check changelog."})
        elif r["version"] and vt(r["version"]) < e[0]:
            findings.append({**r,"severity":e[1],"kind":e[2],"upgrade_to":e[3],"why":e[4]})
        else:
            findings.append({**r,"severity":"ok","kind":"ok","upgrade_to":"","why":"Pin looks current enough."})
    return sorted(findings,key=lambda f:RANK[f["severity"]])

def scan(path, state_path=None):
    text=Path(path).read_text()
    findings=triage(parse(text))
    digest=hashlib.sha256(text.encode()).hexdigest()[:12]
    prev={}
    if state_path and Path(state_path).exists():
        prev=json.loads(Path(state_path).read_text())
    prev_keys={f["key"]+f["version"] for f in prev.get("findings",[]) if f["severity"] not in ("ok","unknown")}
    new=[f for f in findings if f["severity"] not in ("ok","unknown") and f["key"]+f["version"] not in prev_keys]
    result={"file":str(path),"digest":digest,"packages":len(findings),
            "findings":findings,"new_since_last":new,
            "counts":{k:sum(1 for f in findings if f["kind"]==k) for k in ("urgent","drop-in","breaking","ok","unknown")},
            "approvals":prev.get("approvals",{})}
    if state_path:
        Path(state_path).write_text(json.dumps(result,indent=2))
    return result

def report(r):
    lines=[f"🩺 Dependency Doctor — {r['packages']} packages · "
           f"{r['counts']['urgent']} urgent · {r['counts']['drop-in']} drop-in · {r['counts']['breaking']} breaking"]
    if r.get("new_since_last"):
        lines.append(f"🆕 {len(r['new_since_last'])} new since last scan: "+", ".join(f['name'] for f in r['new_since_last']))
    for kind,title in (("urgent","🚨 Urgent"),("drop-in","✅ Drop-in bumps"),("breaking","🧱 Breaking migrations")):
        items=[f for f in r["findings"] if f["kind"]==kind]
        if items:
            lines.append(f"\n{title}")
            lines += [f"- **{f['name']}=={f['version']}** → {f['upgrade_to']} — {f['why']}" for f in items]
    lines.append("\nReply `approve <package>` and I'll prepare the PR description. Nothing posts without your tap.")
    return "\n".join(lines)

def approve(package, state_path):
    """Approval gate: record approval + prepare PR text. Never posts anything."""
    state=json.loads(Path(state_path).read_text())
    f=next((x for x in state["findings"] if x["key"]==package.lower().replace("_","-")),None)
    if f is None: raise SystemExit(f"package not in last scan: {package}")
    if f["kind"] in ("ok","unknown"): raise SystemExit(f"{package} needs no bump ({f['kind']})")
    pr=(f"## Bump {f['name']} {f['version']} → {f['upgrade_to']}\n\n"
        f"**Why:** {f['why']}\n**Kind:** {f['kind']} ({f['severity']})\n"
        f"**Change:** `{f['name']}{f['spec'] or '=='}{f['version']}` → `{f['name']}{f['upgrade_to']}` in requirements.txt\n"
        f"**Test:** run test suite; check release notes for {f['name']}.\n\n"
        f"_Prepared by Dependency Doctor (OpenClaw skill). Approved by owner in chat; not auto-posted._")
    state.setdefault("approvals",{})[f["key"]]={"approved":True,"pr_description":pr}
    Path(state_path).write_text(json.dumps(state,indent=2))
    return pr

def main(argv=None):
    p=argparse.ArgumentParser(prog="doctor")
    sub=p.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("scan"); s.add_argument("file"); s.add_argument("--state"); s.add_argument("--json",action="store_true")
    a=sub.add_parser("approve"); a.add_argument("package"); a.add_argument("--state",required=True)
    r=sub.add_parser("report"); r.add_argument("--state",required=True)
    args=p.parse_args(argv)
    if args.cmd=="scan":
        res=scan(args.file,args.state)
        print(json.dumps(res,indent=2) if args.json else report(res))
    elif args.cmd=="approve":
        print(approve(args.package,args.state))
    else:
        print(report(json.loads(Path(args.state).read_text())))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
