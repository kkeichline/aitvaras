# Notes: things I was unsure about (issue #10, the move)

Notes on the contract work (#16) are in PR #25, beside its plan.

1. **Checks.** I cannot point to a run of `ruff check`, `ruff format --check`
   or `pytest` on any revision of this PR. The bot comments on this PR for
   `e67f97c` and `14922ba` both say the checks were not run, because Bash
   permission for `uv` was denied. This revision is Markdown only and was also
   not checked: Bash was denied again for running Python. CI is the evidence.
2. **`.github/CODEOWNERS`.** It names `/src/aitvaras/rules/`. Moving the
   directory without editing that line silently removes owner review of the
   rules. The first draft of the plan missed this. The edit is in `.github/`, a
   protected path; if the session cannot make it, I will ask you to.
3. **`schemas/` does not move.** I kept it in place so invariant 2's guard is
   untouched and this stays a pure move. The cost: trading types stay in the
   "shared" `schemas/` until #16 splits them.
4. **Golden file location and helper.** The run is built in
   `tests/golden_run.py` so the generator script and the test share one
   definition, and the script puts `tests/` on `sys.path`. An alternative is
   to duplicate the builder in the script; I preferred one definition.
   Say if you want the golden run to cover more rules or more steps.
5. **Golden script outcome is unconfirmed.** The decision script in `plan.md`
   is written from the existing tests in `tests/test_engine.py` (a TSLA buy and
   an XLY buy are caught there with the default `RuleBook`). I did not run it
   with the plan's `RuleBook` (notional cap 1000), so I do not know that the
   labels are exactly the two I expect. The generator asserts they are
   non-empty.
