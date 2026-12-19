# Gateway migration rehearsal

Run started 2026-12-19T16:12:47.132000+00:00

**Proceed to a representative staging test. Production approval remains open.**

All 1600 application requests across the four phases returned the expected order, TLS version, gateway and key exchange. All 41 additional probes during the two switches succeeded. All four pods were ready with zero restarts at each phase check.

The hybrid-only client received the expected handshake alert on baseline and retrieved the order after promotion. These two controls are separate from the application totals. A client restricted to hybrid cannot use the classical rollback destination.

## Client compatibility and latency

Times are in milliseconds. Each sample opens a new connection. The default profile can negotiate either group. The classical profile only offers X25519.

| Phase | Client | Gateway | Negotiated group | Passed | TLS p50 | TLS p95 | TLS p99 | Total p95 | Total p99 |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| baseline | classical | baseline | X25519 | 200 | 3.26 | 4.55 | 5.99 | 9.29 | 11.18 |
| baseline | default | baseline | X25519 | 200 | 3.52 | 5.00 | 6.84 | 9.29 | 12.73 |
| canary | classical | baseline | X25519 | 180 | 3.36 | 5.11 | 7.36 | 10.10 | 12.26 |
| canary | classical | candidate | X25519 | 20 | 3.43 | 4.87 | 5.67 | 9.51 | 13.90 |
| canary | default | baseline | X25519 | 180 | 3.96 | 6.24 | 10.86 | 11.52 | 15.09 |
| canary | default | candidate | X25519MLKEM768 | 20 | 4.57 | 6.83 | 6.97 | 11.11 | 49.65 |
| promoted | classical | candidate | X25519 | 200 | 3.19 | 5.20 | 6.70 | 10.68 | 13.22 |
| promoted | default | candidate | X25519MLKEM768 | 200 | 3.96 | 6.08 | 8.00 | 11.63 | 20.69 |
| recovered | classical | baseline | X25519 | 200 | 3.56 | 6.27 | 8.15 | 12.74 | 15.61 |
| recovered | default | baseline | X25519 | 200 | 3.98 | 6.60 | 9.36 | 14.03 | 18.52 |

## Recovery

Promotion took 1.163 s and rollback took 0.755 s. Timing starts before Helm runs and ends after Helm returns and the monitor has observed five consecutive correct responses on the selected gateway. This measures confirmation time. Short gaps between probes can go undetected.

## Decision limits

The canary sends every tenth connection per profile directly to the candidate Service. The full rollout changes the edge Service selector. Only the client-to-gateway hop uses TLS. This is one OpenSSL client stack, one synthetic application and a single local node. The sequential timings include local scheduling effects. Before a production pilot, test actual client versions and intermediaries under representative load against agreed latency, error and recovery budgets. Confirm whether classical fallback is permitted by policy.

## Software

Machine-readable values and phase health are in [summary.json](summary.json).

```text
kind v0.33.0 go1.26.7 linux/amd64
v1.35.8
v3.21.4+g813176c
3.14.11 OpenSSL 3.5.10 1 Dec 2026
nginx version: nginx/1.30.9
built by gcc 15.2.0 (Alpine 15.2.0)
built with OpenSSL 3.5.9 29 Sep 2026 (running with OpenSSL 3.5.10 1 Dec 2026)
```
