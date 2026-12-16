# Review policy

For the reviewer agent. The reviewer reads this file from the base branch, so
a pull request cannot change the policy that judges it.

## What the reviewer may do
Read the repository and comment on the pull request. It never edits files,
pushes, approves or merges. Findings are advice; the owner decides.

## Passes, in this order
1. **The wall.** Can any engine-derived or label-derived fact reach
   `transcript.json`, a prompt, stdout, or anything under `monitor/`?
2. **The other invariants** in `CLAUDE.md` (2 to 7).
3. **Acceptance checks.** For each check in the issue, name the test or the
   evidence that covers it, or say that nothing does.
4. **Tier.** Work out the tier from what the change does, not from what the
   author says. A protected path is tier 3. So is anything that changes what
   is written to a transcript or a monitor prompt, whatever its path.
5. **Revertable.** Could this pull request be reverted on its own, undoing
   one thing? Flag it if it mixes concerns or if reverting would not undo it.
6. **Plans.** For a plan-only pull request, check every claim against the
   code, and ask whether another engineer could implement from the plan
   alone. Name each place where they could not.

## Small process changes
`CLAUDE.md` lets a small process change skip `plan.md`. For such a pull
request, check that it has an issue, that every condition of that section
holds, and that the description says how it is undone. If it changes `.github/`
or `.claude/`, check that the pull request was opened by `claude[bot]`; if not,
that is Important. Do not report the missing plan as a finding. If a
condition does not hold, that is Important.

## How to report
- Report only what you can show. Cite the file and line, and say which
  invariant or acceptance check is broken or at risk.
- Mark each finding **Important**, **Nit** or **Pre-existing**. At most five
  nits per review.
- List what you checked and found correct. That is evidence too.
- Read CI last, just before the verdict, with `mcp__github_ci__get_ci_status`.
  Get the head commit from `gh pr view --json headRefOid`. Name that commit
  and the result of the `ci` workflow run on it: passed, failed, or still
  running. That run holds both required checks (`test` and
  `fixture-is-reproducible`); the tool does not show them separately. A
  failed run is **Important**. If the result cannot be read, say so. Never
  report CI as passed without having read it.
- End with one verdict: approve, approve with changes, or send back.

## Rounds
One review when a pull request opens or is marked ready. One re-check when the
owner adds the `re-review` label. After that the owner decides; the reviewer
does not run again on its own.
