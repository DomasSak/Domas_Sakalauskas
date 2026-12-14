#!/usr/bin/env python3
"""Download my Oura Ring data through the Oura API v2.

Run from the project folder:

    python scripts/oura_script.py            # log in if needed, then download
    python scripts/oura_script.py --login    # force a new browser login first

The first run opens a browser: log in to Oura and approve access. The tokens
are kept in .secrets/oura_token.json (never committed), so later runs need
no login. Each data type is written as it was received to
data/raw/oura/<type>.json, plus data/raw/oura/manifest.json with row counts
and checksums.

Settings come from config.json ("oura" section). The app's client ID and
secret come from .env (see .env.example). Standard library only.
"""

import argparse
import base64
import hashlib
import http.client
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "TomasSlizius-FF2026-project/1.0"

# The base URLs can be overridden only so that tests can use a fake server.
API_BASE = os.environ.get("OURA_API_BASE", "https://api.ouraring.com")
AUTHORIZE_URL = os.environ.get("OURA_AUTHORIZE_URL", "https://cloud.ouraring.com/oauth/authorize")
TOKEN_URL = API_BASE + "/oauth/token"

# How each endpoint is queried: by date, by date-time (in chunks), or not at all.
DATE_ENDPOINTS = "date"
DATETIME_ENDPOINTS = "datetime"
NO_RANGE = "none"
ENDPOINT_KIND = {
    "heartrate": DATETIME_ENDPOINTS,
    "ring_battery_level": DATETIME_ENDPOINTS,
    "ring_configuration": NO_RANGE,
}


class ApiError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body


# ---------------------------------------------------------------- settings


def load_env(path):
    """Read KEY=VALUE lines from a .env file into os.environ (no overwrite)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config():
    with open(ROOT / "config.json", encoding="utf-8") as f:
        cfg = json.load(f)["oura"]
    cfg["start_date"] = date.fromisoformat(cfg["start_date"])
    cfg["end_date"] = date.fromisoformat(cfg["end_date"]) if cfg.get("end_date") else date.today()
    return cfg


def require_env(name):
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Missing {name}. Copy .env.example to .env and fill it in (see README).")
    return value


# ------------------------------------------------------------------- OAuth2


def token_path():
    return ROOT / ".secrets" / "oura_token.json"


def save_token(tok):
    path = token_path()
    path.parent.mkdir(exist_ok=True)
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 0))
    path.write_text(json.dumps(tok, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return tok


def post_token(fields):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        with e:                                         # close the error response too
            body = e.read().decode(errors="replace")
        raise ApiError(e.code, body) from None


def browser_login(client_id, client_secret, redirect_uri, scopes):
    """Authorization-code flow with PKCE, catching the redirect on localhost."""
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(24)
    query = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if scopes:  # no scope list = ask for every scope the Oura app has switched on
        query["scope"] = " ".join(scopes)
    url = AUTHORIZE_URL + "?" + urllib.parse.urlencode(query)

    redirect = urllib.parse.urlparse(redirect_uri)
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != redirect.path:
                self.send_response(404)
                self.end_headers()
                return
            result.update(urllib.parse.parse_qs(parsed.query))
            ok = "code" in result
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Oura access granted. You can close this tab." if ok else "Oura login failed. See the terminal."
            self.wfile.write(f"<h2>{msg}</h2>".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer((redirect.hostname, redirect.port or 80), Handler)
    server.timeout = 1
    print("Opening the Oura login page in your browser. If it does not open, paste this URL:\n")
    print("  " + url + "\n")
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()

    deadline = time.time() + 300
    while not result and time.time() < deadline:
        server.handle_request()
    server.server_close()

    if not result:
        sys.exit("No answer from the Oura login page within 5 minutes.")
    if "error" in result:
        sys.exit(f"Oura login was refused: {result['error'][0]}")
    if result.get("state", [None])[0] != state:
        sys.exit("Login answer had the wrong state value; stopping for safety.")

    tok = post_token({
        "grant_type": "authorization_code",
        "code": result["code"][0],
        "redirect_uri": redirect_uri,
        "client_id": client_id,
        "client_secret": client_secret,
        "code_verifier": verifier,
    })
    print("Logged in to Oura.")
    return save_token(tok)


def refresh(tok, client_id, client_secret):
    new = post_token({
        "grant_type": "refresh_token",
        "refresh_token": tok["refresh_token"],
        "client_id": client_id,
        "client_secret": client_secret,
    })
    return save_token(new)


class Session:
    """Holds the token and refreshes it when it expires."""

    def __init__(self, cfg, force_login=False):
        self.client_id = require_env("OURA_CLIENT_ID")
        self.client_secret = require_env("OURA_CLIENT_SECRET")
        self.redirect_uri = os.environ.get("OURA_REDIRECT_URI", "http://localhost:8765/callback")
        self.scopes = cfg.get("scopes") or []
        self.tok = None
        if not force_login and token_path().exists():
            self.tok = json.loads(token_path().read_text(encoding="utf-8"))
        if self.tok is None:
            self.login()
        elif self.tok.get("expires_at", 0) - time.time() < 3600:
            self.refresh_or_login()

    def login(self):
        self.tok = browser_login(self.client_id, self.client_secret, self.redirect_uri, self.scopes)

    def refresh_or_login(self):
        try:
            self.tok = refresh(self.tok, self.client_id, self.client_secret)
        except (ApiError, KeyError):
            print("Saved login has expired; logging in again.")
            self.login()

    def get(self, path, params):
        """GET one page of JSON, retrying on rate limits and server errors."""
        url = API_BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        refreshed = False
        for attempt in range(8):
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + self.tok["access_token"],
                "User-Agent": USER_AGENT,
            })
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                with e:                                 # close the error response too
                    body = e.read().decode(errors="replace")
                if e.code == 429:
                    wait = int(e.headers.get("Retry-After") or 60)
                    print(f"    rate limited, waiting {wait} s")
                    time.sleep(wait)
                elif e.code == 401 and not refreshed:
                    refreshed = True
                    self.refresh_or_login()
                elif e.code >= 500:
                    time.sleep(2 ** attempt)
                else:
                    raise ApiError(e.code, body) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
                # Network trouble: no connection, or a download that stalled halfway. Wait, retry.
                wait = min(2 ** attempt, 60)
                print(f"    network problem ({type(e).__name__}), retrying in {wait} s")
                time.sleep(wait)
        raise ApiError(0, f"gave up after repeated failures: {url}")


# ---------------------------------------------------------------- download


def fetch_pages(session, path, params):
    rows, params = [], dict(params)
    while True:
        page = session.get(path, params)
        rows.extend(page.get("data", []))
        token = page.get("next_token")
        if not token:
            return rows
        params["next_token"] = token


def fetch_endpoint(session, name, start, end, chunk_days):
    path = f"/v2/usercollection/{name}"
    kind = ENDPOINT_KIND.get(name, DATE_ENDPOINTS)
    if kind == NO_RANGE:
        return fetch_pages(session, path, {}), {}
    if kind == DATE_ENDPOINTS:
        # end_date is sent one day later so that the last day is surely included.
        params = {"start_date": start.isoformat(), "end_date": (end + timedelta(days=1)).isoformat()}
        return fetch_pages(session, path, params), params
    # Date-time endpoints: the API wants short ranges, so ask in chunks.
    rows = []
    t0 = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
    t_end = datetime(end.year, end.month, end.day, tzinfo=timezone.utc) + timedelta(days=1)
    while t0 < t_end:
        t1 = min(t0 + timedelta(days=chunk_days), t_end)
        rows.extend(fetch_pages(session, path, {
            "start_datetime": t0.isoformat(), "end_datetime": t1.isoformat(),
        }))
        t0 = t1
    return rows, {"start_datetime": start.isoformat(), "end_datetime": t_end.date().isoformat(),
                  "chunk_days": chunk_days}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--login", action="store_true", help="log in again even if a saved login exists")
    parser.add_argument("--only", nargs="+", metavar="TYPE", help="download only these data types")
    args = parser.parse_args(argv)

    load_env(ROOT / ".env")
    cfg = load_config()
    out_dir = ROOT / cfg["raw_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    endpoints = args.only or cfg["endpoints"]
    start, end = cfg["start_date"], cfg["end_date"]

    session = Session(cfg, force_login=args.login)
    print(f"Downloading {len(endpoints)} data types, {start} to {end}, into {out_dir.relative_to(ROOT)}/")

    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest.update({"source": API_BASE + "/v2/usercollection", "start_date": start.isoformat(),
                     "end_date": end.isoformat()})
    manifest.setdefault("files", {})

    failed = 0
    for name in endpoints:
        print(f"  {name} ...", end=" ", flush=True)
        try:
            rows, params = fetch_endpoint(session, name, start, end, cfg["datetime_chunk_days"])
        except ApiError as e:
            # 403 = scope not granted or no membership; 404/400 = type not available.
            print(f"skipped ({e})")
            manifest["files"][name] = {"status": f"skipped: HTTP {e.status}"}
            failed += 1
            continue
        doc = {
            "endpoint": f"/v2/usercollection/{name}",
            "request": params,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(rows),
            "data": rows,
        }
        text = json.dumps(doc, indent=1, ensure_ascii=False)
        (out_dir / f"{name}.json").write_text(text, encoding="utf-8")
        manifest["files"][name] = {
            "status": "ok",
            "file": f"{name}.json",
            "rows": len(rows),
            "fetched_at": doc["fetched_at"],
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        }
        print(f"{len(rows)} rows")

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done. {len(endpoints) - failed} saved, {failed} skipped. See {manifest_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
