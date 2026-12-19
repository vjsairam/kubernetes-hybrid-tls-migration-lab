# Two-minute demonstration plan

Use a fresh `make smoke` recording and the saved full run. Display a local terminal and the repository diagram. Keep the two sets of timings separate.

| Time | Show | Explain |
|---|---|---|
| 0:00–0:15 | The order request and two gateway paths on the diagram | Can the team change key exchange while the same application keeps serving clients? |
| 0:15–0:35 | `make smoke` and the baseline rows | The client checks the certificate, TLS version, negotiated group and exact order. Cut the cluster startup wait and label the cut. |
| 0:35–0:55 | Two candidate rows in `evidence/canary.jsonl` | Both requests return the same order. Only the default client negotiates hybrid. |
| 0:55–1:15 | The promoted phase and both `strict-*.jsonl` controls | A hybrid-only client requires the new endpoint. An HTTP success counter alone cannot measure coverage. |
| 1:15–1:40 | The switch monitor output, recovery phase and node deletion | Show the time to confirm the previous route, plus the probe count and sampling limit. |
| 1:40–2:00 | `python3 -m scripts.verify evidence` and `evidence/report.md` | Give the staging recommendation. Identify the actual enterprise clients and latency budgets needed to proceed. |

Capture at 1920 × 1080 with a legible terminal font. Use local screen capture, no paid assets and no cloud services. Before recording, review the shot list and confirm the intended audience. Before sharing, inspect the recording for credentials, personal paths, clipped columns and unsupported claims. Keep the exact run identifiers visible with their results.
