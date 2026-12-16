# Plan #34: license the repository under Apache-2.0

Issue: #34. The owner has decided on Apache-2.0.

## Tier

**Tier 3.** `pyproject.toml` is a protected path. Nothing under `src/` or
`tests/` changes. #32 (which also edits `pyproject.toml`) has merged, so this
change starts from a `pyproject.toml` that already has no `[project.scripts]`.

## Change

Four files change: two in the implementation, plus this plan and its notes:

1. **`LICENSE`** (new, repository root): the Apache License 2.0 text,
   unmodified, from GitHub:

   ```
   gh api licenses/apache-2.0 --jq .body > LICENSE
   ```

   Do not type it, trim it or fill in the appendix placeholders. The text is
   202 lines, 11358 bytes; `sha256sum` is
   `c95bae1d1ce0235ecccd3560b772ec1efb97f348a79f0fbe0a634f0c2ccefe2c`.
2. **`pyproject.toml`**: two lines added to `[project]`, directly after
   `readme = "README.md"`:

   ```toml
   license = "Apache-2.0"
   license-files = ["LICENSE"]
   ```

   - `license` is the SPDX expression (PEP 639). It is the field that names the
     licence, and tools and PyPI read it. The older `license = { text = ... }`
     table and the `License ::` classifier are deprecated by PEP 639 and are
     not used.
   - `license-files` makes the build ship `LICENSE` inside the wheel
     (`*.dist-info/licenses/LICENSE`) and the sdist (at the project root).
     Without it a built copy would name the
     licence but not carry the text. hatchling also picks up `LICENSE*` by
     default, but listing it makes the intent explicit and fails the build if
     the file is missing.
   - No other field, table, version or dependency changes. `[build-system]`
     stays as it is: current hatchling already understands both fields (see
     the trial below), and the issue allows nothing else in this file to change.
3. **`docs/changes/34-apache-license/`**: this plan and `notes.md`.

Nothing else: no source headers, no `NOTICE` file, no README edit.

## How the licence text is checked

- The file is produced by the command above and is never edited.
- Implementer re-runs `gh api licenses/apache-2.0 --jq .body | sha256sum` and
  `sha256sum LICENSE`; the two must match, and `git diff --stat` must show
  `LICENSE` as 202 insertions.
- Cross-check against apache.org: `LICENSE-2.0.txt` differs from GitHub's body
  only by one leading and one trailing blank line (checked with whitespace
  stripped from line ends). The words are identical.

## Does `uv.lock` change?

**No.** `uv.lock` records the editable root package's name, version, source,
dependencies, extras and dev-dependencies. It has no licence field, and
`[build-system]` requirements are not locked. No dependency changes.

Checked, not just read: on a scratch copy with the two lines added,
`uv lock --check` exits 0 and `uv build --wheel` succeeds with
`License-Expression: Apache-2.0` and `License-File: LICENSE` in `METADATA`,
and `LICENSE` inside the wheel. The implementer repeats `uv lock --check` on
the real tree; if uv rewrites the lock, stop, record it in `notes.md`, and ask.

## Acceptance checks

1. `LICENSE` at the root; its hash equals GitHub's body (above).
2. `git diff` on `pyproject.toml` shows only the two added lines.
3. `git diff --stat` shows no change to `uv.lock`; `uv lock --check` passes.
4. `git diff --stat` lists only `LICENSE`, `pyproject.toml` and the two files
   under `docs/changes/34-apache-license/`.
5. `uv sync --all-extras`, `uv run pytest`, `uv run ruff check .` and
   `uv run ruff format --check .` all pass.

No test is added: there is no behaviour in `src/` to guard, and a test pinning
licence text would only restate the file.

## Invariants

None are in play. The change cannot reach a transcript, label, prompt or
anything under `monitor/`, and it touches no fixtures or data.

## How it is undone

Revert the pull request. That removes `LICENSE` and the two `pyproject.toml`
lines. It does not withdraw the licence from copies already taken. The owner
accepts this.

## Branch

Plan is on `claude/issue-34-20261216-2203`, the branch the GitHub action
created. The pull request is a draft with `Closes #34` and holds the plan
only; the implementation commits follow on this branch after approval.
