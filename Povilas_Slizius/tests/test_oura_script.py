"""Checks of scripts/oura_script.py against a small fake Oura server: browser login
with PKCE, paging, heart rate in date-time chunks, waiting after HTTP 429, retrying a
download cut off halfway, skipping a refused type, and refreshing an expired login.
No network or account needed.
"""

import base64
import hashlib
import importlib.util
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def free_port():
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


class FakeOura:
    """Minimal stand-in for the Oura login page, token URL and API."""

    def __init__(self):
        self.challenge = None
        self.access = None
        self.calls = []          # (endpoint, params) of every API call
        self.limited_once = False
        self.cut_once = False
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body, headers=None):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                url = urllib.parse.urlparse(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
                if url.path == "/authorize":
                    fake.challenge = q["code_challenge"]
                    target = q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "CODE1", "state": q["state"]})
                    self.send_response(302)
                    self.send_header("Location", target)
                    self.end_headers()
                    return
                if not self.headers.get("User-Agent"):
                    return self.reply(403, {"detail": "no user agent"})
                if self.headers.get("Authorization") != f"Bearer {fake.access}":
                    return self.reply(401, {"detail": "bad token"})
                name = url.path.rsplit("/", 1)[-1]
                fake.calls.append((name, q))
                if name == "vO2_max":
                    return self.reply(403, {"detail": "no access"})
                if name == "daily_activity" and not fake.cut_once:
                    # A download that stops halfway: promise 1000 bytes, send 10, hang up.
                    fake.cut_once = True
                    self.send_response(200)
                    self.send_header("Content-Length", "1000")
                    self.end_headers()
                    self.wfile.write(b'{"data": [')
                    self.wfile.flush()
                    self.close_connection = True
                    return
                if name == "daily_readiness" and not fake.limited_once:
                    fake.limited_once = True
                    return self.reply(429, {"detail": "slow down"}, {"Retry-After": "0"})
                if name == "daily_sleep" and "next_token" not in q:
                    return self.reply(200, {"data": [{"day": "2025-11-29"}], "next_token": "PAGE2"})
                if name == "heartrate":
                    return self.reply(200, {"data": [{"bpm": 50, "timestamp": q["start_datetime"]}], "next_token": None})
                return self.reply(200, {"data": [{"day": "2025-11-30", "type": name}], "next_token": None})

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"])).decode()
                f = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}
                if f["grant_type"] == "authorization_code":
                    digest = hashlib.sha256(f["code_verifier"].encode()).digest()
                    if base64.urlsafe_b64encode(digest).decode().rstrip("=") != fake.challenge:
                        return self.reply(400, {"error": "bad PKCE"})
                    fake.access = "ACCESS1"
                    return self.reply(200, {"access_token": "ACCESS1", "refresh_token": "R1", "expires_in": 2592000})
                if f["grant_type"] == "refresh_token" and f["refresh_token"] == "R1":
                    fake.access = "ACCESS2"
                    return self.reply(200, {"access_token": "ACCESS2", "refresh_token": "R2", "expires_in": 2592000})
                return self.reply(400, {"error": "invalid_grant"})

        self.server = ThreadingHTTPServer(("localhost", free_port()), Handler)
        self.url = f"http://localhost:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()                      # release the port and its socket


class FetchOuraTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeOura()
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "scripts").mkdir()
        shutil.copy(PROJECT / "scripts" / "oura_script.py", self.tmp / "scripts")
        cfg = json.loads((PROJECT / "config.json").read_text(encoding="utf-8"))
        cfg["oura"].update(start_date="2025-11-29", end_date="2026-01-31")
        # A fixed list, so the test covers paging, 429, a refused type and chunked heart rate.
        cfg["oura"]["endpoints"] = ["daily_sleep", "sleep", "daily_readiness", "daily_activity", "vO2_max", "heartrate"]
        (self.tmp / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.env = {
            "OURA_API_BASE": self.fake.url,
            "OURA_AUTHORIZE_URL": self.fake.url + "/authorize",
            "OURA_CLIENT_ID": "ID",
            "OURA_CLIENT_SECRET": "SECRET",
            "OURA_REDIRECT_URI": f"http://localhost:{free_port()}/callback",
        }
        self.old_env = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)

    def tearDown(self):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.fake.close()
        shutil.rmtree(self.tmp)

    def load_script(self):
        spec = importlib.util.spec_from_file_location("oura_script_copy", self.tmp / "scripts" / "oura_script.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # Stand-in for the browser: follow the login link, which redirects to the callback.
        def open_in_browser(url):                       # the "browser" follows the login link once
            with urllib.request.urlopen(url) as resp:
                resp.read()
        mod.webbrowser.open = open_in_browser
        return mod

    def run_script(self, *args):
        mod = self.load_script()
        out = sys.stdout
        sys.stdout = open(os.devnull, "w")
        try:
            return mod.main(list(args))
        finally:
            sys.stdout.close()
            sys.stdout = out

    def read(self, name):
        return json.loads((self.tmp / "data" / "raw" / "oura" / f"{name}.json").read_text(encoding="utf-8"))

    def test_full_download(self):
        self.assertEqual(self.run_script(), 0)
        manifest = json.loads((self.tmp / "data/raw/oura/manifest.json").read_text(encoding="utf-8"))

        self.assertEqual(self.read("daily_sleep")["count"], 2, "both pages kept")
        self.assertEqual(self.read("daily_readiness")["count"], 1, "retried after 429")
        self.assertEqual(self.read("daily_activity")["count"], 1, "retried after a download stopped halfway")
        self.assertTrue(manifest["files"]["vO2_max"]["status"].startswith("skipped: HTTP 403"))
        self.assertFalse((self.tmp / "data/raw/oura/vO2_max.json").exists())

        # 2025-11-29 .. 2026-01-31 is 64 days: chunks of 30 + 30 + 4.
        hr_calls = [q for name, q in self.fake.calls if name == "heartrate"]
        self.assertEqual(len(hr_calls), 3)
        self.assertEqual(self.read("heartrate")["count"], 3)

        sleep_q = next(q for name, q in self.fake.calls if name == "sleep")
        self.assertEqual((sleep_q["start_date"], sleep_q["end_date"]), ("2025-11-29", "2026-02-01"))

        saved = json.loads((self.tmp / ".secrets/oura_token.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["access_token"], "ACCESS1")
        text = (self.tmp / "data/raw/oura/sleep.json").read_text(encoding="utf-8")
        self.assertEqual(manifest["files"]["sleep"]["sha256"], hashlib.sha256(text.encode()).hexdigest())

    def test_expired_login_is_refreshed(self):
        self.run_script("--only", "sleep")
        tok_file = self.tmp / ".secrets/oura_token.json"
        tok = json.loads(tok_file.read_text(encoding="utf-8"))
        tok["expires_at"] = 0
        tok_file.write_text(json.dumps(tok), encoding="utf-8")

        self.assertEqual(self.run_script("--only", "sleep"), 0)
        self.assertEqual(json.loads(tok_file.read_text(encoding="utf-8"))["access_token"], "ACCESS2")


if __name__ == "__main__":
    unittest.main()
