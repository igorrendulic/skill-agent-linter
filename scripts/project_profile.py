"""Detect a project's languages and sync shared lint setup, cached for an hour."""

import hashlib
import json
import os
from pathlib import Path
import time

try:
    from scripts import toolchain
except ImportError:
    import toolchain

PROJECT = Path(__file__).resolve().parents[1]
TTL_SECONDS = 3600
PYTHON_MARKERS = {"pyproject.toml", "setup.py", "setup.cfg", "Pipfile"}
REACT_PACKAGES = {"react", "react-dom", "next"}
MAX_PACKAGE_FILES = 20
GENERATED_DIR = ".agent-linter"
ESLINT_CONFIGS = [f"eslint.config.{ext}" for ext in ("js", "mjs", "cjs", "ts", "mts", "cts")]


def detect(root, names):
    python = typescript = react = False
    packages = 0
    for name in names:
        if name.startswith("node_modules/") or "/node_modules/" in name:
            continue
        base = name.rsplit("/", 1)[-1]
        if base in PYTHON_MARKERS or base.endswith(".py") or (
            base.startswith("requirements") and base.endswith(".txt")
        ):
            python = True
        elif base == "tsconfig.json":
            typescript = True
        elif base == "package.json" and packages < MAX_PACKAGE_FILES:
            packages += 1
            try:
                package = json.loads((root / name).read_text())
            except (OSError, ValueError):
                continue
            dependencies = set()
            for key in ("dependencies", "devDependencies", "peerDependencies"):
                section = package.get(key) if isinstance(package, dict) else None
                if isinstance(section, dict):
                    dependencies.update(section)
            typescript |= "typescript" in dependencies
            react |= bool(REACT_PACKAGES & dependencies)
    return {"python": python, "typescript": typescript, "react": react and typescript}


def uses_shared_eslint(root):
    for name in ESLINT_CONFIGS:
        try:
            if "agentLinter" in (root / name).read_text():
                return True
        except OSError:
            continue
    return False


def has_local_eslint(root, profile):
    needed = ["node_modules/.bin/eslint", "node_modules/typescript-eslint"]
    if profile["react"]:
        needed.append("node_modules/eslint-plugin-react-hooks")
    return all((root / name).exists() for name in needed)


def write_eslint_config(root, profile, managed=False):
    """Generate a flat config; None if it can't be written.

    Managed configs live beside the shared tools so their imports resolve there
    and nothing is written into the project.
    """
    if managed:
        digest = hashlib.sha256(str(root).encode()).hexdigest()[:16]
        directory = toolchain.tools_dir() / "configs" / digest
    else:
        directory = root / GENERATED_DIR
    target = directory / "eslint.config.mjs"
    shared = (PROJECT / "eslint.config.mjs").as_uri()
    lines = ["import tseslint from 'typescript-eslint';"]
    if profile["react"]:
        lines.append("import reactHooks from 'eslint-plugin-react-hooks';")
    lines += [
        f"import {{ agentLinter }} from {json.dumps(shared)};",
        "export default agentLinter({",
        f"  tseslint, tsconfigRootDir: {json.dumps(str(root))}, react: {str(profile['react']).lower()},",
    ]
    if profile["react"]:
        lines.append("  reactHooks,")
    lines.append("});")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if not managed:
            (directory / ".gitignore").write_text("*\n")
        target.write_text("\n".join(lines) + "\n")
    except OSError:
        return None
    return str(target)


def cache_file(root):
    base = os.environ.get("AGENT_LINTER_CACHE") or Path.home() / ".cache" / "skill-agent-linter"
    return Path(base) / (hashlib.sha256(str(root).encode()).hexdigest()[:16] + ".json")


def sync(root, list_names, refresh=False):
    """Return the project's profile; re-detect after an hour, a policy change, or refresh."""
    digest = hashlib.sha256((PROJECT / "policy.json").read_bytes()).hexdigest()
    cache = cache_file(root)
    if not refresh:
        try:
            data = json.loads(cache.read_text())
            profile = data["profile"]
            fresh = 0 <= time.time() - data["created"] < TTL_SECONDS
            generated = profile.get("eslint_config")
            if data["policy"] == digest and fresh and (
                not generated or Path(generated).is_file()
            ):
                return profile
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    profile = detect(root, list_names())
    profile["eslint_config"] = None
    profile["eslint_managed"] = False
    if profile["typescript"] and not uses_shared_eslint(root):
        profile["eslint_managed"] = not has_local_eslint(root, profile)
        profile["eslint_config"] = write_eslint_config(root, profile, profile["eslint_managed"])
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(
            {"created": time.time(), "policy": digest, "profile": profile}))
    except OSError:
        pass
    return profile
