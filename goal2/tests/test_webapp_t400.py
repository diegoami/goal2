"""T400 (#1130, the owner's playtest of 2026-12-26): a bar's blocks stay apart at every size of the browser's window."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
import build_web  # noqa: E402
from goal2.tests.test_webapp_t393 import no_browser  # noqa: E402


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Bars(unittest.TestCase):
    def test_every_block_is_seen_at_every_window_size(self):
        reason = no_browser()
        if reason:
            self.skipTest(reason)
        with tempfile.TemporaryDirectory() as folder:
            web = Path(folder)
            for path in (ROOT / "goal2" / "webapp" / "static").iterdir():
                shutil.copy(path, web)
            shutil.copy(ROOT / "goal2/ui/fonts" / build_web.FONT, web)
            (web / "panels.json").write_text(json.dumps(build_web.sheets()), encoding="utf8")
            (web / "theme.css").write_text(build_web.theme_css(), encoding="utf8")
            (web / "index.html").write_text('<!doctype html><link rel="stylesheet" href="theme.css"><link rel="stylesheet" href="style.css"><main id="page"></main>')
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=folder))
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                run = subprocess.run(["node", str(Path(__file__).with_name("web_bars_t400.cjs")), f"http://127.0.0.1:{httpd.server_port}/"], capture_output=True, text=True, timeout=120)
            finally:
                httpd.shutdown()
                httpd.server_close()
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = json.loads(run.stdout)
        self.assertEqual(len(rows), 80)
        for size, blocks, narrowest, widest, gaps in rows:
            with self.subTest(size=size):
                self.assertEqual(blocks, 25)
                self.assertLessEqual(widest - narrowest, 2)
                self.assertLessEqual(max(gaps) - min(gaps), 1)


if __name__ == "__main__":
    unittest.main()
