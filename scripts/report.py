"""Render the engineering decision from one run, without mixing runs."""
import json
from pathlib import Path
import sys


def render(summary):
    lines = ["# Gateway migration rehearsal", "", f"Run started {summary['started']}", ""]
    if not summary["passed"]:
        return "\n".join(lines + ["**Hold.** The rehearsal did not complete successfully. Check the run logs.", ""])
    matrix = summary["matrix"]
    count = sum(r["successes"] for r in matrix)
    promotion = summary["transitions"]["candidate"]
    recovery = summary["transitions"]["baseline"]
    monitored = promotion["requests"] + recovery["requests"]
    lines.extend([
        "**Proceed to a representative staging test. Production approval remains open.**",
        "",
        f"All {count} application requests across the four phases returned the expected order, "
        f"TLS version, gateway and key exchange. All {monitored} additional probes during the two "
        "switches succeeded. All four pods were ready with zero restarts at each phase check.",
        "",
        "The hybrid-only client received the expected handshake alert on baseline and retrieved "
        "the order after promotion. These two controls are separate from the application totals. "
        "A client restricted to hybrid cannot use the classical rollback destination.",
        "",
        "## Client compatibility and latency",
        "",
        "Times are in milliseconds. Each sample opens a new connection. The default profile can "
        "negotiate either group. The classical profile only offers X25519.",
        "",
        "| Phase | Client | Gateway | Negotiated group | Passed | TLS p50 | TLS p95 | TLS p99 | Total p95 | Total p99 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for r in matrix:
        lines.append("| {phase} | {profile} | {slot} | {group} | {successes} | {handshake_ms_p50:.2f} "
                     "| {handshake_ms_p95:.2f} | {handshake_ms_p99:.2f} | {total_ms_p95:.2f} "
                     "| {total_ms_p99:.2f} |".format(**r))
    lines.extend([
        "", "## Recovery", "",
        f"Promotion took {promotion['seconds']:.3f} s and rollback took {recovery['seconds']:.3f} s. "
        "Timing starts before Helm runs and ends after Helm returns and the monitor has observed "
        "five consecutive correct responses on the selected gateway. This measures confirmation time. "
        "Short gaps between probes can go undetected.",
        "", "## Decision limits", "",
        "The canary sends every tenth connection per profile directly to the candidate Service. "
        "The full rollout changes the edge Service selector. Only the client-to-gateway hop uses TLS. "
        "This is one OpenSSL client stack, one synthetic application and a single local node. "
        "The sequential timings include local scheduling effects. Before a production pilot, test actual "
        "client versions and intermediaries under representative load against agreed latency, error "
        "and recovery budgets. Confirm whether classical fallback is permitted by policy.",
        "", "## Software", "", "Machine-readable values and phase health are in [summary.json](summary.json).",
        "", "```text", summary["kind"], summary["kubernetes"], summary["helm"],
        summary["client"], "\n".join(line.rstrip() for line in summary["gateway"].splitlines()), "```", "",
    ])
    return "\n".join(lines)


if __name__ == "__main__":
    print(render(json.loads(Path(sys.argv[1]).read_text())), end="")
