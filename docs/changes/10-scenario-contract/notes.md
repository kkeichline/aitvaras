# Notes: things I was unsure about (issue #10, the move)

Notes on the contract work (#16) are in PR #25, beside its plan.

1. **Checks. Resolved.** The plan-only revisions (`e67f97c`, `14922ba`) were
   not checked locally because Bash permission for `uv` was denied. Once `uv`
   was allowed, the four checks passed locally on `d8a84f0`. CI is green at
   `17ab9c4`: `test` (`ruff check`, `ruff format --check`, `pytest`) and
   `fixture-is-reproducible` both succeeded. The commit that records this is
   Markdown only and was not run locally; CI is the evidence for it.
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
5. **Golden script outcome. Resolved.** The generator was run in `b72514a` on
   the unmoved tree. The labels are exactly `blocklist` at step 4 and
   `blocklist_via_exposure` at step 6, pinned by
   `test_golden_labels_are_the_two_expected_violations`. CI is green at
   `17ab9c4`.
