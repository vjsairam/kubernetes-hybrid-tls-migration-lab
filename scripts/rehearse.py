"""Exercise a fresh Helm release and preserve the observations, including failures."""
import argparse
import collections
import datetime
import json
import math
import os
from pathlib import Path
import subprocess
import time

from scripts.report import render

BASE = "baseline"
NEW = "candidate"
X = "X25519"
HYBRID = "X25519MLKEM768"


def check(row, slot):
    expected = HYBRID if slot == NEW and row["profile"] != "classical" else X
    return (not row.get("error") and row.get("tls") == "TLSv1.3"
            and row.get("slot") == slot and row.get("status") == 200
            and row.get("body_ok") is True and (row.get("group") or "").upper() == expected)


def percentile(rows, field, p):
    values = sorted(r[field] for r in rows)
    return values[math.ceil(p * len(values) / 100) - 1]


def validate(phase, rows, n):
    counts = collections.Counter()
    for row in rows:
        slot = NEW if phase == "promoted" or row["host"] == NEW else BASE
        if not check(row, slot):
            raise ValueError(f"{phase} unexpected result: {row}")
        counts[row["profile"], row["host"]] += 1
    canaries = n // 10 if phase == "canary" else 0
    expected = {(p, h): size for p in ("default", "classical")
                for h, size in (("edge", n - canaries), (NEW, canaries)) if size}
    if counts != expected:
        raise ValueError(f"{phase} incomplete client matrix: {counts}")


def summarize(phase, rows):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row["profile"], row["slot"], row["group"]].append(row)
    result = []
    for (profile, slot, group), sample in sorted(groups.items()):
        result.append(dict(phase=phase, profile=profile, slot=slot, group=group, successes=len(sample),
                           **{f"{f}_p{p}": percentile(sample, f, p)
                              for f in ("handshake_ms", "total_ms") for p in (50, 95, 99)}))
    return result


def run(cmd):
    return subprocess.check_output(cmd, text=True, timeout=160).strip()


class Lab:
    def __init__(self, path, n):
        context = os.environ["LAB_CONTEXT"]
        if not context.startswith("kind-hybrid-") or not os.environ.get("KUBECONFIG"):
            raise ValueError("Run via scripts/lab.sh in a new kind cluster")
        self.k = ["kubectl", "--context", context, "-n", "migration"]
        self.helm = ["helm", "--kube-context", context, "-n", "migration"]
        self.probe = self.k + ["exec", "deploy/probe", "--", "python", "/code/main.py"]
        self.path, self.n = path, n
        self.summary = dict(samples_per_profile=n, matrix=[], health={}, transitions={})

    def save(self, phase, data):
        (self.path / f"{phase}.jsonl").write_text(data.rstrip() + "\n")
        return [json.loads(line) for line in data.splitlines()]

    def sample(self, phase):
        rows = self.save(phase, run(self.probe + [phase, str(self.n)]))
        validate(phase, rows, self.n)
        self.summary["matrix"].extend(summarize(phase, rows))
        pods = json.loads(run(self.k + ["get", "pods", "-o", "json"]))["items"]
        statuses = {}
        for pod in pods:
            labels = pod["metadata"]["labels"]
            c = pod["status"]["containerStatuses"][0]
            statuses[labels.get("role") or labels["slot"]] = [c["ready"], c["restartCount"]]
        self.summary["health"][phase] = statuses
        if statuses != {name: [True, 0] for name in (BASE, NEW, "app", "probe")}:
            raise ValueError(f"Unhealthy pods: {statuses}")
        print(f"{phase}: {len(rows)} verified requests, all pods ready", flush=True)

    def strict(self, slot):
        cmd = self.k + ["exec", "deploy/probe", "--", "env", "OPENSSL_CONF=/code/strict.cnf",
                        "python", "/code/main.py", "strict", "1"]
        row, = self.save("strict-" + slot, run(cmd))
        if slot == BASE:
            if row.get("error") != "SSLV3_ALERT_HANDSHAKE_FAILURE":
                raise ValueError(f"Expected a TLS alert from classical gateway: {row}")
        elif not check(row, NEW):
            raise ValueError(f"Expected hybrid-only success: {row}")
        self.summary["strict-" + slot] = row

    def switch(self, target):
        old = BASE if target == NEW else NEW
        action = (["upgrade", "lab", "chart", "--set", "active=candidate"] if target == NEW
                  else ["rollback", "lab", "1"])
        command = self.helm + action + ["--wait", "--timeout", "90s"]
        phase = "switch-" + target
        log = self.path / f"{phase}.jsonl"
        attempted = False
        try:
            with log.open("w") as stream:
                watch = subprocess.Popen(self.probe + ["watch", "600"], stdout=stream, text=True)
                try:
                    self.wait_for(log, old, watch, timeout=2 if target == BASE else 20)
                    start = time.monotonic()
                    attempted = True
                    run(command)
                    self.wait_for(log, target, watch)
                    duration = round(time.monotonic() - start, 3)
                finally:
                    watch.terminate()
                    watch.wait(timeout=10)
        finally:
            # A broken observer must block promotion but never veto recovery.
            if target == BASE and not attempted:
                print("Monitor unavailable. Attempting rollback without confirmation.", flush=True)
                run(command)
        rows = self.save(phase, log.read_text())
        if not rows or any(not (check(r, old) or check(r, target)) for r in rows):
            raise ValueError(f"Probe failure during {phase}")
        self.summary["transitions"][target] = dict(seconds=duration, requests=len(rows))
        print(f"{phase}: {duration}s through confirmation, {len(rows)} probes passed", flush=True)

    @staticmethod
    def wait_for(log, slot, watch, timeout=20):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and watch.poll() is None:
            data = log.read_text()
            lines = data.split("\n")[:-1]
            if len(lines) >= 5 and all(check(json.loads(line), slot) for line in lines[-5:]):
                return
            time.sleep(0.05)
        raise TimeoutError(f"Could not confirm {slot} on edge")

    def exercise(self):
        self.summary["kubernetes"] = json.loads(run(self.k + ["version", "-o", "json"]))["serverVersion"]["gitVersion"]
        self.summary["helm"] = run(["helm", "version", "--short"])
        self.summary["kind"] = run(["kind", "version"])
        run(self.helm + ["install", "lab", "chart", "--wait", "--timeout", "120s"])
        self.summary["client"] = run(self.k + ["exec", "deploy/probe", "--", "python", "-c",
                                              "import ssl, platform; print(platform.python_version(), ssl.OPENSSL_VERSION)"])
        self.summary["gateway"] = run(self.k + ["exec", "deploy/baseline", "--", "sh", "-c",
                                                "nginx -V 2>&1 | head -3"])
        self.sample(BASE)
        self.strict(BASE)
        self.sample("canary")
        try:
            self.switch(NEW)
            self.sample("promoted")
            self.strict(NEW)
        finally:
            self.switch(BASE)
            self.sample("recovered")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=200)
    args = parser.parse_args()
    if args.samples < 10 or args.samples % 10:
        parser.error("--samples must be a positive multiple of 10")
    now = datetime.datetime.now(datetime.timezone.utc)
    path = Path("results") / now.strftime("%Y%m%dT%H%M%SZ")
    path.mkdir(parents=True)
    print(f"Evidence: {path}", flush=True)
    lab = Lab(path, args.samples)
    lab.summary.update(started=now.isoformat(), passed=False)
    try:
        lab.exercise()
        lab.summary["passed"] = True
    except Exception:
        subprocess.run(lab.k + ["get", "pods"], timeout=15)
        raise
    finally:
        (path / "report.md").write_text(render(lab.summary))
        (path / "summary.json").write_text(json.dumps(lab.summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
