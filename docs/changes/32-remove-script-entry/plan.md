# Plan #32: remove the `aitvaras` script entry until the runner exists

Issue: #32. Restored by: #2 (the runner, currently blocked).

## Tier

**Tier 3.** `pyproject.toml` is a protected path. The change touches nothing
under `src/` or `tests/`, and does not touch `uv.lock` (see below).

## Problem

`pyproject.toml` declares:

```toml
[project.scripts]
aitvaras = "aitvaras.runner.cli:app"
```

`src/aitvaras/runner/` does not exist, so `uv run aitvaras --help` raises
`ModuleNotFoundError`. The entry promises a command that cannot run.

## Change

In `pyproject.toml`, delete the `[project.scripts]` table (the header and its
one line, plus the blank line that follows it). Nothing else changes:

- `typer>=0.15` stays in `dependencies`; #2 needs it.
- No other table, version or dependency is touched.

Only `pyproject.toml`, this plan and `notes.md` beside it are edited.

## Does `uv.lock` change?

**Expected: no.** For the editable root package, `uv.lock` records its name,
version, source, dependencies, `[package.optional-dependencies]` (`litellm`)
and `[package.dev-dependencies]` (`pytest`, `pytest-cov`, `ruff`). It has no
entry-point field, so it does not record `[project.scripts]`. Dependencies are
unchanged, so the lock should stay valid. This is read from the file and is
unverified until the implementer runs `uv lock --check`.

The implementer must confirm with `uv lock --check` (exit 0, no diff). If uv
does rewrite the lock, that is a surprise: stop, record it in `notes.md`, and
ask.

## Acceptance checks

1. `[project.scripts]` is gone from `pyproject.toml`; `git diff` on that file
   shows only that removal.
2. `git diff --stat` shows no change to `uv.lock`, and `uv lock --check`
   passes.
3. `uv run pytest`, `uv run ruff check .` and
   `uv run ruff format --check .` pass, plus `uv sync --all-extras`. A
   removed script entry cannot break an existing test; if one fails, stop and
   ask rather than editing it.
4. After `uv sync --all-extras` on the changed `pyproject.toml` (so no stale
   `.venv/bin/aitvaras` remains), `uv run aitvaras --help` fails with a
   non-zero exit because the command cannot be spawned, and no
   `ModuleNotFoundError` traceback appears. This is a manual check, not a test.
5. The pull request description says that issue #2 restores the entry.

No new test is added: there is no behaviour in `src/` to guard, and a test
asserting the absence of a script would have to be deleted by #2.

## Invariants

None are in play. The change cannot reach a transcript, a label, a prompt or
anything under `monitor/`, and it touches no data files.

## How it is undone

Revert the pull request. That restores the `[project.scripts]` table exactly.
Reverting is only useful once `aitvaras.runner.cli:app` exists; #2 is expected
to re-add the entry itself in the same pull request that adds the module.

## Branch

Plan is on `claude/issue-32-20261209-0223`, the branch the GitHub action
created. The plan is approved. The pull request keeps `Closes #32` and stays
a draft until the `pyproject.toml` commit lands on this branch, so plan and
change merge together.
