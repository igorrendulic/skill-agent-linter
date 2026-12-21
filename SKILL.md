---
name: skill-agent-linter
description: Add or update shared lint rules for Python, TypeScript, and React, including file-length limits, and connect opted-in projects to Codex lint hooks. Use when the user asks to make a recurring coding issue into a reusable rule or configure this shared linter.
---

# Shared agent lint rules

Turn a concrete coding problem into a reusable, testable check in this repository.
Resolve this skill directory through any symlink to find the shared repository;
the user's active application checkout is a separate target.

## Add or change a rule

1. Inspect `policy.json`, the target project's existing lint configuration, and
   relevant examples before editing. Check for an existing equivalent rule.
2. Prefer configuring Ruff or ESLint. Use a small deterministic check only when
   existing linters cannot express the requirement. Subjective requirements such
   as "avoid unnecessary abstractions" belong in review guidance; do not pretend
   a line counter or regex proves them.
3. Decide scope from the request: shared default, language-specific rule, or
   project-specific setting. Do not turn a project-specific path or architecture
   into a rule for every project. Ask only when a material choice is unresolved.
4. Keep shared settings in `policy.json`. Python rule IDs are passed to Ruff via
   `--extend-select`; TypeScript and React settings feed `eslint.config.mjs`.
   `scripts/check.py` owns the cross-language file-length rule. Project exceptions
   belong in `.agent-linter.json`; each file-limit exception needs a reason.
5. Verify a failing example and its valid counterpart. Cover scope/exclusions
   when relevant. Preserve existing lint checks and user changes. Do not silence
   failures with blanket ignores, `void` on an unhandled Promise, or empty catches.
6. Report the rule, scope, verification, and whether the target project consumes
   it. Commit, push, or open a PR only within the user's current authorization.
   A request to add a rule does not by itself authorize publishing to GitHub.

For the file-length rule, count nonblank lines, including comments. The initial
limit is 400. Keep tests covered; exclude generated output and dependencies.
Split files by cohesive responsibility rather than compressing code or deleting
useful comments. A temporary larger limit must be an explicit, reasoned exception.

For React dependency findings, restructure the effect or stabilize its dependencies
where appropriate. Do not mechanically add dependencies that create render loops.

## Install or connect a project

Read [setup](references/setup.md) for exact commands, prerequisites, configuration,
and the hook contract. Installation merges a global hook and links this skill;
each application opts in with a root `.agent-linter.json`. The hook never installs
dependencies, fetches GitHub updates, or modifies source files.

The installer previews by default. Do not run its `--apply` mode just because the
user asked to add a lint rule. Once installation is authorized, preserve existing
hooks and require Codex's normal hook trust review; do not bypass trust.

## Verification

Python tests: `python3 -m unittest discover -s tests -v` from this repository.
With the development dependencies installed, `npm test` also checks the real
ESLint rules against TypeScript/React fixtures. Ruff integration tests require
Ruff on PATH or importable by the Python interpreter; report a skip explicitly.
Use isolated test fixtures. Do not activate the user's global hooks as a test.
Leave newly created operational scripts for the user to run unless execution is
explicitly authorized; provide the exact command and distinguish isolated tests
from live hook activation.
