import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent/"skills/dependency-doctor/scripts"))
from doctor import parse, triage, scan, report, approve

EX = (Path(__file__).parent.parent/"examples/requirements-old.txt").read_text()

def test_parse():
    reqs = parse(EX); assert len(reqs) == 14
    assert next(r for r in reqs if r["key"]=="jinja2")["version"] == "3.1.2"
    assert parse("# c\n-r other.txt\n\nflask>=3\n")[0]["name"] == "flask"

def test_triage_kinds():
    f = triage(parse(EX))
    assert f[0]["name"] == "Jinja2" and f[0]["kind"] == "urgent"
    pyd = next(x for x in f if x["key"]=="pydantic"); assert pyd["kind"] == "breaking"
    assert next(x for x in f if x["key"]=="pillow")["kind"] == "drop-in"

def test_scan_state_diff_and_report(tmp_path):
    req = tmp_path/"requirements.txt"; req.write_text(EX)
    state = tmp_path/"state.json"
    r1 = scan(str(req), str(state))
    assert r1["counts"]["urgent"] == 1 and r1["new_since_last"]
    r2 = scan(str(req), str(state))
    assert r2["new_since_last"] == []  # unchanged file, nothing new
    req.write_text(EX + "django==3.2\n")  # unknown pkg doesn't crash
    assert scan(str(req), str(state))["counts"]["unknown"] == 1
    txt = report(r1); assert "Urgent" in txt and "approve <package>" in txt

def test_approval_gate(tmp_path):
    req = tmp_path/"requirements.txt"; req.write_text(EX)
    state = tmp_path/"state.json"; scan(str(req), str(state))
    pr = approve("jinja2", str(state))
    assert "Bump Jinja2" in pr and "not auto-posted" in pr
    saved = json.loads(state.read_text())
    assert saved["approvals"]["jinja2"]["approved"] is True
    try:
        approve("nonexistent-pkg", str(state)); assert False
    except SystemExit: pass
