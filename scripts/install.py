#!/usr/bin/env python3
"""Preview or install this skill and its global Codex PostToolUse hook."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]


def configure(codex_home, apply=False):
    codex_home = codex_home.expanduser().resolve()
    skill = codex_home / "skills/skill-agent-linter"
    hooks_file = codex_home / "hooks.json"
    if hooks_file.is_symlink():
        raise ValueError("hooks.json is a symlink; merge the hook into its source manually")
    if skill.exists() or skill.is_symlink():
        if not skill.is_symlink() or skill.resolve() != PROJECT:
            raise ValueError(f"Existing skill would be overwritten: {skill}")
    config = json.loads(hooks_file.read_text()) if hooks_file.exists() else {}
    if not isinstance(config, dict) or not isinstance(config.get("hooks", {}), dict):
        raise ValueError("Existing hooks.json has an unsupported shape")
    groups = config.setdefault("hooks", {}).setdefault("PostToolUse", [])
    if not isinstance(groups, list):
        raise ValueError("Existing PostToolUse configuration must be an array")
    command = shlex.join([sys.executable, str(PROJECT / "scripts/check.py"), "--hook"])
    present = any(
        handler.get("command") == command
        for group in groups for handler in group.get("hooks", [])
    )
    if not present:
        groups.append({
            "matcher": "^(apply_patch|Bash|Edit|Write)$",
            "hooks": [{"type": "command", "command": command, "timeout": 45,
                       "statusMessage": "Checking shared lint rules"}],
        })
    plan = f"Skill: {skill} -> {PROJECT}\nHook: {hooks_file}\nCommand: {command}"
    if not apply:
        return plan + "\nPreview only. Add --apply to install."
    codex_home.mkdir(parents=True, exist_ok=True)
    skill.parent.mkdir(parents=True, exist_ok=True)
    if not present:
        if hooks_file.exists():
            shutil.copy2(hooks_file, hooks_file.with_name(f"hooks.json.{time.time_ns()}.bak"))
        fd, temporary = tempfile.mkstemp(prefix=".hooks-", dir=codex_home)
        try:
            with os.fdopen(fd, "w") as output:
                output.write(json.dumps(config, indent=2) + "\n")
            os.replace(temporary, hooks_file)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    if not skill.is_symlink():
        skill.symlink_to(PROJECT, target_is_directory=True)
    return plan + "\nInstalled. Review and trust the hook in Codex /hooks."


def configure_copilot(copilot_home, apply=False):
    copilot_home = copilot_home.expanduser().resolve()
    skill = copilot_home / "skills/skill-agent-linter"
    hook_file = copilot_home / "hooks/skill-agent-linter.json"
    if skill.exists() or skill.is_symlink():
        if not skill.is_symlink() or skill.resolve() != PROJECT:
            raise ValueError(f"Existing skill would be overwritten: {skill}")
    command = shlex.join([sys.executable, str(PROJECT / "scripts/check.py"), "--hook", "copilot"])
    config = {"version": 1, "hooks": {"postToolUse": [{
        "type": "command", "matcher": "bash|edit|create|apply_patch",
        "bash": command, "timeoutSec": 45,
    }]}}
    if hook_file.is_symlink():
        raise ValueError(f"{hook_file} is a symlink; edit its source manually")
    current = json.loads(hook_file.read_text()) if hook_file.exists() else None
    plan = f"Skill: {skill} -> {PROJECT}\nHook: {hook_file}\nCommand: {command}"
    if not apply:
        return plan + "\nPreview only. Add --apply to install."
    hook_file.parent.mkdir(parents=True, exist_ok=True)
    skill.parent.mkdir(parents=True, exist_ok=True)
    if current != config:
        if current is not None:
            shutil.copy2(hook_file, hook_file.with_name(f"{hook_file.name}.{time.time_ns()}.bak"))
        hook_file.write_text(json.dumps(config, indent=2) + "\n")
    if not skill.is_symlink():
        skill.symlink_to(PROJECT, target_is_directory=True)
    return plan + "\nInstalled. Start a new Copilot session to load the hook."


def provision():
    """Pre-install the shared Ruff and ESLint; failures are retried lazily by the hook."""
    for tool in toolchain.TOOLS:
        try:
            print(f"Tool {tool}: {toolchain.install(tool)}")
        except ValueError as error:
            print(f"Tool {tool} not installed yet ({error}); the hook will retry.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write the skill link and merge the hook")
    parser.add_argument("--codex-home", type=Path,
                        default=Path(os.environ.get("CODEX_HOME", "~/.codex")))
    parser.add_argument("--copilot-home", type=Path,
                        default=Path(os.environ.get("COPILOT_HOME", "~/.copilot")))
    parser.add_argument("--target", choices=["codex", "copilot", "all"], default="all")
    args = parser.parse_args()
    try:
        if args.target in ("codex", "all"):
            print(configure(args.codex_home, args.apply))
        if args.target in ("copilot", "all"):
            print(configure_copilot(args.copilot_home, args.apply))
        if args.apply:
            provision()
    except (OSError, ValueError, TypeError, AttributeError) as error:
        parser.exit(1, f"Installation failed: {error}\n")


if __name__ == "__main__":
    main()
