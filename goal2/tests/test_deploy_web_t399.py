"""T399 (#1130): the web app's deployment, against a stand-in for Cloudflare's API that keeps what it is sent."""
import base64
from contextlib import redirect_stdout
from email import message_from_bytes
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
import deploy_web  # noqa: E402

FILES = {"index.html": b"<!doctype html>", "app.js": b"1;", "pyodide/pyodide.asm.wasm": b"\0asm" + bytes(range(256)) * 40, "goal2.zip": b"PK", "kick.wav": b"RIFF"}


class Account:
    """One Cloudflare account: its buckets, the files it has, its Workers, and the requests it got."""
    def __init__(self):
        self.accounts, self.buckets, self.held, self.workers, self.asked, self.refuse, self.unconfirmed = [{"id": "abc"}], {"other": {}}, {}, {}, [], None, False

    def answer(self, method, path, token, kind, body):
        self.asked.append((method, path))
        if self.refuse and path.startswith(self.refuse):
            return 403, None, "Authentication error"
        if token != ("ticket" if "/assets/upload" in path else "secret"):
            return 401, None, "wrong token"
        if path == "/accounts":
            return 200, self.accounts, None
        if path == "/accounts/abc/r2/buckets":
            if method == "POST":
                self.buckets[json.loads(body)["name"]] = {}
            return 200, {"buckets": [{"name": name} for name in self.buckets]}, None
        if path == "/accounts/abc/workers/scripts/goal2/assets-upload-session":
            self.manifest = json.loads(body)["manifest"]
            missing = [row["hash"] for row in self.manifest.values() if row["hash"] not in self.held]
            return 200, {"jwt": "ticket" if missing else "complete", "buckets": [missing[:2], missing[2:]] if missing else []}, None
        parts = {}
        if kind.startswith("multipart/form-data"):
            for part in message_from_bytes(f"Content-Type: {kind}\r\n\r\n".encode() + body).get_payload():
                parts[part.get_param("name", header="content-disposition")] = (part.get_content_type(), part.get_payload(decode=True))
        if path == "/accounts/abc/workers/assets/upload?base64=true":
            self.held |= {name: (what, base64.b64decode(data)) for name, (what, data) in parts.items()}
            whole = all(row["hash"] in self.held for row in self.manifest.values()) and not self.unconfirmed
            return (201, {"jwt": "complete"}, None) if whole else (202, {}, None)
        if path == "/accounts/abc/workers/scripts/goal2" and method == "PUT":
            self.workers["goal2"] = {"metadata": json.loads(parts["metadata"][1]), "site.js": parts["site.js"], "files": dict(self.manifest)}
            return 200, {"id": "goal2"}, None
        if path == "/accounts/abc/workers/scripts/goal2/subdomain":
            self.workers["goal2"]["address"] = json.loads(body)
            return 200, {}, None
        if path == "/accounts/abc/workers/subdomain":
            return 200, {"subdomain": "somebody"}, None
        return 404, None, "no such route"


class Deploy(unittest.TestCase):
    def setUp(self):
        self.account = account = Account()

        class Handler(BaseHTTPRequestHandler):
            def do(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                code, result, error = account.answer(self.command, self.path, self.headers["Authorization"].removeprefix("Bearer "), self.headers.get("Content-Type", ""), body)
                raw = json.dumps({"success": error is None, "result": result, "errors": [{"message": error}] if error else []}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = do_PUT = do

            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        for name, data in FILES.items():
            (self.folder / name).parent.mkdir(exist_ok=True)
            (self.folder / name).write_bytes(data)
        for patched in (patch.object(deploy_web, "API", f"http://127.0.0.1:{server.server_port}"),
                        patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": "secret", "no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"})):
            patched.start()
            self.addCleanup(patched.stop)
        os.environ.pop("CLOUDFLARE_ACCOUNT_ID", None)

    def run_it(self, *arguments):
        said = io.StringIO()
        with redirect_stdout(said):
            deploy_web.main(["--no-build", "--out", str(self.folder), *arguments])
        self.assertNotIn("secret", said.getvalue())
        return said.getvalue()

    def refusal(self, *arguments):
        with self.assertRaises(SystemExit) as caught:
            self.run_it(*arguments)
        self.assertNotIn("secret", str(caught.exception))
        return str(caught.exception)

    def test_every_file_arrives_with_its_kind_and_the_worker_serves_them(self):
        said = self.run_it()
        self.assertIn("5 files, 5 of them new\nhttps://goal2.somebody.workers.dev/", said)
        worker = self.account.workers["goal2"]
        self.assertEqual({path: self.account.held[row["hash"]][1] for path, row in worker["files"].items()}, {"/" + name: data for name, data in FILES.items()})
        self.assertEqual([row["size"] for row in worker["files"].values()], [len(FILES[path[1:]]) for path in worker["files"]])
        self.assertEqual(self.account.held[worker["files"]["/pyodide/pyodide.asm.wasm"]["hash"]][0], "application/wasm")
        self.assertEqual((worker["metadata"]["assets"]["jwt"], worker["metadata"]["bindings"]), ("complete", [{"type": "r2_bucket", "name": "DATA", "bucket_name": "goal2"}]))
        self.assertEqual((worker["site.js"], worker["address"]["enabled"]), (("application/javascript+module", deploy_web.SITE.read_bytes()), True))

    def test_a_second_run_sends_what_changed_and_leaves_the_bucket(self):
        self.run_it()
        self.account.buckets["goal2"]["GOAL.DAT"] = "the owner's"
        self.account.asked.clear()
        self.assertIn("5 files, 0 of them new", self.run_it())
        self.assertNotIn("POST", [method for method, path in self.account.asked if "/r2/" in path])
        self.assertEqual(self.account.buckets["goal2"], {"GOAL.DAT": "the owner's"})
        (self.folder / "app.js").write_bytes(b"2;")
        self.assertIn("5 files, 1 of them new", self.run_it())

    def test_a_large_file_has_a_request_of_its_own(self):
        with patch.object(deploy_web, "REQUEST", 100):
            self.run_it()
        self.assertEqual(sum("/assets/upload?" in path for _, path in self.account.asked), 2)       # the four small ones, then the runtime
        self.assertEqual(len(self.account.held), 5)

    def test_no_original_file_and_no_stranger_goes_out(self):
        for name in ("GOAL.DAT", "goal.dat", "pyodide/GOAL.EXE", "notes.sav", "token.env"):
            with self.subTest(name=name):
                (self.folder / name).write_bytes(b"x")
                self.assertIn("nothing was sent", self.refusal())
                (self.folder / name).unlink()
        (self.folder / "index.html").unlink()
        self.assertIn("not a web app folder", self.refusal())
        self.assertEqual(self.account.asked, [])

    def test_cloudflares_refusals_are_said_and_nothing_goes_live(self):
        self.account.refuse = "/accounts/abc/r2"
        self.assertIn("(403): Authentication error", self.refusal())
        self.account.refuse, self.account.unconfirmed = None, True
        self.assertIn("did not confirm", self.refusal())
        self.assertEqual(self.account.workers, {})
        self.account.accounts.append({"id": "def"})
        self.assertIn("reaches 2 accounts", self.refusal())
        with patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": ""}):
            self.assertIn("CLOUDFLARE_API_TOKEN", self.refusal())


@unittest.skipUnless(shutil.which("node"), "needs node")
class Site(unittest.TestCase):
    def test_the_worker_answers_for_goal_dat_alone(self):
        code = """import site from %s;
const env = kept => ({ DATA: { get: async name => kept && name === "GOAL.DAT" ? { body: "the file", httpEtag: '"1"' } : null } });
const ask = async (path, kept, method = "GET") => { const reply = await site.fetch(new Request("https://x.example" + path, { method }), env(kept)); return [reply.status, await reply.text(), reply.headers.get("cache-control")]; };
console.log(JSON.stringify([await ask("/GOAL.DAT", true), await ask("/GOAL.DAT", false), await ask("/goal2/GOAL.DAT", true), await ask("/other", true), await ask("/GOAL.DAT", true, "PUT")]));"""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(deploy_web.SITE, Path(folder) / "site.mjs")
            (Path(folder) / "try.mjs").write_text(code % '"./site.mjs"')
            run = subprocess.run(["node", str(Path(folder) / "try.mjs")], capture_output=True, text=True, timeout=60)
        missing = [404, "Not found", None]
        self.assertEqual(json.loads(run.stdout or "null"), [[200, "the file", "no-cache"], missing, missing, missing, missing], run.stderr)


if __name__ == "__main__":
    unittest.main()
