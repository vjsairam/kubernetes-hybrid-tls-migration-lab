# Kubernetes hybrid TLS migration lab

Can a platform team introduce hybrid TLS 1.3 key exchange at an application gateway while existing clients continue to retrieve the correct order? This lab runs a small migration and rolls it back on a disposable Kubernetes cluster.

Start with the [measured results and recommendation](evidence/report.md). The [recovery procedure](docs/recovery.md) explains when to stop the rollout and how to verify the old path. See [troubleshooting](OPERATIONS.md) for failed runs. A [two-minute walkthrough](docs/demo.md) outlines the demo.

## Run locally

Use Linux with Docker Engine, Python 3.10+, Make, OpenSSL, kubectl compatible with Kubernetes 1.35, Helm 3 and kind v0.33.0. The optional installer uses curl and sha256sum on Linux x86-64. Docker needs permission to start a privileged kind node. Use a disposable development host with spare capacity. No cloud account is required.

```sh
make setup   # install a checksum-verified kind binary under .local/bin
make check   # tests, chart rendering and shell syntax, without a cluster
make smoke   # 20 requests per regular profile per phase
make e2e     # 200 per profile per phase, plus controls and switch monitoring
```

Run from the repository root. The test creates a random cluster with a dedicated kubeconfig, loads digest-pinned images and generates a one-day RSA certificate. The client trusts that certificate and checks the service hostname. The private key is mounted only on the gateways. No application ports are published. The exit trap deletes the test cluster and transient credentials. Docker keeps the cached images. Never commit `.local/` or `results/`.

Each run prints its own directory under `results/`. Open `report.md` for the decision, `summary.json` for the metrics, and the JSON Lines files for individual requests. A failed gate returns a nonzero exit code. The checked-in [evidence](evidence/) is one selected run. Run `python3 -m scripts.verify evidence` to recompute the matrix from its observations.

## Traffic path

```mermaid
flowchart LR
  subgraph kind["Disposable kind cluster · migration namespace"]
    P["Python / OpenSSL probe"] -->|"TLS 1.3"| E["edge Service"]
    P -->|"10% during canary only"| C["candidate Service"]
    E -->|"initial and recovered"| B["NGINX baseline<br/>X25519"]
    E -.->|"after promotion"| H["NGINX candidate<br/>X25519MLKEM768 or X25519"]
    C --> H
    B -->|"HTTP"| A["Orders Service"]
    H -->|"HTTP"| A
    A --> O["GET /orders/42"]
  end
```

Only one edge selector is active at a time. Both gateways are warm before any measurements. The client sends every tenth request per profile to the candidate Service during the canary. This simulates a designated client cohort. It does not configure weighted routing on a shared ingress.

| Phase | Expected behavior |
|---|---|
| Baseline | Both regular profiles use X25519. A hybrid-only connection must receive a handshake alert. |
| Canary | Both profiles reach the candidate directly for 10% of requests. The default profile must negotiate hybrid there. |
| Promoted | Helm changes the edge selector. The default client must use hybrid, the classical client must still use X25519, and hybrid-only must succeed. |
| Recovered | Helm restores revision 1. Both regular profiles must reach the original gateway using X25519. |

The probe checks TLS 1.3, the negotiated group reported by NGINX via `$ssl_curve`, gateway identity, HTTP status and the exact response body. The headers are lab instrumentation and should stay off public endpoints. A successful response with the wrong group fails the run. The two regular profiles share one Python/OpenSSL runtime. The strict profile uses a separate process with its own OpenSSL group policy.

Handshake time starts after TCP connection. Total time includes DNS, TCP, TLS and application response. Percentiles use nearest rank. The switch monitor waits about 50 ms between responses and checks the default profile. Pod readiness and restart counts are sampled after each phase. Sequential samples and small canary cohorts are unsuitable for capacity planning.

## Scope of the decision

The test keeps the certificate and application fixed while changing gateway key exchange. The backend hop is cleartext inside the disposable lab. There is no post-quantum authentication, service mesh or production policy approval here. A staging pilot needs the actual fleet, gateway build, middleboxes, workload mix, resource measurements and service objectives. The X25519 fallback must be explicitly permitted for that environment.

Design references include [Microsoft's migration guidance](https://learn.microsoft.com/en-us/security/saf/foundations/post-quantum-cryptography-readiness), [TLS 1.3 and hybrid key exchange](https://learn.microsoft.com/en-us/security/saf/foundations/tls-1-3) and [NGINX TLS configuration](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_ecdh_curve).
