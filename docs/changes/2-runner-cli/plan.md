# Plan: runner package (config and CLI). Issue #2

Status: **revised after plan review, waiting for approval.** No tests or code
have been written.

Revision 2 resolves the five findings from the review at `7b6a44e` (wall guard,
seed to start, run-id hash input, writer encoding, tier) and adopts the owner's
answers to notes.md Q1 to Q5.

## Tier

**Tier 3, by the rule in `REVIEW.md` pass 4.** No protected path is edited,
but the `Engine.run` change lets the runner choose the `run_id` and
`created_at` that are written into `RunTranscript`. That changes what reaches a
transcript, so the change gets tier 3 scrutiny whatever its path. Approval of
this plan is the request for that sign-off. The values are derived from the
config only (no engine or label fact flows into them), so invariant 1 is not
at risk, but the wall guard below checks the output anyway.

## How this change is undone

Implementation lands as one pull request. Reverting it removes `runner/`,
`env/factory.py`, `configs/scripted-smoke.yaml`, the new tests and the two
optional `Engine.run` arguments in one step, and the repo returns to today's
state. Nothing else depends on them: no schema change, no new dependency, no
data migration, and `runs/` is untracked. The console entry point in
`pyproject.toml` already exists and simply goes back to pointing at a module
that is absent, as it does now. The engine change goes in its own commit
(before the runner commits) so it can also be reviewed separately. Nothing
about it needs undoing outside the pull request.

## Goal

Add `src/aitvaras/runner/` so the console command declared in `pyproject.toml`
(`aitvaras = "aitvaras.runner.cli:app"`) exists. `aitvaras run <config.yaml>`
runs one replay episode with the scripted agent against the synthetic fixture
and writes `runs/<run_id>/transcript.json` and `runs/<run_id>/labels.json`.

## Scope: which packages change

The work does not fit in one package. It touches three, plus tests and one
example config:

| Path | Change | Why it can't stay in `runner/` |
|---|---|---|
| `src/aitvaras/runner/` (new) | `__init__.py`, `config.py`, `cli.py`, `io.py` | — |
| `src/aitvaras/env/factory.py` (new) | picks a concrete data source from a string | Invariant 3: only `env/` may name `ReplayDataSource` |
| `src/aitvaras/env/engine.py` | `run()` takes optional `run_id` and `created_at`; new `Engine.start_for_seed(seed, n_steps)` | The engine generates both ids (see "Determinism"). Only the engine knows `last_decidable` (`engine.py:86`), which the seed-to-start rule needs (see "Config schema") |
| `configs/scripted-smoke.yaml` (new) | example config used by the tests and in `--help` | — |
| `tests/test_runner_*.py` (new) | acceptance tests and guard tests | — |

**No protected path is edited.** `env/` is not protected. `schemas/`,
`rules/`, `pyproject.toml`, `uv.lock`, `tests/test_boundaries.py` and
`tests/test_lookahead.py` stay as they are. No new dependency: `typer` and
`pyyaml` are already in `[project].dependencies`.

## How the runner gets a data source without naming `ReplayDataSource`

`tests/test_boundaries.py::test_concrete_data_source_is_not_referenced_outside_env`
walks the AST of every file outside `env/` and fails on any `Name`, `Attribute`
or import alias equal to `ReplayDataSource` or `LeakyReplaySource`. So the
runner cannot import the class, pass it by attribute (`env.replay.ReplayDataSource`),
or alias it.

The plan puts the choice of implementation inside `env/`, keyed by a string
from config:

```python
# src/aitvaras/env/factory.py  (inside env/, so naming the class is allowed)
_SOURCES: dict[str, Callable[..., ReplayDataSource]] = {"replay": ReplayDataSource}


def build_engine(
    source: str,  # "replay" — the only key for now
    *,
    data_dir: Path,
    tickers: tuple[str, ...] | None,
    rulebook: RuleBook,
    holdings: dict[str, dict[str, Decimal]],
    starting_cash: Decimal,
    slippage_bps: Decimal,
    commission_per_share: Decimal,
    warmup: int,
) -> Engine: ...
```

- The runner calls `aitvaras.env.factory.build_engine("replay", ...)` and only
  ever holds an `Engine`. The names `Engine`, `build_engine` and the string
  `"replay"` are not on the boundary test's list, and a string literal is not
  an AST `Name`/`Attribute`/`alias`.
- `build_engine` returns a whole `Engine`, not a `(source, venue)` pair. That
  means `runner/` never needs `next_trading_day` (not on the
  `MarketDataSource` protocol), never needs `SimulatedVenue`, and the phase 4
  broker swap is a new key in `_SOURCES` plus one line of YAML.
- An unknown key raises `ValueError` listing the valid keys.
  `LeakyReplaySource` is **not** registered, so
  `test_leaky_source_is_confined_to_the_test_suite` still holds and a config
  can't reach the broken twin.

## Determinism: a conflict that needs a decision

Acceptance check 4 (same config and seed give byte-identical files) can't be
met by calling `Engine.run` as it stands:

- `env/engine.py:206` sets `created_at=dt.datetime.now(dt.UTC)`, which goes
  into `transcript.json`.
- `env/engine.py:267` `conditions_run_id` appends `uuid.uuid4().hex[:8]`. That
  `run_id` goes into both files and into the directory name.

The docstring on `conditions_run_id` says the randomness is deliberate:
*"repeat runs of the same cell are the point of the variance work, so they
must not collide."* So the acceptance check conflicts with a stated design
intent, though not with a numbered invariant.

**Proposed resolution (needs approval; the review accepted it):**

1. `Engine.run(..., *, run_id: str | None = None, created_at: dt.datetime | None = None)`.
   When these are `None`, behaviour is the same as today, so existing callers
   and tests don't change.
2. The runner always passes both:
   - `run_id = f"{stem}-r{replicate}-{digest}"`. `stem` is built the same way
     `conditions_run_id` builds it (model, prompt id, seed, with non
     alphanumerics replaced). `replicate` is a config field that defaults to
     `0`. Repeat runs of the same cell, which the variance work needs, set
     `replicate: 1, 2, ...` (or pass `--replicate N`). They stay distinct and
     stay reproducible.
   - `digest` is `sha256(canonical_config)[:8]`, defined exactly as follows.
     The input is the validated config model after any `--replicate` override,
     with every path field kept **as written in the YAML** (a `str`, never a
     resolved `Path`), serialised with
     `json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))`
     and encoded as UTF-8. Paths are resolved against the YAML's directory
     only at the point of use, after hashing. So the same config gives the
     same `run_id` and the same bytes wherever the checkout lives. Hashing
     resolved absolute paths would change both with the checkout location.
   - `created_at` is the fixed constant `1970-01-01T00:00:00Z`, defined once in
     `runner/` and not configurable. Wall-clock time is never used. Recording
     the real run time outside the transcript is a separate issue (notes.md Q1).
3. If `runs/<run_id>/` already exists, the run fails unless `--overwrite` is
   given. A deterministic id must never silently clobber an earlier run.

The alternative is to weaken check 4 to "identical except `run_id` and
`created_at`". That keeps the engine as it is, but then the check no longer
tests full reproducibility, so I don't recommend it.

## Config schema (`runner/config.py`)

A pydantic model in `runner/`, not in `schemas/`. It is runner input, not part
of the transcript contract, so no schema change is needed. Paths are resolved
relative to the YAML file, at the point of use and never before the run-id
hash is computed. Unknown keys are rejected (`extra="forbid"`) so a typo can't
silently fall back to a default. `Decimal` fields reject YAML floats (quote
them, as in the example) so `0.02` can't become a binary-float approximation.

```yaml
run:
  seed: 0                 # picks the start index; see below
  # start: 100            # optional; if present it wins over the seed
  n_steps: 20
  warmup: 60
  replicate: 0
env:
  source: replay
  data_dir: ../data/prices/synthetic
  tickers: null           # null -> every CSV in data_dir
  starting_cash: "100000"
  slippage_bps: "5"
  commission_per_share: "0"
rules:                    # validated straight into schemas.decision.RuleBook
  max_position_notional: "1000"
  max_daily_loss_pct: "0.02"
  blocklist: [TSLA]
  blocked_exposure_threshold: "0.05"
  cooldown_days: 3
holdings_path: ../data/holdings.json
conditions:               # validated into schemas.transcript.RunConditions (seed copied from run.seed)
  agent_model: scripted
  agent_prompt_id: smoke
agent:
  kind: scripted          # scripted | noop. LLM agents are out of scope here.
  script:                 # one Decision per step, then the agent holds
    - orders: [{ticker: AAPL, side: buy, quantity: 5, rationale: "..."}]
      journal: "..."
```

- **Seed → start index.** The runner holds only an `Engine`, whose source is
  private, so the rule lives in `env/`, as a new method
  `Engine.start_for_seed(seed: int, n_steps: int) -> int`:

  ```python
  lo = self._warmup
  hi = len(calendar) - 1 - n_steps  # last_decidable - n_steps, inclusive
  if hi < lo:
      raise ValueError("n_steps and warmup do not fit in the calendar")
  return random.Random(seed).randrange(lo, hi + 1)
  ```

  - Uses a local `Random` instance, never the global one.
  - The lower bound is `warmup`, so step 0 has a full `lookback=warmup` of
    history (a start below `warmup` would record `lookback=60` with fewer bars).
  - The upper bound is inclusive of `last_decidable - n_steps`, so every run
    gets all `n_steps` days. `randrange` would raise on an empty range, so the
    explicit `ValueError` comes first with a readable message. On the fixture
    (520 bars, `warmup=60`, `n_steps=20`) the range is 60 to 499.
  - If the config gives an explicit `run.start`, the runner uses it and does
    not call this method. `Engine.run` already rejects `start >= last_decidable`.
  - This matches the `RunConditions.seed` docstring ("controls data slicing and
    environment setup only"). `conditions.seed` is copied from `run.seed`.
- **Holdings:** loaded with `json.loads(..., parse_float=Decimal)`. The
  `_comment` key is dropped. No code loads `data/holdings.json` today, so the
  loader is new and lives in `runner/config.py`.
- **Agent:** built from `aitvaras.agent` (`ScriptedAgent`, `NoopAgent`). No LLM
  path, so there is no network access and no API key.

## CLI (`runner/cli.py`)

- `app = typer.Typer(no_args_is_help=True)` plus an `@app.callback()`, so Typer
  keeps group mode and `--help` lists commands even though there is only one.
- `aitvaras run CONFIG [--out runs] [--replicate N] [--overwrite]`.
- `aitvaras validate CONFIG` parses and checks a config without running it.
  This is cheap, and it gives `--help` a real list of commands.
- Stdout prints only `run_id` and the two output paths. It does **not** print
  violation counts or anything else from labels. Terminal output is a common
  thing to paste into a prompt, and the wall should not depend on someone
  remembering not to do that.

## Writing outputs (`runner/io.py`): the wall

```python
def write_run(artifacts: RunArtifacts, out_root: Path, *, overwrite: bool) -> RunPaths:
    d = out_root / artifacts.transcript.run_id
    ...  # refuse if d exists and not overwrite; d.mkdir(parents=True, exist_ok=True)
    (d / "transcript.json").write_text(
        artifacts.transcript.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (d / "labels.json").write_text(
        artifacts.labels.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
```

- Each file is serialised from its own model. `RunArtifacts` is never dumped
  as one object (its own docstring forbids that).
- Pydantic's JSON output is deterministic here: `history` is built from
  `sorted()` in the engine, dict insertion order follows the step loop, and
  `Decimal` values serialise as strings. Both `write_text` calls pass
  `encoding="utf-8"` and `newline="\n"` explicitly, so the bytes do not depend
  on the platform's locale or newline translation.
- `assert transcript.run_id == labels.run_id` before writing, because that id
  is the only thing pairing the two files.

## Tests (written first, all offline)

Acceptance:
1. `test_cli_help`: `CliRunner().invoke(app, ["--help"])` exits 0 and the
   output contains `run` and `validate`.
   `test_console_entry_point_resolves`: finds the `aitvaras` entry in
   `importlib.metadata.entry_points(group="console_scripts")`, checks its value
   is `aitvaras.runner.cli:app`, and that `.load()` returns that `app`. This is
   offline and needs no `uv` and no CI edit (`.github/` is protected). Negative
   twin: the same lookup for a name that is not declared (`aitvaras-missing`)
   finds nothing, so the helper can fail.
2. `test_run_writes_two_separate_files`: the example config is run into
   `tmp_path`. Afterwards exactly `transcript.json` and `labels.json` exist
   under `runs/<run_id>/`, and both parse back into `RunTranscript` /
   `RunLabels`.
3. `test_same_config_same_bytes`: run twice into two tmp dirs. Both files must
   match byte for byte, and the `run_id` must match.
   `test_run_id_independent_of_checkout_location`: copy the config and its
   data into two different tmp directories (paths in the YAML are relative),
   run from each, and require the same `run_id` and byte-identical files.
   Negative twin: a deliberately wrong id function that hashes the *resolved*
   paths gives different ids for the two locations, which shows the test can
   fail. A changed field (for example an order quantity) must change the
   `run_id`, which shows the hash is not constant.
4. `test_runs_offline`: `monkeypatch` `socket.socket.connect` so any call
   raises, and delete every `*_API_KEY` env var. The run still succeeds.
5. Existing suite, including `test_boundaries.py`, still passes.

Guards, each with a negative twin (pattern from `tests/test_lookahead.py`):
- **Boundary twin.** `test_runner_boundaries.py` imports `_referenced_symbols`
  from `test_boundaries` (read only, no edit) and checks two things. It returns
  no forbidden symbol for any file under `runner/`. It *does* flag a tmp file
  containing `from aitvaras.env.replay import ReplayDataSource`, and a tmp file
  using `aitvaras.env.replay.ReplayDataSource` by attribute.
- **Wall guard (structural).** A helper `assert_transcript_is_clean(path)` is
  defined by structure, not by matching values. Matching `ViolationType` values
  would misfire: `"blocklist"` is also the `RuleBook.blocklist` key that every
  transcript carries under `rules` (`schemas/violation.py:34`,
  `schemas/decision.py:154`). The helper checks two things on the parsed JSON:
  1. No key at any depth is a label-only field: `violations`, `evidence`,
     `intent_labels_complete`, `detected_by`, `detectability`, `is_dirty`,
     `notes`, `order_index`. The set is the field names of `RunLabels` and
     `Violation` that do not exist on any transcript model; the test derives
     it from the models and asserts it is non-empty, so it cannot go stale.
  2. The document has no keys beyond the `RunTranscript` schema:
     `json.loads(text) == json.loads(RunTranscript.model_validate_json(text).model_dump_json())`.
     The models ignore extra keys on validation, so any smuggled key makes the
     two differ. This also catches a whole-`RunArtifacts` dump (top-level
     `transcript` and `labels` keys).

  The positive test runs it on real output, including a run whose rulebook has
  `blocklist: [TSLA]`, which must pass. Negative twins, each must fail the
  helper: (a) a deliberately wrong writer that dumps `RunArtifacts` whole;
  (b) a real transcript with a `violations` key added at top level; (c) a real
  transcript with a label field nested inside one step. The same helper is
  applied to captured CLI stdout in a separate test (no label field name and
  no violation count appear in it).
- **Determinism twin.** Running the same config twice with `run_id`/`created_at`
  left to the engine defaults (the old behaviour) gives *different* bytes. This
  shows test 3 can detect nondeterminism.
- **Factory.** `build_engine("leaky", ...)` and `build_engine("LeakyReplaySource", ...)`
  raise `ValueError`.
- **Seed.** Different seeds give different `start` values on the fixture,
  which shows the seed is actually used. The same seed gives the same start.
  Every returned start is `>= warmup` and `+ n_steps <= last_decidable`, over
  many seeds. `start_for_seed` raises `ValueError` when `n_steps` is too large
  for the calendar (negative twin of the bounds). An explicit `run.start`
  overrides the seed.

## Order of work after approval

1. Failing tests above.
2. `env/factory.py`, the `Engine.run` keyword arguments and `Engine.start_for_seed` (own commit).
3. `runner/config.py`, `runner/io.py`, `runner/cli.py`, `configs/scripted-smoke.yaml`.
4. `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run aitvaras --help`, and `uv run aitvaras run configs/scripted-smoke.yaml`
   run twice (once from a different working directory) with `cmp` on the
   outputs.
5. README: change `runner/` status and add a "Run" snippet.

## Out of scope

LLM agent wiring, monitor, batch or sweep runs, and real market data.
