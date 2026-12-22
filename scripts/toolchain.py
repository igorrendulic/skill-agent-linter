#!/usr/bin/env python3
"""Provision Ruff and ESLint into a shared tools directory, outside target projects."""

import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
RETRY_AFTER_FAILURE = 600
TOOLS = ("ruff", "eslint")


def tools_dir():
    base = os.environ.get("AGENT_LINTER_TOOLS") or Path.home() / ".cache" / "skill-agent-linter" / "tools"
    return Path(base)


def tool_path(tool):
    root = tools_dir()
    return root / ("venv/bin/ruff" if tool == "ruff" else "node_modules/.bin/eslint")


def installed(tool):
    return tool_path(tool).is_file()


def ruff_requirement():
    for line in (PROJECT / "requirements-dev.txt").read_text().splitlines():
        if line.strip().startswith("ruff"):
            return line.strip()
    return "ruff"


def run(command, cwd, timeout):
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                                errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"{Path(command[0]).name} failed: {error}") from error
    if result.returncode:
        tail = (result.stderr or result.stdout).strip()[-500:]
        raise ValueError(f"{' '.join(command[:3])} failed: {tail}")


def install_ruff(root):
    run([sys.executable, "-m", "venv", str(root / "venv")], root, 120)
    run([str(root / "venv/bin/python"), "-m", "pip", "install", "--quiet",
         "--disable-pip-version-check", ruff_requirement()], root, 600)


def install_eslint(root):
    npm = shutil.which("npm")
    if not npm:
        raise ValueError("npm was not found on PATH; install Node.js to enable ESLint checks")
    dev = json.loads((PROJECT / "package.json").read_text())["devDependencies"]
    (root / "package.json").write_text(json.dumps(
        {"name": "agent-linter-tools", "private": True, "type": "module", "dependencies": dev}))
    run([npm, "install", "--no-audit", "--no-fund", "--loglevel=error"], root, 900)


def install(tool):
    """Install a tool if missing; serialized across processes. Raises ValueError on failure."""
    root = tools_dir()
    root.mkdir(parents=True, exist_ok=True)
    failed = root / f"{tool}.failed"
    with open(root / f"{tool}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if installed(tool):
            return tool_path(tool)
        try:
            (install_ruff if tool == "ruff" else install_eslint)(root)
            if not installed(tool):
                raise ValueError(f"{tool} installation finished without producing {tool_path(tool)}")
        except ValueError as error:
            failed.write_text(f"{time.time()}\n{error}")
            raise
        failed.unlink(missing_ok=True)
    return tool_path(tool)


def installing(tool):
    root = tools_dir()
    try:
        with open(root / f"{tool}.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        return False
    return False


def recent_failure(tool):
    try:
        stamp, message = (tools_dir() / f"{tool}.failed").read_text().split("\n", 1)
        if time.time() - float(stamp) < RETRY_AFTER_FAILURE:
            return message
    except (OSError, ValueError):
        pass
    return None


def ensure(tool, wait):
    """Return the managed tool path. Without wait, install in the background and raise."""
    if installed(tool):
        return tool_path(tool)
    if wait:
        return install(tool)
    message = recent_failure(tool)
    if message:
        raise ValueError(f"Automatic {tool} setup failed ({message}); retrying later.")
    if not installing(tool):
        tools_dir().mkdir(parents=True, exist_ok=True)
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), tool],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    raise ValueError(f"{tool} is being installed automatically; its checks will run on a later edit.")


def main():
    names = sys.argv[1:] or list(TOOLS)
    status = 0
    for name in names:
        if name not in TOOLS:
            print(f"Unknown tool: {name}", file=sys.stderr)
            return 2
        try:
            print(f"{name}: {install(name)}")
        except ValueError as error:
            print(f"{name}: {error}", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
