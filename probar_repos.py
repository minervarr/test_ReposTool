#!/usr/bin/env python3
"""Tests for repos.py against a fake GitHub on localhost. Touches no real service."""
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.environ.get("REPOS_SRC_DIR") or os.path.dirname(os.path.abspath(__file__))  # folder holding repos.py (split: src-repos-tool)
TOKEN = "TESTTOKEN_abc123_not_real"
STATE = {}
CALLS = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-OAuth-Scopes", "repo")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _auth(self):
        return self.headers.get("Authorization") == "Bearer " + TOKEN

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n)) if n else {}

    def do_GET(self):
        CALLS.append(("GET", self.path))
        if not self._auth():
            return self._send(401, {"message": "Bad credentials"})
        if self.path == "/user":
            return self._send(200, {"login": "dueno"})
        if self.path.startswith("/user/repos"):
            return self._send(200, list(STATE.values()))
        self._send(404, {"message": "Not Found"})

    def do_POST(self):
        CALLS.append(("POST", self.path))
        b = self._body()
        if self.path == "/user/repos":
            if b["name"].lower() in STATE:
                return self._send(422, {"message": "exists"})
            STATE[b["name"].lower()] = {"name": b["name"], "private": b["private"],
                                        "description": b.get("description"), "homepage": None,
                                        "archived": False, "owner": {"login": "dueno"},
                                        "auto_init_seen": b.get("auto_init")}
            return self._send(201, STATE[b["name"].lower()])
        self._send(404, {"message": "Not Found"})

    def do_PATCH(self):
        CALLS.append(("PATCH", self.path))
        b = self._body()
        n = self.path.rsplit("/", 1)[1].lower()
        if n not in STATE:
            return self._send(404, {"message": "Not Found"})
        STATE[n].update(b)
        self._send(200, STATE[n])


def run(args, env_extra=None, home=None):
    env = dict(os.environ)
    env["GITHUB_API"] = "http://127.0.0.1:%d" % PORT
    env["HOME"] = home or HOME
    env.pop("GITHUB_TOKEN", None)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, "-I", os.path.join(HERE, "repos.py")] + args,
                          capture_output=True, text=True, env=env, timeout=60)


fails = 0


def check(cond, what):
    global fails
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails += 1


srv = HTTPServer(("127.0.0.1", 0), H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOME = tempfile.mkdtemp()
tmp = tempfile.mkdtemp()
man = os.path.join(tmp, "m.json")

STATE["vieja"] = {"name": "vieja", "private": False, "description": "", "homepage": None,
                  "archived": False, "owner": {"login": "dueno"}}
STATE["ajena"] = {"name": "ajena", "private": False, "description": "x", "homepage": None,
                  "archived": False, "owner": {"login": "dueno"}}
json.dump({"owner": "dueno", "repos": [
    {"name": "vieja", "visibility": "private"},
    {"name": "nueva_privada", "visibility": "private", "crear": True, "description": "d"},
    {"name": "nueva_publica", "visibility": "public", "crear": True},
    {"name": "desactivada", "visibility": "private", "crear": False},
]}, open(man, "w"))
E = {"GITHUB_TOKEN": TOKEN}

# 1. no token at all -> refuses
r = run(["plan", man])
check(r.returncode != 0 and "no token" in r.stderr, "without a token it refuses")

# 2. plan changes nothing
before = json.dumps(STATE, sort_keys=True)
r = run(["plan", man], E)
check(r.returncode == 0 and json.dumps(STATE, sort_keys=True) == before, "plan changes nothing")
check("CREATE   nueva_privada" in r.stdout and "VISIBLE  vieja" in r.stdout, "plan lists the changes")
check("desactivada" not in r.stdout, "crear:false is not created")
check("not in the manifest (never touched): 1" in r.stdout, "unlisted repo is counted, not touched")

# 3. apply without --yes changes nothing
r = run(["apply", man], E)
check(json.dumps(STATE, sort_keys=True) == before, "apply without --yes changes nothing")

# 4. apply --yes, without --allow-public
r = run(["apply", man, "--yes"], E)
check(r.returncode == 0, "apply --yes runs")
check("nueva_privada" in STATE and STATE["nueva_privada"]["private"] is True, "private repo created")
check("nueva_publica" not in STATE, "public creation blocked without --allow-public")
check(STATE["vieja"]["private"] is True, "public -> private allowed without --allow-public")
check(STATE["nueva_privada"].get("auto_init_seen") is False, "created empty (auto_init false)")
check("git remote add origin" in r.stdout, "prints the push commands, does not run them")
check("desactivada" not in STATE, "disabled entry never created")
check(STATE["ajena"]["private"] is False and STATE["ajena"]["description"] == "x", "unlisted repo untouched")

# 5. now allow public
r = run(["apply", man, "--yes", "--allow-public"], E)
check("nueva_publica" in STATE and STATE["nueva_publica"]["private"] is False, "public created with --allow-public")

# 6. idempotent
n = len(CALLS)
r = run(["apply", man, "--yes", "--allow-public"], E)
check("nothing to do" in r.stdout and not any(c[0] in ("POST", "PATCH") for c in CALLS[n:]), "second run does nothing")

# 7. token never printed (any command, any outcome)
outs = [run(["whoami"], E), run(["plan", man], E), run(["apply", man, "--yes"], E),
        run(["export", "--owner", "dueno", "--private", "--out", os.path.join(tmp, "e.json")], E)]
check(all(TOKEN not in o.stdout + o.stderr for o in outs), "token is never printed")
bad = run(["whoami"], {"GITHUB_TOKEN": "otro_token_malo"})
check("otro_token_malo" not in bad.stdout + bad.stderr and bad.returncode != 0, "wrong token: fails, not echoed")

# 8. export round trip
e = json.load(open(os.path.join(tmp, "e.json")))
check({x["name"] for x in e["repos"]} == {"vieja", "ajena", "nueva_privada", "nueva_publica"}, "export lists what exists")
check(all(x["crear"] is False for x in e["repos"]), "export never enables creation")

# 9. token file permissions
os.makedirs(os.path.join(HOME, ".config/minervarr"))
tf = os.path.join(HOME, ".config/minervarr/github_token")
open(tf, "w").write(TOKEN + "\n")
os.chmod(tf, 0o644)
r = run(["whoami"], home=HOME)
check(r.returncode != 0 and "chmod 600" in r.stderr and TOKEN not in r.stderr, "token file with loose mode is refused")
os.chmod(tf, 0o600)
r = run(["whoami"], home=HOME)
check(r.returncode == 0 and "dueno" in r.stdout, "token file with mode 600 works")

# 10. bad manifests
json.dump({"owner": "dueno", "repos": [{"name": "../x", "visibility": "private"}]}, open(man, "w"))
check(run(["plan", man], E).returncode != 0, "bad name rejected")
json.dump({"owner": "dueno", "repos": [{"name": "a", "visibility": "secret"}]}, open(man, "w"))
check(run(["plan", man], E).returncode != 0, "bad visibility rejected")

# 11. there is no delete anywhere
src = open(os.path.join(HERE, "repos.py")).read()
check("DELETE" not in src and '"delete"' not in src.lower().replace("never deletes", ""), "no delete code in repos.py")
check("subprocess" not in src and "os.system" not in src, "repos.py never runs git or any program")

print("\n%d failed" % fails if fails else "\nall passed")
sys.exit(1 if fails else 0)
