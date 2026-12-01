"""
PIM Export - local helper for the Vercel front end.
Runs on the user's PC at http://localhost:8765
"""
import json
import os
import re
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import inriver_query_step8 as bot

PORT = 8765
# Add your custom domain here if you don't use *.vercel.app
EXTRA_ALLOWED_ORIGINS = [
    # "https://your-custom-domain.com",
]

JOB = {"id": 0, "series": "", "state": "idle", "step": "", "file": "", "error": "", "started": 0}
LOCK = threading.Lock()


def origin_allowed(origin):
    if not origin:
        return False
    if origin in EXTRA_ALLOWED_ORIGINS:
        return True
    host = urlparse(origin).hostname or ""
    return host.endswith(".vercel.app") or host in ("localhost", "127.0.0.1")


def set_step(msg):
    with LOCK:
        JOB["step"] = msg
    print(f"[{JOB['series']}] {msg}")


def run_job(series):
    try:
        out = bot.run_flow(series, log=set_step)
        with LOCK:
            JOB.update(state="done", step="Done", file=str(out))
        print(f"[{series}] saved -> {out}")
    except Exception as e:
        traceback.print_exc()
        with LOCK:
            JOB.update(state="error", error=(str(e).splitlines() or ["Error"])[0][:300])


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        origin = self.headers.get("Origin", "")
        if origin_allowed(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def _json(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            return self._json(200, {"ok": True})
        if path == "/status":
            with LOCK:
                return self._json(200, dict(JOB))
        if path == "/file":
            # Hands the finished export to the website so the Shot-list
            # Generator can load it straight into Step 1 (no manual upload).
            origin = self.headers.get("Origin", "")
            if origin and not origin_allowed(origin):
                return self._json(403, {"error": "origin not allowed"})
            with LOCK:
                state, fpath = JOB["state"], JOB["file"]
            if state != "done" or not fpath or not os.path.isfile(fpath):
                return self._json(404, {"error": "No finished export yet"})
            with open(fpath, "rb") as fh:
                body = fh.read()
            ctype = ("application/vnd.ms-excel" if fpath.lower().endswith(".xls")
                     else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition",
                             f'attachment; filename="{os.path.basename(fpath)}"')
            self.end_headers()
            self.wfile.write(body)
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/run":
            return self._json(404, {"error": "not found"})
        origin = self.headers.get("Origin", "")
        if origin and not origin_allowed(origin):
            return self._json(403, {"error": "origin not allowed"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._json(400, {"error": "invalid JSON"})
        series = str(data.get("series", "")).strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-_]{1,30}", series):
            return self._json(400, {"error": "Enter a valid Series # (e.g. B1010)"})
        with LOCK:
            if JOB["state"] == "running":
                return self._json(409, {"error": f"Already running {JOB['series']}"})
            JOB.update(id=JOB["id"] + 1, series=series, state="running",
                       step="Starting", file="", error="", started=time.time())
            job = dict(JOB)
        threading.Thread(target=run_job, args=(series,), daemon=True).start()
        self._json(202, job)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"PIM Export helper running on http://localhost:{PORT}")
    print("Keep this window open. Start exports from the website.")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
