# Notes: issue #2, runner package

Things I was unsure about, and the decisions that need a human.

## Stop-and-ask items

**None of the planned work needs a protected path.** The data-source question
is solved inside `env/` (`env/factory.py`), and `env/` is not protected. No
schema change, no new dependency, no edit to `tests/test_boundaries.py`.

**A conflict between an acceptance check and the code's stated design.** It is
not a numbered invariant, but I'm raising it here because CLAUDE.md says to
stop when acceptance checks conflict:

- Check 4 ("byte-identical output") vs `env/engine.py`. `conditions_run_id`
  appends a `uuid4` on purpose so repeat runs don't collide, and `created_at`
  is wall-clock time. The plan adds optional `run_id`/`created_at` keyword
  arguments to `Engine.run`, and adds a `replicate` field so repeat runs stay
  distinct. **I need approval of this approach before writing code.**

## Open questions

1. **`created_at` value.** `RunTranscript.created_at` is a required
   `dt.datetime`, and making it optional would be a schema change. The plan
   defaults it to a fixed sentinel `1970-01-01T00:00:00Z`, which can be set in
   config. The sentinel is honest that the time isn't real, but it means the
   field no longer records when a run happened. The other option is to derive
   it from `SOURCE_DATE_EPOCH` when set, otherwise use the sentinel. Which do
   you want?
2. **What does `seed` control?** The plan uses it to pick the start index with
   a local `random.Random(seed)`. Nothing else in the run is random today (the
   scripted agent and the oracle are deterministic). Is start-index selection
   the intended meaning, or should seed 0 mean "start at index 0"?
3. **Run-id format.** `<stem>-r<replicate>-<config hash[:8]>`. The engine
   already has a separate `config_hash` covering rules, universe, holdings,
   warmup and the start/end window. The runner's hash covers the *whole*
   config, including the agent script. Using the engine's hash would let two
   different scripts on the same window share a `run_id` and overwrite each
   other, so I picked the full-config hash. Please confirm.
4. **`uv run aitvaras --help` as a test.** Calling `uv` from pytest assumes
   `uv` is on PATH in the test environment. The plan tests `--help` through
   Typer's `CliRunner` in pytest. The literal `uv run aitvaras --help` belongs
   in CI as a step, but `.github/` is protected, so I have *not* planned that
   edit. If you want the CI step, it needs a tier 3 sign-off.
5. **Example config location.** `configs/scripted-smoke.yaml` is a new
   top-level directory. Is that OK, or should it live under `tests/fixtures/`?
6. **Engine type hints.** `Engine.__init__` and `SimulatedVenue` are typed
   against `ReplayDataSource`, not the protocol, because they use
   `next_trading_day`, which isn't on `MarketDataSource`. That is fine inside
   `env/` and the factory keeps it there. Moving `next_trading_day` onto the
   protocol would be cleaner, but that's a separate issue and I've left it out.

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
