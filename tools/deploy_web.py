"""[designed: owner, 2026-12-25, #1130; T399] Build the web app and put it on the owner's Cloudflare account, in one command (docs/web-app.md).

    CLOUDFLARE_API_TOKEN=... python tools/deploy_web.py [--name goal2] [--out dist/web] [--no-build]

The app's files become the static files of the Worker `--name`, with tools/cloudflare/site.js beside them for GOAL.DAT, which that script reads from the
private bucket of the same name. The bucket is made when it is missing and never written to: the owner uploads GOAL.DAT there, and it stays over every
later deployment. Only files that Cloudflare does not have yet are sent. The token is read from the environment and never shown; an account id is needed
(CLOUDFLARE_ACCOUNT_ID) only when the token reaches more than one account.

[confirmed: developers.cloudflare.com/workers/static-assets/direct-upload, read 2026-12-25; the first deployment, 2026-12-25] the calls and their order.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import build_web  # noqa: E402

API = "https://api.cloudflare.com/client/v4"
SITE = ROOT / "tools" / "cloudflare" / "site.js"
COMPATIBILITY = "2026-12-17"        # the Workers runtime's behaviour of that day, whatever day it is deployed
REQUEST = 6_000_000                 # bytes of files in one upload request; a larger file has a request of its own
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
         ".json": "application/json", ".wasm": "application/wasm", ".zip": "application/zip", ".ttf": "font/ttf", ".wav": "audio/wav"}


class Refused(SystemExit):
    """Cloudflare's own refusal, or a folder that must not go out."""


def multipart(parts):
    """(content type, body) of [(name, file name, content type, bytes)]."""
    line = uuid.uuid4().hex
    body = b"".join(f'--{line}\r\nContent-Disposition: form-data; name="{name}"; filename="{file}"\r\nContent-Type: {kind}\r\n\r\n'.encode() + data + b"\r\n"
                    for name, file, kind, data in parts)
    return f"multipart/form-data; boundary={line}", body + f"--{line}--\r\n".encode()


def files(folder):
    """{path on the site: (hash, bytes)} of the app's folder. No original file goes out (rule 14), and no file of a kind the app does not have."""
    from check_premerge import FORBIDDEN
    found = {}
    for path in sorted(Path(folder).rglob("*")):
        if not path.is_file():
            continue
        if path.name.upper() == "GOAL.DAT" or path.suffix.lower() in FORBIDDEN or path.suffix.lower() not in TYPES:
            raise Refused(f"{path} does not belong to the web app: nothing was sent")
        data = path.read_bytes()
        found["/" + path.relative_to(folder).as_posix()] = (hashlib.sha256(data).hexdigest()[:32], data)
    if "/index.html" not in found:
        raise Refused(f"{folder} is not a web app folder")
    return found


class Cloudflare:
    def __init__(self, token, account=None):
        self.token = token
        self.account = account or self._only_account()

    def ask(self, method, path, body=None, *, form=None, token=None):
        kind, data = form if form else ("application/json", None if body is None else json.dumps(body).encode())
        request = urllib.request.Request(API + path, data=data, method=method, headers={"Authorization": f"Bearer {token or self.token}", "Content-Type": kind})
        try:
            with urllib.request.urlopen(request, timeout=300) as reply:
                return json.loads(reply.read())["result"]
        except urllib.error.HTTPError as error:
            try:
                why = "; ".join(row["message"] for row in json.loads(error.read())["errors"])
            except (ValueError, KeyError, TypeError):
                why = error.reason
            raise Refused(f"Cloudflare refused {method} {path.replace(self.account, '…') if getattr(self, 'account', None) else path} ({error.code}): {why}") from None

    def _only_account(self):
        accounts = self.ask("GET", "/accounts")
        if len(accounts) != 1:
            raise Refused(f"the token reaches {len(accounts)} accounts: name one in CLOUDFLARE_ACCOUNT_ID")
        return accounts[0]["id"]

    def upload(self, name, site):
        """Send the files that Cloudflare does not have; the ticket that stands for all of them."""
        base = f"/accounts/{self.account}/workers"
        session = self.ask("POST", f"{base}/scripts/{name}/assets-upload-session",
                           {"manifest": {path: {"hash": key, "size": len(data)} for path, (key, data) in site.items()}})
        by_hash = {key: (path, data) for path, (key, data) in site.items()}
        ticket, wanted = session["jwt"], [key for bucket in session.get("buckets") or [] for key in bucket]
        requests, size = [[]], 0
        for key in wanted:
            if requests[-1] and size + len(by_hash[key][1]) > REQUEST:
                requests.append([])
                size = 0
            requests[-1].append(key)
            size += len(by_hash[key][1])
        for keys in filter(None, requests):
            parts = [(key, key, TYPES[Path(by_hash[key][0]).suffix], base64.b64encode(by_hash[key][1])) for key in keys]
            ticket = (self.ask("POST", f"{base}/assets/upload?base64=true", form=multipart(parts), token=session["jwt"]) or {}).get("jwt", ticket)
        if wanted and ticket == session["jwt"]:
            raise Refused("Cloudflare did not confirm the uploaded files; run this again")
        return ticket, len(wanted)

    def bucket(self, name):
        base = f"/accounts/{self.account}/r2/buckets"
        if name not in {row["name"] for row in self.ask("GET", base)["buckets"]}:
            self.ask("POST", base, {"name": name})

    def deploy(self, name, ticket):
        """The new version, live at once; its address."""
        base = f"/accounts/{self.account}/workers"
        metadata = {"main_module": "site.js", "compatibility_date": COMPATIBILITY, "bindings": [{"type": "r2_bucket", "name": "DATA", "bucket_name": name}],
                    "assets": {"jwt": ticket, "config": {"html_handling": "auto-trailing-slash", "not_found_handling": "none"}}}
        self.ask("PUT", f"{base}/scripts/{name}", form=multipart([("metadata", "metadata.json", "application/json", json.dumps(metadata).encode()),
                                                                 ("site.js", "site.js", "application/javascript+module", SITE.read_bytes())]))
        self.ask("POST", f"{base}/scripts/{name}/subdomain", {"enabled": True, "previews_enabled": False})
        return f"https://{name}.{self.ask('GET', f'{base}/subdomain')['subdomain']}.workers.dev/"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="goal2")
    parser.add_argument("--out", default=build_web.OUT)
    parser.add_argument("--no-build", action="store_true", help="send the folder as it is")
    args = parser.parse_args(argv)
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not token:
        raise Refused("put a Cloudflare API token into CLOUDFLARE_API_TOKEN first (docs/web-app.md says which)")
    site = files(args.out if args.no_build else build_web.build(args.out))
    cloudflare = Cloudflare(token, os.environ.get("CLOUDFLARE_ACCOUNT_ID"))
    cloudflare.bucket(args.name)
    ticket, sent = cloudflare.upload(args.name, site)
    print(f"{len(site)} files, {sent} of them new\n{cloudflare.deploy(args.name, ticket)}")


if __name__ == "__main__":
    main()
