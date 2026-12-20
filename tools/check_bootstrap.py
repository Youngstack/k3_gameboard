"""Validate planning artifacts only. This never connects to a device."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def check(ok, reason):
    if not ok:
        raise SystemExit("FAIL " + reason)


def main():
    plan = read("docs/Dianxi-K3-Plan.md")
    board = read("docs/Dianxi-K3-Checks.html")
    stages = json.loads(read("docs/acceptance.json"))
    embedded, _ = json.JSONDecoder().raw_decode(board.split("const stages=", 1)[1])
    check(embedded == stages, "board differs from acceptance.json")
    completed, cases, evidence = set(), set(), set()
    required = [f"G{i:02}" for i in range(11)]
    check([s["id"] for s in stages] == required + ["X01"], "phase list")
    for stage in stages:
        sid = stage["id"]
        check(set(stage["dep"]) <= completed, "unresolved dependency " + sid)
        check(stage["checks"] and stage["files"], "empty stage " + sid)
        completed.add(sid)
        for item in stage["checks"]:
            cid = item["id"]
            check(cid.startswith(sid + "-") and cid not in cases, "duplicate or misfiled " + cid)
            cases.add(cid)
            path = sid + "/" + item["evidence"]
            check(path not in evidence, "evidence collision " + path)
            evidence.add(path)
            row = "| {} | {} | {} | {} | `{}` |".format(
                cid, item["where"], item["method"], item["expect"], item["evidence"])
            check(plan.count(row) == 1, "plan disagrees for " + cid)
    check(sum(c.startswith("G") for c in cases) == 34 and len(cases) == 36, "check count")
    template = read("docs/REPORT-TEMPLATE.md")
    m1 = {c for c in cases if c[:3] in required[:4]}
    check(len(m1) == 11 and all(template.count("| " + c + " |") == 1 for c in m1), "M1 report")
    routes = json.loads(read("tests/fixtures/routes.json"))["routes"]
    check(sorted(r["path"] for r in routes) == ["AA", "AB", "BA", "BB"], "routes")
    for r in routes:
        fields = ("path", "recipient", "reply", "decision", "ending", "artifact")
        check("| " + " | ".join(r[k] for k in fields) + " |" in plan, "route " + r["path"])
    check(len({r["ending"] for r in routes}) == 2, "ending count")
    check(len({r["artifact"] for r in routes}) == 4, "artifact count")
    for name in ("README.md", "AGENTS.md", "CODEX_START.md"):
        for target in re.findall(r"\]\(([^)]+)\)", read(name)):
            if "://" not in target:
                check((ROOT / target).is_file(), "missing link " + target)
    print("PASS planning only: 34 required, 2 optional, 11 M1 cases, 4 routes, 2 endings")


if __name__ == "__main__":
    main()
