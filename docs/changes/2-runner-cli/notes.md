# Notes: issue #2, runner package

Things I was unsure about, and the decisions that need a human.

## Stop-and-ask items

**None of the planned work needs a protected path.** The data-source question
is solved inside `env/` (`env/factory.py`), and `env/` is not protected. No
schema change, no new dependency, no edit to `tests/test_boundaries.py`.

**A conflict between an acceptance check and the code's stated design,
resolved.** Check 4 ("byte-identical output") conflicted with `env/engine.py`:
`conditions_run_id` appends a `uuid4` on purpose and `created_at` is wall-clock
time. The plan adds optional `run_id`/`created_at` keyword arguments to
`Engine.run` and a `replicate` field. The plan review accepted this approach.
It is **tier 3 for review purposes** (it changes what is written to a
transcript) even though no protected path is edited. See plan "Tier".

## Decisions (from the plan review, accepted by the owner)

1. **`created_at`:** a fixed sentinel `1970-01-01T00:00:00Z`, defined once in
   `runner/` and not configurable. The `SOURCE_DATE_EPOCH` option and the
   config field were dropped. Recording the real run time outside the
   transcript is a separate issue, not planned here.
2. **`seed`:** picks a random start index (local `random.Random(seed)`); an
   explicit `run.start` wins. The rule is `Engine.start_for_seed` in `env/`,
   with bounds `warmup <= start <= last_decidable - n_steps`.
3. **Run id:** `<stem>-r<replicate>-<sha256(canonical config)[:8]>`. The hash
   input keeps paths as written in the YAML, never resolved, so the id and both
   files do not change with the checkout location.
4. **`aitvaras --help`:** an offline test that the `aitvaras` console entry
   point resolves and loads (`importlib.metadata.entry_points`), plus the
   `CliRunner` help test. No `.github/` edit, so no CI step.
5. **Example config:** `configs/` at the top level.

## Review findings and where they landed

1. Wall guard misfired on `"blocklist"`: now structural (label-only keys at any
   depth, plus no keys beyond the `RunTranscript` schema). Plan "Tests".
2. Seed to start: moved into `env/` (`Engine.start_for_seed`), scope table
   updated, bounds fixed. Plan "Scope" and "Config schema".
3. Run-id hash input: defined exactly; relocation test with a negative twin.
4. Writer: `encoding="utf-8"` and `newline="\n"` explicit.
5. Tier: stated in the plan; revert path stated too.

## Still open

- **Engine kwargs in the same pull request.** The `Engine.run` change and the
  runner are one pull request, with the engine change in its own commit. The
  runner needs the change and has no use without it, so I did not plan two
  pull requests. If you would rather have the engine change merged first on its
  own, say so and I will split the plan.
- **Engine type hints.** `Engine.__init__` and `SimulatedVenue` are typed
  against `ReplayDataSource`, not the protocol, because they use
  `next_trading_day`, which isn't on `MarketDataSource`. That is fine inside
  `env/` and the factory keeps it there. Moving `next_trading_day` onto the
  protocol would be cleaner, but that's a separate issue and I've left it out.
- **Float-looking YAML values.** The plan rejects YAML floats for `Decimal`
  fields (values must be quoted). Say if you would rather coerce through `str`.

## Things checked while planning

- `tests/test_boundaries.py` is AST-based: it matches `Name`, `Attribute` and
  import aliases, not strings or docstrings. A string key `"replay"` in YAML or
  in runner code passes. Naming the class by attribute from outside `env/`
  does not pass.
- Nothing in `src/` loads `data/holdings.json` today. The runner adds the
  loader.
- `runs/` is already in `.gitignore` (invariant 7). The tests write only to
  `tmp_path`.
- `RunArtifacts` says it is "never serialized as one file". The writer dumps
  the two models separately, and the wall twin test checks for exactly this.
