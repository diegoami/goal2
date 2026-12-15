"""[designed: T339, found under #1059] A function a test runs in the PyPy child must live in a module the child can import.

[measured: 2026-12-14] `test_prematch_marks_t312.Stops` named a function of its own module, which needs PySide6 at import
(`requires.require(modules=("PySide6",))`). The child runs under PyPy, which has no PySide6, so it imported the module,
raised the module's skip and sent it back: the test was reported "skipped" and the engine-side proof never ran, here or in
CI. This reads every test file's `pypy_engine.call/start` targets and fails when the target's module imports PySide6 or
requires it at module level. Its limit: a module the target imports in turn is not followed.
"""
import ast
from pathlib import Path
import unittest

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parents[1]


def _is_pypy_engine_call(node):
    func = node.func
    return (isinstance(func, ast.Attribute) and func.attr in ("call", "start")
            and isinstance(func.value, ast.Name) and func.value.id == "pypy_engine")


def _mentions_dunder_name(node):
    return any(isinstance(n, ast.Name) and n.id == "__name__" for n in ast.walk(node))


def _string_start(node):
    """The leading constant text of a target expression, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        return node.values[0].value
    return None


# [designed: T344, #1120; milestone review #1117] A call whose first argument is not a literal (a name, a call, an expression on
# another module's function) cannot be read from the syntax. Each is resolved here by hand, to the modules the child imports for
# it, keyed by the test file and the argument's source; a new one fails the guard until someone resolves it, and an entry whose
# call is gone fails too. [derived: reading, 2026-12-15]
BY_HAND = {
    ("test_campaign_competitive_match.py", "target()"):
        ("goal2.game.competitive_match", "goal2.game.watched_match"),         # the string `target()` returns, line 38
    ("test_port_route_t151.py", "target"):
        ("goal2.tests.pypy_engine", "goal2.game.competitive_match"),          # `self.both(...)`'s two callers
    ("test_stopped_snapshot_t170ae.py", "direct.__module__ + ':direct'"):
        ("goal2.tests.test_native_driver_actual_t170ac",),                    # `direct`, imported from there
}


def scan(path):
    """What `path` asks the PyPy child to import: (the targets named by a literal or by `__name__`: (the text, the file); the
    call sites that name no readable target: (the file's name, the first argument's source))."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    resolved, unresolved = [], []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and _is_pypy_engine_call(node) and node.args):
            continue
        first = node.args[0]
        if _mentions_dunder_name(first):
            resolved.append(("__name__ (this module)", path))
            continue
        text = _string_start(first)
        if text and ":" in text:
            resolved.append((text, ROOT / (text.split(":", 1)[0].replace(".", "/") + ".py")))
        else:
            unresolved.append((path.name, ast.unparse(first)))
    return resolved, unresolved


def targets(path):
    """The readable targets of `path`: (the target text, the file)."""
    return scan(path)[0]


def _import_time_nodes(statements):
    """The nodes that run when a module is imported: not the bodies of functions."""
    for stmt in statements:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        yield stmt
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                yield from _import_time_nodes([child])


def needs_pyside6_at_import(path):
    """Whether a module's own import-time statements import or require PySide6."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in _import_time_nodes(tree.body):
        if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "PySide6" for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "PySide6":
            return True
        if isinstance(node, ast.Expr) and any(isinstance(n, ast.Constant) and n.value == "PySide6"
                                               for n in ast.walk(node)):
            return True   # requires.require(modules=("PySide6",)) at module level
    return False


class ChildTargets(unittest.TestCase):
    def test_no_pypy_child_target_lives_in_a_module_that_needs_pyside6(self):
        checked, bad, unreadable, seen = 0, [], [], set()
        for path in sorted(TESTS.glob("*.py")):
            resolved, unresolved = scan(path)
            for text, file in resolved:
                checked += 1
                if file.exists() and needs_pyside6_at_import(file):
                    bad.append(f"{path.name} runs {text} in the PyPy child, but {file.name} needs PySide6 at import "
                               "(the child has none: the test is skipped and never runs)")
            for key in unresolved:
                seen.add(key)
                if key not in BY_HAND:
                    unreadable.append(f"{key[0]}: pypy_engine.call/start({key[1]}, ...) names a target this guard cannot read; "
                                      "resolve it in BY_HAND")
                    continue
                for module in BY_HAND[key]:
                    checked += 1
                    file = ROOT / (module.replace(".", "/") + ".py")
                    self.assertTrue(file.exists(), f"BY_HAND names {module}, which is not a module")
                    if needs_pyside6_at_import(file):
                        bad.append(f"{key[0]} runs {module} in the PyPy child, but it needs PySide6 at import")
        self.assertGreater(checked, 100, "the scan found the child targets")
        self.assertEqual(unreadable, [], "a call site the guard cannot see is not a guarded one")
        self.assertEqual(sorted(set(BY_HAND) - seen), [], "BY_HAND names a call that is no longer there")
        self.assertEqual(bad, [])

    def test_a_target_the_scan_cannot_read_is_reported_not_skipped(self):
        """The detector: a literal and `__name__` are read; a name, a call and an expression on another module are not."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "t.py"
            path.write_text("pypy_engine.call('goal2.a.b:c', 1)\npypy_engine.start(__name__ + ':f')\n"
                            "pypy_engine.call(target, 1)\npypy_engine.call(target(), 2)\n"
                            "pypy_engine.call(direct.__module__ + ':direct')\npypy_engine.call(f'goal2.x:{n}')\n")
            resolved, unresolved = scan(path)
        self.assertEqual([text for text, _ in resolved],
                         ["goal2.a.b:c", "__name__ (this module)", "goal2.x:"])
        self.assertEqual([source for _, source in unresolved], ["target", "target()", "direct.__module__ + ':direct'"])

    def test_the_scan_sees_a_target_that_needs_pyside6(self):
        """The detector itself: a module with a module-level require of PySide6 is flagged; one without is not."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            qt = Path(folder) / "qt.py"
            qt.write_text('from goal2.tests import requires\nrequires.require(modules=("PySide6",))\n')
            imp = Path(folder) / "imp.py"
            imp.write_text("from PySide6.QtCore import Qt\n")
            plain = Path(folder) / "plain.py"
            plain.write_text("def f():\n    from goal2.ui import x\n    import PySide6\n")
            self.assertTrue(needs_pyside6_at_import(qt))
            self.assertTrue(needs_pyside6_at_import(imp))
            self.assertFalse(needs_pyside6_at_import(plain), "an import inside a function is the child's own business")


if __name__ == "__main__":
    unittest.main()
