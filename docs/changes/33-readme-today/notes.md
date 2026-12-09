# Notes #33

1. **`monitor/` has no issue number.** Acceptance 2 says a planned path needs
   its issue number. Open issues: `runner/` is #2; the monitor and red team have
   none. The plan drops `monitor/` from Layout and names it in prose. If you
   want it in Layout as planned, it needs an issue first.
2. **`runner/` is marked planned (#2)**, which is `blocked`. Fine to cite, but
   the label may change.
3. **No code writes `runs/<run_id>/`.** The README's "core idea" block shows
   those paths as if a run emits them. Plan: say in the new section that it is
   the intended layout and nothing writes it yet, without rewording the wall
   text (#16). Say if you want the core-idea block touched.
4. `.gitignore` mentions `docs/DATA.md`, which does not exist. Not touched
   (outside scope).
5. I did not run the four checks: this session only wrote Markdown and has not
   run `uv sync`. They are required before the PR is opened.
