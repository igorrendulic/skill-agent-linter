import os
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from scripts import check


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {"AGENT_LINTER_CACHE": self.temp.name + "-cache"})
        env.start()
        self.addCleanup(env.stop)
        self.root = Path(self.temp.name).resolve()
        self.git("init", "-q")
        self.settings = check.load_settings(self.root)

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True,
            capture_output=True, text=True,
        )

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_limit_counts_comments_but_not_blank_lines(self):
        path = self.write("example.py", "# explanation\n\n" * 400)
        self.assertEqual(check.line_findings(self.root, [path], self.settings), [])
        path.write_text(path.read_text() + "value = 1\n")
        findings = check.line_findings(self.root, [path], self.settings)
        self.assertEqual(len(findings), 1)
        self.assertIn("401 nonblank lines; limit 400", findings[0])

    def test_limit_applies_to_python_typescript_and_tsx(self):
        paths = [self.write("file" + ext, "x\n" * 401)
                 for ext in (".py", ".ts", ".tsx")]
        self.assertEqual(len(check.line_findings(self.root, paths, self.settings)), 3)

    def test_git_discovery_includes_staged_and_untracked_with_spaces(self):
        staged = self.write("staged file.py", "x = 1\n")
        self.git("add", "--", staged.name)
        new = self.write("new file.ts", "export {};\n")
        self.write(".gitignore", "ignored/\n")
        self.write("ignored/no.py", "x = 1\n")
        paths = check.candidate_files(self.root, self.settings)
        self.assertEqual(set(paths), {staged, new})

    def test_generated_directories_are_excluded_at_any_depth(self):
        for name in ("dist/a.py", "app/dist/a.ts", "generated/a.tsx",
                     "app/__generated__/a.ts", "node_modules/a.py", "a.d.ts"):
            self.write(name, "x\n" * 401)
        real = self.write("src/component.tsx", "export {};\n")
        self.assertEqual(check.candidate_files(self.root, self.settings), [real])

    def test_deleted_and_external_symlink_files_are_not_read(self):
        removed = self.write("removed.py", "x = 1\n")
        self.git("add", "--", removed.name)
        removed.unlink()
        with tempfile.TemporaryDirectory() as other:
            external = Path(other) / "private.py"
            external.write_text("secret\n")
            (self.root / "link.py").symlink_to(external)
            self.assertEqual(check.candidate_files(self.root, self.settings), [])

    def test_per_file_exception_requires_reason(self):
        self.write(".agent-linter.json", json.dumps({
            "file_limits": {"legacy.py": {"max": 500, "reason": "Split separately"}}
        }))
        settings = check.load_settings(self.root)
        path = self.write("legacy.py", "x\n" * 450)
        self.assertEqual(check.line_findings(self.root, [path], settings), [])
        self.write(".agent-linter.json", '{"file_limits":{"legacy.py":{"max":500}}}')
        with self.assertRaises(ValueError):
            check.load_settings(self.root)

    def test_projects_are_enabled_by_default_and_can_opt_out(self):
        self.assertIsNotNone(check.load_settings(self.root))
        self.write(".agent-linter.json", '{"enabled": false}')
        self.assertIsNone(check.load_settings(self.root))

    def test_bad_command_config_is_rejected(self):
        self.write(".agent-linter.json", '{"ruff":"ruff; echo unexpected"}')
        with self.assertRaises(ValueError):
            check.load_settings(self.root)

    def test_hook_feedback_is_model_visible_and_preserves_tool_output(self):
        result = check.hook_response(["component.tsx: limit exceeded"], [])
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("limit exceeded", result["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("decision", result)
        self.assertNotIn("continue", result)
        self.assertEqual(check.hook_response([], []), {})

    def test_setup_errors_cannot_look_like_a_clean_lint(self):
        result = check.hook_response([], ["Ruff is not installed"])
        self.assertIn("incomplete", result["systemMessage"])
        self.assertIn("Ruff is not installed", result["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
