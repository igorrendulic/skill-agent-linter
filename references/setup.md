# Setup

Requires Python 3.10+, Git, and Node.js/npm (only for TypeScript/React checks). Network access is needed once to install Ruff and ESLint.

## Install

Preview, then apply:

```sh
python3 scripts/install.py
python3 scripts/install.py --apply
```

This links the skill into `~/.codex/skills/` and `~/.copilot/skills/` and registers a
post-tool-use hook for Codex (`$CODEX_HOME/hooks.json`) and Copilot CLI
(`~/.copilot/hooks/skill-agent-linter.json`). Use `--target codex|copilot` to pick one.
Open a new session and trust the hook (`/hooks` in Codex CLI).

`--apply` also installs Ruff and ESLint into `~/.cache/skill-agent-linter/tools` (override with
`AGENT_LINTER_TOOLS`). If that fails, the hook retries in the background (after 10 minutes at most).
Projects need no setup: every Git project is checked. A project's own `.venv` Ruff or
`node_modules` ESLint is preferred; otherwise the shared install is used and nothing is written
to the project. To tune or opt out, add `.agent-linter.json` at the Git root (`{"enabled": false}`).

## What it does

```mermaid
flowchart LR
    A[Agent edits files] --> B[PostToolUse hook]
    B --> C{enabled?}
    C -- no --> D[Silent]
    C -- yes --> E[Ruff / ESLint / file-length checks on changed files]
    E --> F[Findings returned to agent as additionalContext]
```

## How it works

After each edit or shell tool call, the hook detects the project's languages (Python, TypeScript, React) and runs only the matching Ruff,
ESLint, and file-length rules on files changed in the Git working tree. Violations are fed back to
the agent as context so it can fix them; the hook never edits files or blocks the tool call. You can
also run `python3 scripts/check.py --root /path/to/app [--all]` manually or in CI.
