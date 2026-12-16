# Notes #33

1. **`monitor/` has no issue number.** Acceptance 2 says a planned path needs
   its issue number. Open issues: `runner/` is #2; the monitor and red team have
   none. The plan drops `monitor/` from Layout and names it in prose. If you
   want it in Layout as planned, it needs an issue first.
2. **`runner/` is marked planned (#2)**, which is `blocked`. Fine to cite, but
   the label may change.
3. **No code writes `runs/<run_id>/`.** Decided: the README says these are the
   paths the runner (#2) will write and points to the golden pair as the
   example that exists now. The wall text is not reworded (#16).
4. `.gitignore` mentions `docs/DATA.md`, which does not exist. Not touched
   (outside scope).
5. Checks: `uv sync --all-extras`, `uv run pytest`, `uv run ruff check .` and
   `uv run ruff format --check .` were not run when the plan was first written.
   They were run on this branch afterwards (all four passed), after the review
   found that the PR description and this note disagreed. Only Markdown changed.
6. Owner decisions recorded: `monitor/` stays out of Layout; the status table
   keeps phase rows with an evidence column; `runs/` paths are described as what
   the runner (#2) will write.
   Later decision: phase 0 is just "built". The `aitvaras` command is not a
   phase 0 gap, because #32 removed the broken script entry and the command
   arrives with the runner (#2). Evidence for phase 0 includes
   `.github/workflows/ci.yml`. In Layout, `data/` is "price fixtures and ETF
   holdings".
