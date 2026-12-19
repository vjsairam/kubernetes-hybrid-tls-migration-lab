"""Recompute the saved metrics and check that all controls are present."""
import json
from pathlib import Path
import sys

from scripts.rehearse import BASE, NEW, check, summarize, validate
from scripts.report import render


def read(path, phase):
    return [json.loads(line) for line in (path / f"{phase}.jsonl").read_text().splitlines()]


def verify(path):
    summary = json.loads((path / "summary.json").read_text())
    if not summary["passed"]:
        raise ValueError("Run did not pass")
    matrix = []
    for phase in (BASE, "canary", "promoted", "recovered"):
        rows = read(path, phase)
        validate(phase, rows, summary["samples_per_profile"])
        matrix.extend(summarize(phase, rows))
        if summary["health"][phase] != {s: [True, 0] for s in (BASE, NEW, "app", "probe")}:
            raise ValueError(f"{phase} health mismatch")
    if summary["matrix"] != matrix:
        raise ValueError("Summary differs from raw observations")
    for old, target in ((BASE, NEW), (NEW, BASE)):
        rows = read(path, "switch-" + target)
        if (len(rows) != summary["transitions"][target]["requests"] or len(rows) < 10
                or not all(check(r, old) for r in rows[:5])
                or not all(check(r, target) for r in rows[-5:])
                or not all(r["profile"] == "default" and r["host"] == "edge"
                           and (check(r, old) or check(r, target)) for r in rows)):
            raise ValueError(f"Invalid transition to {target}")
        name = "strict-" + target
        row, = read(path, name)
        expected = (row.get("error") == "SSLV3_ALERT_HANDSHAKE_FAILURE" if target == BASE
                    else check(row, NEW))
        if row != summary[name] or row["profile"] != "strict" or not expected:
            raise ValueError(f"Invalid control for {target}")
    if render(summary) != (path / "report.md").read_text():
        raise ValueError("Report differs from summary")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
    print("Verified saved requests, controls, matrix and report")
