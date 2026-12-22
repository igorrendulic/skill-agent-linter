import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import check, project_profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "app"
        self.root.mkdir()
        patcher = patch.dict(os.environ, {
            "AGENT_LINTER_CACHE": str(Path(self.temp.name) / "cache"),
            "AGENT_LINTER_TOOLS": str(Path(self.temp.name) / "tools"),
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def write(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def profile(self, refresh=False):
        return project_profile.sync(self.root, lambda: check.tracked_names(self.root), refresh)

    def test_detects_python_typescript_and_react(self):
        self.assertEqual(self.profile(), {"python": False, "typescript": False,
                                          "react": False, "eslint_config": None,
                                          "eslint_managed": False})
        self.write("pyproject.toml")
        self.assertTrue(self.profile(refresh=True)["python"])
        self.write("package.json", json.dumps({"devDependencies": {"typescript": "5"}}))
        found = self.profile(refresh=True)
        self.assertTrue(found["typescript"] and not found["react"])
        self.write("web/package.json", json.dumps({"dependencies": {"react": "19"}}))
        self.assertTrue(self.profile(refresh=True)["react"])

    def test_plain_javascript_is_ignored(self):
        self.write("package.json", json.dumps({"dependencies": {"react": "19"}}))
        found = self.profile()
        self.assertFalse(found["typescript"] or found["react"])

    def test_cache_lasts_an_hour_and_policy_change_invalidates_it(self):
        self.write("pyproject.toml")
        self.profile()
        self.write("tsconfig.json")
        self.assertFalse(self.profile()["typescript"])
        with patch.object(time, "time", return_value=time.time() + 3601):
            self.assertTrue(self.profile()["typescript"])
        self.write("package.json", json.dumps({"dependencies": {"react": "1", "typescript": "5"}}))
        shared = Path(self.temp.name) / "shared"
        shared.mkdir()
        (shared / "policy.json").write_text((project_profile.PROJECT / "policy.json").read_text() + " ")
        with patch.object(project_profile, "PROJECT", shared):
            self.assertTrue(self.profile()["react"])

    def test_project_without_eslint_gets_managed_config_outside_the_repo(self):
        self.write("tsconfig.json")
        found = self.profile()
        self.assertTrue(found["eslint_managed"])
        generated = Path(found["eslint_config"])
        self.assertTrue(generated.is_relative_to(Path(self.temp.name) / "tools"))
        self.assertFalse((self.root / ".agent-linter").exists())

    def test_generated_eslint_config_is_ignored_and_skipped_when_project_has_fragment(self):
        self.write("tsconfig.json")
        for name in ("node_modules/.bin/eslint", "node_modules/typescript-eslint/index.js"):
            self.write(name)
        generated = Path(self.profile()["eslint_config"])
        text = generated.read_text()
        self.assertIn("agentLinter", text)
        self.assertNotIn("reactHooks", text)
        self.assertEqual((self.root / ".agent-linter/.gitignore").read_text(), "*\n")
        self.write("eslint.config.mjs", "import { agentLinter } from 'x';")
        self.assertIsNone(self.profile(refresh=True)["eslint_config"])

    def test_unwritable_cache_does_not_fail(self):
        self.write("pyproject.toml")
        blocker = Path(self.temp.name) / "blocked"
        blocker.write_text("")
        with patch.dict(os.environ, {"AGENT_LINTER_CACHE": str(blocker / "sub")}):
            self.assertTrue(self.profile()["python"])


if __name__ == "__main__":
    unittest.main()
