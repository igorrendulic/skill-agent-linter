import os
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import check


RUFF = ([shutil.which("ruff")] if shutil.which("ruff") else
        [sys.executable, "-m", "ruff"] if importlib.util.find_spec("ruff") else None)


@unittest.skipUnless(RUFF, "Install requirements-dev.txt to run real Ruff checks")
class RuffIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {"AGENT_LINTER_CACHE": self.temp.name + "-cache"})
        env.start()
        self.addCleanup(env.stop)
        self.root = Path(self.temp.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / ".agent-linter.json").write_text(json.dumps({"ruff": RUFF}))

    def test_python_rule_detects_mutable_default_and_accepts_fix(self):
        path = self.root / "example.py"
        path.write_text("def add(item, items=[]):\n    items.append(item)\n    return items\n")
        findings, errors = check.check_project(self.root)
        self.assertEqual(errors, [])
        self.assertTrue(any("B006" in message for message in findings))
        path.write_text("def add(item, items=None):\n    if items is None:\n        items = []\n    items.append(item)\n    return items\n")
        self.assertEqual(check.check_project(self.root), ([], []))

    def test_python_undefined_names_are_reported(self):
        (self.root / "example.py").write_text("result = missing_name\n")
        findings, errors = check.check_project(self.root)
        self.assertEqual(errors, [])
        self.assertTrue(any("F821" in message for message in findings))

    def test_hook_event_returns_findings_without_editing_source(self):
        path = self.root / "example.py"
        source = "result = missing_name\n"
        path.write_text(source)
        stdin = io.StringIO(json.dumps({"hook_event_name": "PostToolUse", "cwd": str(self.root)}))
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["check.py", "--hook"]), patch.object(sys, "stdin", stdin):
            with contextlib.redirect_stdout(stdout):
                result = check.main()
        self.assertEqual(result, 0)
        self.assertIn("F821", json.loads(stdout.getvalue())["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(path.read_text(), source)

    def test_copilot_hook_event_uses_top_level_additional_context(self):
        (self.root / "example.py").write_text("result = missing_name\n")
        stdin = io.StringIO(json.dumps({"toolName": "edit", "cwd": str(self.root)}))
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["check.py", "--hook", "copilot"]), patch.object(sys, "stdin", stdin):
            with contextlib.redirect_stdout(stdout):
                result = check.main()
        self.assertEqual(result, 0)
        self.assertIn("F821", json.loads(stdout.getvalue())["additionalContext"])


class ProcessTests(unittest.TestCase):
    def test_timeout_is_an_incomplete_check(self):
        findings, errors = check.run_linter(
            Path.cwd(), [sys.executable, "-c", "import time; time.sleep(10)"],
            time.monotonic() + 0.05,
        )
        self.assertEqual(findings, [])
        self.assertTrue(errors)

    def test_missing_executable_is_an_incomplete_check(self):
        findings, errors = check.run_linter(
            Path.cwd(), ["/nonexistent/agent-linter-test"], time.monotonic() + 1,
        )
        self.assertEqual(findings, [])
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
