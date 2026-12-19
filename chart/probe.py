"""In-cluster TLS client. Each request opens a fresh, verified connection."""
import http.client
import json
import socket
import ssl
import sys
import time


def context(profile):
    ctx = ssl.create_default_context(cafile="/trust/tls.crt")
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    if profile == "classical":
        ctx.set_ecdh_curve("X25519")
    return ctx


def request(ctx, profile, host):
    row = dict(profile=profile, host=host)
    start = time.perf_counter()
    try:
        with socket.create_connection((host, 443), timeout=3) as raw:
            connected = time.perf_counter()
            with ctx.wrap_socket(raw, server_hostname=host) as conn:
                row["handshake_ms"] = round(1000 * (time.perf_counter() - connected), 3)
                row["tls"] = conn.version()
                conn.sendall(f"GET /orders/42 HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
                with http.client.HTTPResponse(conn) as response:
                    response.begin()
                    row.update(status=response.status, group=response.getheader("X-Lab-Group"),
                               slot=response.getheader("X-Lab-Slot"),
                               body_ok=response.read() == b'{"id":42,"status":"ready"}')
    except (OSError, http.client.HTTPException) as exc:
        row["error"] = getattr(exc, "reason", None) or type(exc).__name__
    row["total_ms"] = round(1000 * (time.perf_counter() - start), 3)
    print(json.dumps(row), flush=True)


mode, count = sys.argv[1], int(sys.argv[2])
profiles = ["default", "classical"]
if mode == "strict":
    profiles = ["strict"]
elif mode == "watch":
    profiles = ["default"]
contexts = {p: context(p) for p in profiles}
for i in range(count):
    host = "candidate" if mode == "canary" and i % 10 == 0 else "edge"
    for profile in profiles:
        request(contexts[profile], profile, host)
    if mode == "watch":
        time.sleep(0.05)
