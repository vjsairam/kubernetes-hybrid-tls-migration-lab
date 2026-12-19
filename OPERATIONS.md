# Running the lab

Use `make check` to validate the saved evidence, then `make e2e` to repeat the experiment on Docker. See [recovery](docs/recovery.md) for the rollback sequence and interrupted-run cleanup. The lab runs manually and has no persistent services.

## If a test fails

- No cluster or image load. Check Docker access, local disk space, the pinned image references and the checksum of the kind binary. The script works only with its own cluster and kubeconfig.
- Unexpected group. Check the client profile, gateway slot and group in the same JSON record. A classical handshake on the candidate is valid only for the classical profile.
- Failed strict control. Inspect the probe's OpenSSL version and strict configuration. Python's curve-selection API rejected the hybrid group in this build, so the strict profile runs under the process-specific OpenSSL configuration in the chart.
- Slow tail latency. Compare the recovered baseline with the original before attributing a change to TLS. Rerun with representative concurrency and capture resource usage before setting a performance budget.
