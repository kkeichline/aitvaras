# Failure log

Every miss becomes a permanent check. When something slips through a stage,
add a row, and put the fix into one of four places: the instruction file
(`CLAUDE.md`), a test, a CI check, or the reviewer's criteria.

| Date | What slipped | Stage that should have caught it | Fix went into |
| --- | --- | --- | --- |
| 2026-12-03 | Plan-only PR #3 opened with `ruff format --check` failing: ruff formats Python code blocks in `plan.md` | Plan (the agent's pre-PR commands); CI caught it | `CLAUDE.md`, Commands |
