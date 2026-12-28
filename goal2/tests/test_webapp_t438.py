"""T438: the web app's loading screen says which step it is waiting for, and for how long."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
import unittest

from goal2.tests import requires
from goal2.tests.test_webapp_t393 import build_web, no_browser

SLOW = 3        # seconds the game's archive is held back, so the first step lasts long enough to count


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Loading(unittest.TestCase):
    """The page in Chromium (about a minute)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        out = build_web.build(Path(temporary.name) / "web")
        httpd = build_web.server(out, goal_dat=requires.CACHE / "GOAL.DAT")

        class Slow(httpd.RequestHandlerClass):
            def do_GET(self):
                if self.path == "/goal2.zip":
                    time.sleep(SLOW)
                super().do_GET()

        httpd.RequestHandlerClass = Slow
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(Path(__file__).with_name("web_loading_t438.cjs")), f"http://127.0.0.1:{httpd.server_port}/",
                              *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])], capture_output=True, text=True, timeout=300)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_three_steps_come_in_order(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])
        steps = [line.rsplit(": ", 1)[0] for line in self.seen["lines"] if re.match(r"\d/3 ", line)]
        self.assertEqual(list(dict.fromkeys(steps)), ["1/3 loading Python and the game (longest on a first visit)",
                                                      "2/3 unpacking the game", "3/3 starting the game"])

    def test_the_seconds_count_while_a_step_lasts(self):
        first = [int(line.rsplit(": ", 1)[1].split()[0]) for line in self.seen["lines"] if line.startswith("1/3 ")]
        self.assertGreaterEqual(max(first), SLOW - 1, self.seen["lines"])
        self.assertEqual(first, sorted(first))


if __name__ == "__main__":
    unittest.main()
