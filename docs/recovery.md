# Recovery rehearsal

The runner applies these operations only to the cluster it just created. Use `make smoke` to replay the sequence. Release revision 1 is the initial installation in that fresh cluster. Never assume that revision number in another environment.

1. Establish that both gateways can retrieve the order and all pods are ready. Keep the original deployment serving the edge Service during the canary. If a regular client fails, the response changes or the default client misses hybrid on the candidate, stop before promotion.
2. Start a stream of verified requests to the edge. Require five consecutive correct baseline responses. Change the edge selector with a Helm upgrade and confirm five consecutive candidate responses.
3. Exercise the promoted edge. Whether the test passes or raises an error, the runner attempts to restore revision 1 using Helm rollback. During a normal rehearsal, the monitor confirms the candidate before issuing rollback. If the monitor cannot establish a starting point for recovery within two seconds, the runner still issues rollback and marks the rehearsal as failed.
4. Verify five consecutive baseline responses on the edge. Check every transition sample for an unexpected result. Run both regular profiles again, confirm the baseline identity and X25519 and check readiness and restart counts. Examine the recovered tail latencies before recommending another rollout.
5. The hybrid-only control cannot connect to the classical baseline. Never move a client that requires hybrid to this rollback target. Retain a compatible recovery endpoint for such clients before planning a real deployment.

If a checkpoint fails, treat the run as a hold. Check the console and per-phase evidence for the last successful step. The disposable cluster is removed on exit even if recovery verification fails. In a hard interruption, identify the exact random cluster name in the run log, check it with `.local/bin/kind get clusters`, then use `.local/bin/kind delete cluster --name NAME --kubeconfig PATH` with that run's dedicated kubeconfig. Remove only the matching transient run directory once the node is gone.
