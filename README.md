# skill-agent-linter

Lint rules are defined in [policy.json](policy.json).

## Python

Checked with Ruff (passed via `--extend-select`) in addition to the project's own configuration.

- **B006** – Do not use mutable default arguments (e.g. `def f(x=[])`); use `None` and create the value inside the function.
- **F821** – Undefined name: flags use of a variable, function, or import that is not defined.
- **E722** – No bare `except:`; catch specific exceptions.
- **B002** – No unary prefix increment (`++x`), which is a no-op in Python.
- **B003** – Do not assign to `os.environ` directly; use `os.environ.update` or `putenv`.
- **B004** – Do not use `hasattr(x, "__call__")`; use `callable(x)`.
- **B005** – `.strip()` with multi-character strings strips a character set, not a prefix/suffix.
- **B011** – Do not `assert False`; raise `AssertionError`.
- **B012** – No `return`/`break`/`continue` inside `finally`.
- **B013** – Redundant single-element tuple in `except`.
- **B014** – Redundant exception types in a handler.
- **B015** – Pointless comparison whose result is unused.
- **B017** – `assertRaises(Exception)` / `pytest.raises(Exception)` is too broad.
- **B018** – Useless expression statement.
- **B019** – `functools.lru_cache`/`cache` on methods can leak memory.
- **B020** – Loop variable overrides the iterable it iterates over.
- **B023** – Function definition does not bind a loop variable.
- **B025** – Duplicate `except` exception types in a `try`.
- **B026** – Star-arg unpacking after a keyword argument.
- **B030** – `except` must use an exception class or tuple of classes.
- **B031** – Reusing a `groupby` generator.
- **B032** – Possible unintentional type annotation (`x: int` instead of assignment).
- **B033** – Duplicate items in a set.
- **B034** – `re.sub`/`re.split`/`re.subn` called with positional `count`/`flags`.
- **B035** – Static key in a dict comprehension.
- **B039** – Mutable default for a `ContextVar`.
- **PLE** – All Pylint error rules.
- **PLW0120** – `else` on a loop without a `break`.
- **PLW0127** – Variable assigned to itself.
- **PLW0128** – Redeclared assignment target in a multiple assignment.
- **PLW1508** – Invalid type for the default of `os.getenv`.
- **PLW1509** – `preexec_fn` is unsafe with threads in `subprocess`.
- **RUF006** – Keep a reference to `asyncio.create_task` results.
- **RUF018** – No assignment expressions inside `assert`.
- **RUF019** – Unnecessary key check before a dict access.
- **RUF024** – Do not pass a mutable value to `dict.fromkeys`.
- **RUF026** – `defaultdict` default factory must be callable.
- **ASYNC210** – Blocking HTTP call in an async function.
- **ASYNC220** – Blocking subprocess call in an async function.
- **ASYNC230** – Blocking file open in an async function.
- **S102** – Use of `exec`.
- **S307** – Use of `eval`.
- **S506** – Unsafe `yaml.load`; use `safe_load`.

## TypeScript

Checked with ESLint and `@typescript-eslint` on `.ts`, `.tsx`, `.js`, `.jsx`, `.mts` and `.cts` files.

- **@typescript-eslint/no-floating-promises** (`error`, `ignoreVoid: false`) – Promises must be awaited, returned, or handled with `.then`/`.catch`. Prefixing with `void` does not satisfy the rule.
- **no-debugger**, **no-var**, **no-eval**, **no-new-func** (`error`) – No `debugger`, `var`, `eval()` or `new Function()`.
- **no-self-compare**, **no-self-assign**, **no-compare-neg-zero**, **use-isnan**, **valid-typeof** (`error`) – No self comparisons/assignments, comparisons to `-0`, or `NaN`/`typeof` comparisons that can never work.
- **no-unsafe-finally**, **no-unsafe-negation**, **no-unsafe-optional-chaining** (`error`) – No control flow in `finally`, ambiguous `!a in b`, or optional chaining whose `undefined` result is used unsafely.
- **no-fallthrough**, **no-duplicate-case**, **no-dupe-else-if** (`error`) – No accidental `switch` fallthrough, duplicate cases, or duplicate `else if` conditions.
- **no-cond-assign**, **no-constant-condition** (`error`) – No assignments or constants in conditions.
- **no-sparse-arrays**, **array-callback-return**, **no-loss-of-precision**, **no-import-assign** (`error`) – No sparse arrays, callbacks missing a return, imprecise numeric literals, or assignments to imports.
- **no-async-promise-executor**, **no-promise-executor-return** (`error`) – No `async` or value-returning Promise executors.
- **no-useless-catch**, **no-unused-private-class-members** (`error`) – No `catch` that only rethrows; no unused `#private` members.
- **@typescript-eslint/await-thenable**, **no-for-in-array**, **no-duplicate-enum-values**, **no-unsafe-function-type**, **no-base-to-string**, **only-throw-error**, **no-array-delete**, **no-unsafe-declaration-merging**, **no-misused-new**, **no-misused-spread** (`error`) – Type-aware correctness checks (e.g. `await` only thenables, throw only `Error`s, no `delete` on arrays).
- **@typescript-eslint/no-misused-promises**, **switch-exhaustiveness-check** (`warn`) – Promises not used where a non-promise is expected; `switch` over unions must be exhaustive.

## React

Checked with `eslint-plugin-react-hooks` on `.js`, `.jsx`, `.ts`, `.tsx`, `.mts` and `.cts` files.

- **react-hooks/rules-of-hooks** (`error`) – Hooks must be called only at the top level of a component or custom hook, never conditionally or in loops.
- **react-hooks/exhaustive-deps** (`error`) – Hook dependency arrays must list every reactive value used inside the hook.
- **react-hooks/set-state-in-effect** (`error`) – No synchronous `setState` inside an effect; derive the value or handle it in an event instead.
- **react-hooks/set-state-in-render** (`error`) – No `setState` during render, which causes render loops.
- **react-hooks/static-components** (`error`) – Do not define components inside other components; they reset state on every render.
- **react-hooks/refs** (`error`) – Do not read or write `ref.current` during render.
