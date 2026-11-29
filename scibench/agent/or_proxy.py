"""Local pass-through to OpenRouter's Anthropic-compatible API that pins one provider.

The trial runs the same `claude -p` harness; only ANTHROPIC_BASE_URL points here. Every POST body
gets provider = {"order": [PROVIDER], "allow_fallbacks": false}, so a run is served by that
provider or fails. Each response's generation id is logged, so the serving provider can be read
back from OpenRouter's /generation API afterwards.

  python -m scibench.agent.or_proxy <port> <provider> <log.jsonl>     (OPENROUTER_API_KEY in env)
"""

from __future__ import annotations

import http.client
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = "openrouter.ai"
KEY = os.environ.get("OPENROUTER_API_KEY", "")
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _forward(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        model = None
        if body and method == "POST":
            try:
                d = json.loads(body)
                d["provider"] = {"order": [self.server.provider], "allow_fallbacks": False}
                model = d.get("model")
                body = json.dumps(d).encode()
            except json.JSONDecodeError:
                pass
        hdr = {
            k: v
            for k, v in self.headers.items()
            if k.lower()
            not in ("host", "content-length", "authorization", "x-api-key", "connection", "accept-encoding")
        }
        hdr["Authorization"] = f"Bearer {KEY}"
        hdr["Content-Length"] = str(len(body))
        c = http.client.HTTPSConnection(UPSTREAM, timeout=600)
        path = "/api" + self.path
        c.request(method, path, body=body, headers=hdr)
        r = c.getresponse()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ("transfer-encoding", "connection", "content-length", "content-encoding"):
                self.send_header(k, v)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        gen_ids = {v for k, v in r.getheaders() if k.lower() == "x-generation-id"}
        err = b""
        while True:
            chunk = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
            if not chunk:
                break
            for m in re.finditer(rb'"id"\s*:\s*"(gen-[^"]+)"', chunk):
                gen_ids.add(m.group(1).decode())
            if r.status >= 400 and len(err) < 2000:
                err += chunk
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()
        with LOCK, open(self.server.log, "a") as f:
            f.write(
                json.dumps(
                    {
                        "t": time.time(),
                        "path": self.path,
                        "status": r.status,
                        "model": model,
                        "provider_pinned": self.server.provider,
                        "gen_ids": sorted(gen_ids),
                        **({"error": err[:2000].decode(errors="replace")} if err else {}),
                    }
                )
                + "\n"
            )

    def do_POST(self):
        self._forward("POST")

    def do_GET(self):
        self._forward("GET")


def serve(port, provider, log):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    s.provider, s.log = provider, log
    s.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]), sys.argv[2], sys.argv[3])
