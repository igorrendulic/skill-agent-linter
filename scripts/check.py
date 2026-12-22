#!/usr/bin/env python3
"""Read-only checks for Git projects; supports Codex and Copilot PostToolUse."""

import argparse
import fnmatch
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tokenize

try:
    from scripts import project_profile, toolchain
except ImportError:
    import project_profile
    import toolchain

PROJECT = Path(__file__).resolve().parents[1]
CONFIG = ".agent-linter.json"


def positive_int(value, label):
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")
    return value


def load_settings(root):
    settings = json.loads((PROJECT / "policy.json").read_text())
    settings["extensions"] = [ext for lang in ("python", "typescript")
                              for ext in settings[lang]["extensions"]]
    config = root / CONFIG
    local = json.loads(config.read_text()) if config.exists() else {}
    if not isinstance(local, dict):
        raise ValueError(f"{CONFIG} must contain an object")
    allowed = {"max_nonblank_lines", "exclude", "file_limits", "ruff", "eslint", "enabled"}
    unknown = set(local) - allowed
    if unknown:
        raise ValueError(f"Unknown {CONFIG} settings: {', '.join(sorted(unknown))}")
    if local.get("enabled", True) is not True:
        if local["enabled"] is not False:
            raise ValueError("enabled must be true or false")
        return None
    settings["max_nonblank_lines"] = positive_int(
        local.get("max_nonblank_lines", settings["max_nonblank_lines"]),
        "max_nonblank_lines",
    )
    extra = local.get("exclude", [])
    if not isinstance(extra, list) or not all(isinstance(x, str) for x in extra):
        raise ValueError("exclude must be a list of path patterns")
    settings["exclude"] += extra
    settings["file_limits"] = local.get("file_limits", {})
    if not isinstance(settings["file_limits"], dict):
        raise ValueError("file_limits must be an object")
    for pattern, entry in settings["file_limits"].items():
        if not isinstance(entry, dict):
            raise ValueError(f"file_limits.{pattern} must contain max and reason")
        positive_int(entry.get("max"), f"file_limits.{pattern}.max")
        if not isinstance(entry.get("reason"), str) or not entry["reason"].strip():
            raise ValueError(f"file_limits.{pattern} needs a nonempty reason")
    for tool in ("ruff", "eslint"):
        command = local.get(tool)
        if command is not None and (
            not isinstance(command, list) or not command
            or not all(isinstance(x, str) and x for x in command)
        ):
            raise ValueError(f"{tool} must be a nonempty command argument array")
        settings[tool] = command
    return settings


def git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, timeout=5,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip())
    return result.stdout


def matches(path, pattern):
    return fnmatch.fnmatchcase(path, pattern) or (
        pattern.startswith("**/") and fnmatch.fnmatchcase(path, pattern[3:])
    )


def candidate_files(root, settings, all_files=False):
    if all_files:
        raw = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    else:
        raw = git(root, "diff", "--name-only", "--diff-filter=ACMR", "-z")
        raw += git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
        raw += git(root, "ls-files", "--others", "--exclude-standard", "-z")
    files = []
    for name in sorted(set(os.fsdecode(x) for x in raw.split(b"\0") if x)):
        path = root / name
        if path.suffix not in settings["extensions"]:
            continue
        if any(matches(name, pattern) for pattern in settings["exclude"]):
            continue
        if path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root.resolve()):
            continue
        files.append(path)
    return files


def line_findings(root, paths, settings):
    findings = []
    for path in paths:
        name = path.relative_to(root).as_posix()
        limit = settings["max_nonblank_lines"]
        for pattern, entry in settings["file_limits"].items():
            if matches(name, pattern):
                limit = entry["max"]
        if path.suffix == ".py":
            with tokenize.open(path) as source:
                content = source.read()
        else:
            content = path.read_text(encoding="utf-8-sig")
        count = sum(bool(line.strip()) for line in content.splitlines())
        if count > limit:
            findings.append(
                f"{name}: [max-file-lines] {count} nonblank lines; limit {limit}. "
                "Extract a cohesive responsibility; preserve comments and readability."
            )
    return findings


def tool_command(root, tool, settings, managed=False, wait=False):
    """Prefer the project's own tool; otherwise use the shared, auto-installed one."""
    if settings[tool]:
        return settings[tool]
    if not managed:
        local = root / (".venv/bin/ruff" if tool == "ruff" else "node_modules/.bin/eslint")
        if local.is_file():
            return [str(local)]
        if tool == "ruff" and shutil.which("ruff"):
            return [shutil.which("ruff")]
    return [str(toolchain.ensure(tool, wait))]


def run_linter(root, command, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return [], ["Lint time budget exhausted; checks are incomplete."]
    try:
        result = subprocess.run(
            command, cwd=root, capture_output=True, text=True,
            errors="replace", timeout=remaining,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return [], [f"Could not finish {Path(command[0]).name}: {error}"]
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode == 0:
        return [], []
    message = output or f"{Path(command[0]).name} exited with {result.returncode}"
    if result.returncode == 1:
        return [message], []
    return [], [message]


def tracked_names(root):
    raw = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return [os.fsdecode(x) for x in raw.split(b"\0") if x]


def check_project(root, all_files=False, progress=False, refresh=False):
    settings = load_settings(root)
    if settings is None:
        return [], []
    profile = project_profile.sync(root, lambda: tracked_names(root), refresh)
    languages = [lang for lang in ("python", "typescript") if profile[lang]]
    settings["extensions"] = [ext for lang in languages for ext in settings[lang]["extensions"]]
    paths = candidate_files(root, settings, all_files)
    findings = line_findings(root, paths, settings)
    errors = []
    deadline = time.monotonic() + 20
    for tool, suffixes in (("ruff", set(settings["python"]["extensions"])),
                           ("eslint", set(settings["typescript"]["extensions"]))):
        selected = [str(path) for path in paths if path.suffix in suffixes]
        if not selected:
            continue
        if progress:
            print(f"Checking {len(selected)} file(s) with {tool}...", file=sys.stderr)
        try:
            command = tool_command(root, tool, settings,
                                   managed=tool == "eslint" and profile.get("eslint_managed", False),
                                   wait=progress)
        except ValueError as error:
            errors.append(str(error))
            continue
        if tool == "ruff":
            command += ["check", "--extend-select", ",".join(settings["python"]["rules"]),
                        "--output-format", "concise", "--no-cache", "--force-exclude"]
        elif profile.get("eslint_config") and Path(profile["eslint_config"]).is_file():
            command += ["--config", profile["eslint_config"]]
        command += ["--", *selected]
        violations, failures = run_linter(root, command, deadline)
        findings.extend(violations)
        errors.extend(failures)
    return findings, errors


def hook_response(findings, errors, host="codex"):
    if not findings and not errors:
        return {}
    text = "Agent linter results (working tree, including pre-existing changes):\n"
    text += "\n".join(findings + [f"CHECK INCOMPLETE: {error}" for error in errors])
    text += (
        "\nFix relevant violations without suppressing rules or changing unrelated work. "
        "For React dependencies, fix the effect structure rather than blindly adding dependencies."
    )
    if len(text) > 6000:
        text = text[:5800] + "\n[Output truncated; run the project linters for full details.]"
    if host == "copilot":
        return {"additionalContext": text}
    result = {"hookSpecificOutput": {
        "hookEventName": "PostToolUse", "additionalContext": text,
    }}
    if errors:
        result["systemMessage"] = "Agent linter checks are incomplete; see hook feedback."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hook", nargs="?", const="codex", choices=["codex", "copilot"],
                        help="Read a PostToolUse event from stdin (default host: codex)")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--refresh", action="store_true",
                        help="Re-detect the project and ignore the one-hour setup cache")
    parser.add_argument("--all", action="store_true", help="Check all tracked and untracked source files")
    args = parser.parse_args()
    findings, errors = [], []
    try:
        cwd = args.root
        if args.hook:
            event = json.load(sys.stdin)
            if not isinstance(event, dict):
                raise ValueError("Hook input must be a JSON object")
            if args.hook == "codex" and event.get("hook_event_name") != "PostToolUse":
                return 0
            cwd = Path(event["cwd"])
        try:
            root = Path(os.fsdecode(git(cwd, "rev-parse", "--show-toplevel")).strip())
        except ValueError:
            if args.hook:
                return 0
            raise
        findings, errors = check_project(root, args.all, progress=not args.hook, refresh=args.refresh)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired, SyntaxError) as error:
        errors.append(str(error))
    if args.hook:
        response = hook_response(findings, errors, args.hook)
        if response:
            print(json.dumps(response))
        return 0
    for message in findings + [f"CHECK INCOMPLETE: {error}" for error in errors]:
        print(message)
    if not findings and not errors:
        print("Agent linter: no findings in selected files.")
    return 2 if errors else 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
