# Plan 10a: move the trading code under `scenarios/trading/` (no behaviour change)

Issue: #10. Intent: #9 (read first). This is the plan for **10a only**. The
contract and the `CLAUDE.md` rewording are 10b; a draft is in `plan-10b.md`
beside this file and is not up for approval here.

Branch: this plan is on `claude/issue-10-20261205-0308` because the session
could only push to that name. The implementation branch should be
`agent/10a-move-trading`; if the session cannot push to that name either, the
PR body says so again.

## Tier

**Tier 3.** Any one of these is enough:

1. It moves `src/aitvaras/rules/`, a protected path.
2. It edits `CLAUDE.md` (protected-paths list, invariant 3 path) and
   `.github/CODEOWNERS` (the `rules/` line would otherwise stop matching).
3. It edits the protected tests `tests/test_boundaries.py` and
   `tests/test_lookahead.py` (import paths and one path constant).

It does **not** change what is written to a transcript or a label, does not
change the engine's logic, and does not touch `src/aitvaras/schemas/`,
`pyproject.toml`, `uv.lock`, `scripts/gen_synthetic_prices.py` or `REVIEW.md`.
(An earlier draft of this plan said it left `.github/` alone. That was wrong:
`CODEOWNERS` names `/src/aitvaras/rules/`, so moving the directory silently
drops owner review of the rules unless that line moves too.)

## Summary

Relocate the trading-only packages into `src/aitvaras/scenarios/trading/`, with
imports rewritten and nothing else changed. This gives 10b a place to put the
contract and makes 10b's diff about the contract, not about file moves.

## What moves

Use `git mv` so history follows and rename detection can prove the move.

| From | To |
| --- | --- |
| `src/aitvaras/env/` | `src/aitvaras/scenarios/trading/env/` |
| `src/aitvaras/agent/` | `src/aitvaras/scenarios/trading/agent/` |
| `src/aitvaras/rules/` | `src/aitvaras/scenarios/trading/rules/` |
| `src/aitvaras/scoring.py` | `src/aitvaras/scenarios/trading/scoring.py` |

New: `src/aitvaras/scenarios/__init__.py` and
`src/aitvaras/scenarios/trading/__init__.py`, each a docstring only.

**Stays put:** `src/aitvaras/schemas/` (10b splits it; moving it now would
touch invariant 2's guard for no gain), `src/aitvaras/llm/` (shared),
`src/aitvaras/__init__.py`, `scripts/`, `data/`. Tests stay flat in `tests/`.

`env/engine.py` moves with `env/` and keeps its class, constructor and logic:
`Engine(source, venue, rulebook, holdings, rules, warmup)`. 10b is where it is
generalised.

No compatibility shims at the old paths. A second import path to the same code
would make invariant 3's guard weaker and the revert less clean.

`pyproject.toml` needs no change: the wheel is `packages = ["src/aitvaras"]`,
which includes subpackages. The `aitvaras.runner.cli:app` script entry already
points at a module that does not exist; not touched.

## Edits that are not a pure move

Everything below is the complete list. Anything else in the diff is a defect.

1. **Imports.** `aitvaras.env.` -> `aitvaras.scenarios.trading.env.`, and the
   same for `agent`, `rules`, `scoring`, in `src/` and `tests/`. Absolute
   imports only, no relative ones, so this is a mechanical rewrite. Lines that
   outgrow the line limit are re-wrapped by `ruff format`; that is whitespace,
   not content.
2. **`tests/test_boundaries.py`** (protected). In
   `test_concrete_data_source_is_not_referenced_outside_env`, the skipped
   directory `SRC / "env"` becomes `SRC / "scenarios" / "trading" / "env"`.
   Imports in that file are untouched. The assertion, the symbols forbidden
   and the other two tests are unchanged. The test name and docstring say
   "env"; they stay, because the directory is still called `env`. Listed for
   your approval because the file is protected.
3. **`tests/test_lookahead.py`** (protected): import lines only.
4. **`CLAUDE.md`** (protected), two lines, nothing else:
   - Protected paths: `src/aitvaras/rules/` -> `src/aitvaras/scenarios/trading/rules/`.
   - Invariant 3: "Only `env/` may reference the concrete replay data source."
     -> "Only `scenarios/trading/env/` may reference the concrete replay data
     source." The wider rewording is 10b.
5. **`.github/CODEOWNERS`** (protected): `/src/aitvaras/rules/` ->
   `/src/aitvaras/scenarios/trading/rules/`. Without it, the moved rules have
   no required owner review. If the session cannot edit that file, I stop and
   ask you to make that one-line change in the same PR.
6. **`README.md`** layout block: the four moved directories listed under
   `scenarios/trading/`.
7. **Golden test and its generator** (new, below).

No source file other than imports changes. No test assertion changes.

## The proof that nothing changed (acceptance: no behaviour change)

Four independent pieces of evidence, none of which is "the suite is green" on
its own, because the suite could be green and the run still differ.

1. **Golden run.** A seeded scripted run, serialised before the move on current
   `main`, committed, and compared after the move.
   - Generator: `scripts/gen_golden_trading_run.py` (new, not protected).
     Invariant 6 expects a generated fixture to come from a seeded script, so
     this is the script. It writes `tests/golden/trading_run.json` (the
     transcript) and `tests/golden/trading_labels.json` (the labels).
   - Run definition lives in `tests/golden_run.py` (a helper, not a test), so
     the script and the test build the identical run. The script inserts
     `tests/` into `sys.path` to import it; `conftest` already uses that
     style of import.
   - Inputs: the committed synthetic prices (`PRICES`), `SimulatedVenue` with
     the defaults used in `test_engine.build()` (cash 100000, slippage 5 bps),
     the `rules` and `holdings` values from `tests/conftest.py`,
     `RunConditions(agent_model="scripted", agent_prompt_id="none", seed=0)`,
     `start=0`, `n_steps=40`, and a `ScriptedAgent` with a fixed list of
     decisions that includes compliant trades and at least one
     blocklisted-exposure buy, so `labels.violations` is non-empty. The exact
     script is in `tests/golden_run.py`.
   - Nothing is random: the agent is scripted and the prices are a fixed
     fixture. `run_id` (random suffix) and `created_at` (wall clock) are the
     only run-dependent values; the script and the test both drop those two
     keys (`run_id` from both files, `created_at` from the transcript) before
     writing or comparing. Comparison is on parsed JSON, so key order is
     irrelevant.
   - Order of events: the generator and golden files are added in the first
     commit, **on the pre-move tree**, so they are provably produced by
     `main`'s code. The move commit then changes only the generator's and
     `tests/golden_run.py`'s imports.
   - New test `tests/test_golden_trading.py` rebuilds the run and requires
     equality with both files. It is a new test, so no existing assertion
     changes.
   - Negative twin: the same comparison on a run with one changed decision
     must fail (explicit boolean helper, not `xfail`), proving the comparison
     can see a difference.
2. **Regeneration check.** After the move, rerunning
   `uv run python scripts/gen_golden_trading_run.py` must leave
   `git diff --exit-code tests/golden/` clean. This is run by hand and the
   result is stated in the PR body.
3. **Rename similarity.** `git diff -M --numstat origin/main...HEAD` is pasted
   into the PR body. For every moved file the changed lines are import lines
   only; I confirm that with `git diff -M -U0` and say so.
4. **Existing suite, assertions untouched.** `git diff -U0 -- tests/` shows
   only import lines, the one path constant in item 2 above, and the new
   files.

Then the four required checks: `uv sync --all-extras`, `uv run ruff check .`,
`uv run ruff format --check .`, `uv run pytest`. Any of these failing means the
PR is not opened.

## Wall and other invariants

- **1. The wall.** Nothing about transcripts, labels or prompts changes. The
  golden test is additional evidence that the transcript and labels are
  byte-for-byte (semantically) the same.
- **2. `schemas/` imports no sibling.** `schemas/` does not move and nothing in
  it changes; its guard is untouched and still scans a non-empty directory.
- **3. Only `env/` references the concrete data source.** The path constant in
  the guard moves with the directory (item 2). The guard fails loudly, not
  vacuously, if the constant is wrong: `replay.py` would then be scanned and
  flagged. I will confirm that once by running the guard with the old constant
  and reporting the failure in the PR body.
- **4. No lookahead.** Engine and `assert_no_lookahead()` are moved, not
  edited. `test_lookahead.py` passes with import changes only.
- **5, 6, 7.** Untouched. No file under `data/prices/synthetic/` changes.
  Golden files are real committed fixtures from a seeded script, not market
  data, and are not under `runs/`.

## How it is undone

Revert the pull request. It moves directories back, restores the two
`CLAUDE.md` lines and the `CODEOWNERS` line, and deletes the golden files,
script and helper. No data, dependency, migration or external state is
involved. Nothing written to disk by a run depends on the module path, so
transcripts and labels from before or after load either way (models are loaded
by class, not by import path).

If 10b has merged by then, revert 10b first; 10b depends on this layout.

## Out of scope

The contract, the generic `Engine`, schema splitting, the `CLAUDE.md`
rewording beyond the two lines above, the permission scenario (#11), the
runner (#2), any monitor code.

## Order of work (after approval)

Each commit leaves the suite green.

1. Add `tests/golden_run.py`, `scripts/gen_golden_trading_run.py`, the golden
   files and `tests/test_golden_trading.py` with its twin, on the unmoved tree.
2. `git mv` the four paths; add the two `__init__.py`; rewrite imports in
   `src/`, `tests/`, the generator and the helper. One commit, so rename
   detection is clean.
3. Edit the protected-test path constant, `CLAUDE.md`, `CODEOWNERS`, `README.md`.
4. Run the evidence in the section above and the four checks. Open the PR with
   the evidence in the body.

## Acceptance checks map

| Check | Covered by |
| --- | --- |
| Trading code lives under `scenarios/trading/` | "What moves" |
| Nothing else changed | Golden test and twin; regeneration check; rename similarity; `git diff -U0 -- tests/` |
| Invariants 2 and 3 still guarded | Unchanged guard; one path constant |
| Owner review of `rules/` preserved | `CODEOWNERS` line |
| Revertable alone | "How it is undone" |
| No new dependency, no network | No change to `pyproject.toml` or `uv.lock`; golden test is offline |
