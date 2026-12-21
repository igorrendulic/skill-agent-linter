# Setup and operation

Requires Python 3.10+, Git, and the target project's installed Ruff/ESLint tools.
Development tests use Node 20.19+, 22.13+, or 24+ within the supported major lines;
see the exact engine range in `package.json` (Node 21/23 are excluded).
The hook runner itself uses only Python's standard library. Use a local Codex
version with PostToolUse hooks, including local `codex exec`.

## Install this skill and hook

From this repository, preview:

```sh
python3 scripts/install.py
```

To install after review:

```sh
python3 scripts/install.py --apply
```

This links the repository at `$CODEX_HOME/skills/skill-agent-linter` (default
`~/.codex/skills/skill-agent-linter`) and merges one PostToolUse handler into
`$CODEX_HOME/hooks.json`. Existing hooks are preserved; an existing hooks file is
backed up before a change. Repeating installation with the same interpreter and
repository path does not add another handler. Moving either path requires
updating/removing the old handler. The installer rejects conflicting skill paths.

Open a new Codex session and review/trust the hook through `/hooks` in the CLI or
Settings > Hooks in the desktop app. Untrusted hooks are skipped. Use the same
CODEX_HOME for `codex exec`. The installer does not configure trust or download
dependencies. To uninstall, remove only this handler and the skill symlink.

## Enable an application

Create `.agent-linter.json` at the application's Git root. `{}` uses defaults.
The global hook is silent in projects without that file. In a monorepo, configure
the root so commands can lint files from each participating package.

Ruff is resolved from `.venv/bin/ruff`, then PATH. ESLint is resolved from the
project's `node_modules/.bin/eslint`. Override either with an argument array:

```json
{
  "ruff": ["uv", "run", "--no-sync", "ruff"],
  "eslint": ["node", "node_modules/eslint/bin/eslint.js"],
  "exclude": ["vendor/**"],
  "file_limits": {
    "src/legacy.ts": {"max": 600, "reason": "Split during the scheduled refactor"}
  }
}
```

Commands are executable prefixes, not shell strings. The runner appends tool
arguments and filenames after `--`. Use already-installed dependencies; do not
configure download/install commands in a hook. Python's selected shared rule IDs
are added to project settings with `--extend-select`, preserving other Ruff rules
and the project's own exclusions/suppressions.

For TypeScript/React, install `eslint`, `typescript`, `typescript-eslint`, and
`eslint-plugin-react-hooks` in the application using its package manager. Merge
this fragment into its existing flat ESLint configuration (replace the path when
the shared repository lives elsewhere):

```js
import tseslint from 'typescript-eslint';
import reactHooks from 'eslint-plugin-react-hooks';
import { agentLinter } from '/Users/igor/workspace/skill-agent-linter/eslint.config.mjs';

export default [
  // Keep the project's existing configurations here.
  ...agentLinter({ tseslint, reactHooks, tsconfigRootDir: import.meta.dirname }),
];
```

This requires a Node version supporting `import.meta.dirname` and TypeScript
files included in their project's tsconfig. The shared factory enables typed
linting with the TypeScript project service. Adapt to existing parser/project
settings instead of replacing a monorepo's configuration blindly. Dependencies
come from the application, avoiding a second plugin installation in this repo.
Custom hooks in `.ts` files are checked as well as JSX/TSX components.

The file-length rule runs once in the Python runner for all configured extensions,
so line counting and exceptions are identical across languages. It is not duplicated
as ESLint `max-lines`. To enforce it in CI, run the shared checker, not just ESLint.

## Check manually or in CI

From the shared repository:

```sh
python3 scripts/check.py --root /absolute/path/to/application
python3 scripts/check.py --root /absolute/path/to/application --all
```

Default selection includes unstaged, staged, and untracked source files in the
Git working tree. `--all` checks tracked and nonignored untracked source files.
Deleted files, symlinks, and paths outside the repository are not read. Git-ignored
untracked files and `policy.json` exclusions are omitted. Exclusion and exception
patterns use shell-style path matching; a leading `**/` also matches at the root.
If several file-limit exceptions match, the last matching entry wins.

Exit codes: 0 clean, 1 violations, 2 incomplete checks or configuration/tool errors.
Manual runs show progress per linter. Each invocation allows 20 seconds total for
external linters. Larger projects may need their ordinary CI lint command too.

## Hook behavior and limits

The PostToolUse matcher covers `apply_patch`, its Edit/Write aliases, and Bash
(including Codex exec_command). After each matching call, it checks the current
Git working-tree changes. It may repeat findings from prior calls or unrelated
pre-existing changes; it does not attribute every changed line to the agent.
Already-committed changes are not in that selection. Use `--all`/CI for a final
repository check, and keep the agent's normal lint/test workflow.

The runner reads one event JSON from stdin and emits model-visible
`hookSpecificOutput.additionalContext` on violations or errors. It preserves the
original tool result, makes no edits, and does not block or undo a completed tool
call. Missing tools and timeouts are explicitly reported as incomplete checks.
Successful or non-opted-in checks emit no feedback. The hook is synchronous,
with a 45-second host timeout. It is a feedback mechanism, not a security boundary
or a guarantee that Codex exits unsuccessfully when lint violations remain.

Hook JSON is documented at https://learn.chatgpt.com/docs/hooks.
No network fetch occurs during checks. Updating the local shared repo updates
Python/file-limit settings immediately and ESLint settings on its next process.

## Project development

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
npm ci --ignore-scripts
PATH="$PWD/.venv/bin:$PATH" npm test
```

These install only development dependencies; application checks use application
tools. The tests create temporary Git repositories and a temporary Codex home.
They do not enable real user hooks or run a model session.
