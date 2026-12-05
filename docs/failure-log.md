# Failure log

Every miss becomes a permanent check. When something slips through a stage,
add a row, and put the fix into one of four places: the instruction file
(`CLAUDE.md`), a test, a CI check, or the reviewer's criteria.

| Date | What slipped | Stage that should have caught it | Fix went into |
| --- | --- | --- | --- |
| 2026-12-03 | Plan-only PR #3 opened with `ruff format --check` failing: ruff formats Python code blocks in `plan.md` | Plan (the agent's pre-PR commands); CI caught it | `CLAUDE.md`, Commands |
| 2026-12-04 | The reviewer did not run on PR #12: the action rejects runs started by a bot, and the Claude app opened the pull request | Review (workflow setup); the check failed red | CI check: `allowed_bots` in `claude-review.yml` |
| 2026-12-04 | The agent could not use the required `agent/<issue>-<slug>` branch on #10: started from an issue, the action pushes only to `claude/issue-*` | Instruction file (the rule conflicted with the tool); the agent reported it | `CLAUDE.md`, How to work |
