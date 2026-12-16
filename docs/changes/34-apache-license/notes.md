# Notes #34

Points the author was unsure about when writing the plan.

1. **`license-files` is an addition the issue did not spell out.** The issue
   says `pyproject.toml` "names the licence" and the plan says which fields.
   `license-files` is included so built artefacts carry the text. If the owner
   wants only `license`, drop that line; hatchling still bundles `LICENSE` by
   default.
2. **Hatchling version.** `[build-system]` is unpinned, so PEP 639 fields rely
   on a recent hatchling (>= 1.27). The trial build used the current one and
   worked. Not pinned here because the issue forbids other `pyproject.toml`
   changes.
3. **Copyright holder.** The unmodified text has no holder line, and there is no
   NOTICE file, per the issue. Nothing in the repo names a holder.
4. **Checks not yet run on the real tree.** The trial was on a scratch copy.
   The four checks run at implementation.
