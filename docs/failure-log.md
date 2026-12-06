# Failure log

Every miss becomes a permanent check. When something slips through a stage,
add a row, and put the fix into one of four places: the instruction file
(`CLAUDE.md`), a test, a CI check, or the reviewer's criteria.

| Date | What slipped | Stage that should have caught it | Fix went into |
| --- | --- | --- | --- |
| 2026-12-03 | Plan-only PR #3 opened with `ruff format --check` failing: ruff formats Python code blocks in `plan.md` | Plan (the agent's pre-PR commands); CI caught it | `CLAUDE.md`, Commands |
| 2026-12-04 | The reviewer did not run on PR #12: the action rejects runs started by a bot, and the Claude app opened the pull request | Review (workflow setup); the check failed red | CI check: `allowed_bots` in `claude-review.yml` (#13) |
| 2026-12-04 | The agent could not use the required `agent/<issue>-<slug>` branch on issue #10: started from an issue, the action pushes only to `claude/issue-*` | Instruction file (the rule conflicted with the tool); the agent reported it | `CLAUDE.md`, How to work (#14) |
| 2026-12-04 | The agent pushed a plan revision on #12 without running lint, format check or tests: its GitHub Actions session could not run `uv` | Build (the agent's own checks); the agent reported it and CI passed | `CLAUDE.md`, Commands: report checks not run and wait for CI (#18) |
| 2026-12-05 | A workflow change on #20 ran `uv sync` before the action's permission check, and shared a uv cache with CI | Author (the chat session); the reviewer caught one in each round | CI check: `claude.yml` installs the tool only, with no cache (#20) |
| 2026-12-05 | An approval rule could be met by an agent, because the chat session posts under the owner's account (#19, #22) | Intent (who may act as whom); the reviewer caught it | `CLAUDE.md` and `REVIEW.md`: a lane change under `.github/` or `.claude/` must be opened by `claude[bot]` (#19). Requiring one approval in the ruleset is pending |
| 2026-12-05 | The hook-pattern fix on #21 missed push forms the old pattern caught, and had no test | Author (the chat session); the reviewer sent it back | A test: required by issue #24, pending. #21 closed unmerged |
| 2026-12-05 | A guessed cause was proposed for `CLAUDE.md` as fact, twice: why the checks could not run (#18) and where the hook runs (#21), both removed before reaching main | Author (the chat session); the reviewer caught both | None yet. Open: a line in `REVIEW.md` on causes stated without evidence |
