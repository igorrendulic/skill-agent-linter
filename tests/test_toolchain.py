import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import check, toolchain


class ToolchainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {"AGENT_LINTER_TOOLS": self.temp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.settings = {"ruff": None, "eslint": None}

    def test_hook_starts_background_install_and_reports_it(self):
        with patch.object(toolchain.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(ValueError, "being installed"):
                toolchain.ensure("ruff", wait=False)
        popen.assert_called_once()

    def test_recent_failure_is_reported_without_retrying(self):
        (Path(self.temp.name) / "ruff.failed").write_text("%s\nboom" % toolchain.time.time())
        with patch.object(toolchain.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(ValueError, "boom"):
                toolchain.ensure("ruff", wait=False)
        popen.assert_not_called()

    def test_managed_tool_is_used_when_project_has_none(self):
        tool = toolchain.tool_path("eslint")
        tool.parent.mkdir(parents=True)
        tool.touch()
        root = Path(self.temp.name) / "app"
        root.mkdir()
        self.assertEqual(check.tool_command(root, "eslint", self.settings, managed=True), [str(tool)])

    def test_project_tool_wins_over_managed_one(self):
        local = Path(self.temp.name) / "app/node_modules/.bin/eslint"
        local.parent.mkdir(parents=True)
        local.touch()
        self.assertEqual(
            check.tool_command(local.parents[2], "eslint", self.settings), [str(local)])


if __name__ == "__main__":
    unittest.main()
