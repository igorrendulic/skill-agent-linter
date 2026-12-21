import json
import tempfile
import unittest
from pathlib import Path

from scripts import install


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "codex"

    def test_preview_does_not_write(self):
        install.configure(self.home, apply=False)
        self.assertFalse(self.home.exists())

    def test_install_preserves_existing_hooks_and_is_idempotent(self):
        self.home.mkdir()
        existing = {"hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "echo existing"}
        ]}]}}
        path = self.home / "hooks.json"
        path.write_text(json.dumps(existing))
        install.configure(self.home, apply=True)
        install.configure(self.home, apply=True)
        actual = json.loads(path.read_text())
        self.assertEqual(actual["hooks"]["Stop"], existing["hooks"]["Stop"])
        self.assertEqual(len(actual["hooks"]["PostToolUse"]), 1)
        self.assertTrue((self.home / "skills/skill-agent-linter").is_symlink())
        self.assertEqual(len(list(self.home.glob("hooks.json.*.bak"))), 1)

    def test_existing_unrelated_skill_is_not_overwritten(self):
        occupied = self.home / "skills/skill-agent-linter"
        occupied.mkdir(parents=True)
        (occupied / "SKILL.md").write_text("existing skill")
        with self.assertRaises(ValueError):
            install.configure(self.home, apply=True)
        self.assertFalse((self.home / "hooks.json").exists())


if __name__ == "__main__":
    unittest.main()
