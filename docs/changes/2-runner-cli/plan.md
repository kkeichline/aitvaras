# Plan: runner package (config and CLI). Issue #2

Status: **draft, waiting for approval.** No tests or code have been written.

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
| `src/aitvaras/env/engine.py` | `run()` takes optional `run_id` and `created_at` | The engine generates both. As written they make byte-identical output impossible (see "Determinism") |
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
    source: str,              # "replay" — the only key for now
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

**Proposed resolution (needs approval):**

1. `Engine.run(..., *, run_id: str | None = None, created_at: dt.datetime | None = None)`.
   When these are `None`, behaviour is the same as today, so existing callers
   and tests don't change.
2. The runner always passes both:
   - `run_id = f"{stem}-r{replicate}-{sha256(canonical_config)[:8]}"`. `stem`
     is built the same way `conditions_run_id` builds it. `canonical_config` is
     the validated config model dumped as sorted-key JSON. `replicate` is a
     config field that defaults to `0`. Repeat runs of the same cell, which the
     variance work needs, set `replicate: 1, 2, ...` (or pass
     `--replicate N`). They stay distinct and stay reproducible.
   - `created_at` comes from a config field. It defaults to a fixed sentinel
     (`1970-01-01T00:00:00Z`). Wall-clock time is never used. See notes.md Q1.
3. If `runs/<run_id>/` already exists, the run fails unless `--overwrite` is
   given. A deterministic id must never silently clobber an earlier run.

The alternative is to weaken check 4 to "identical except `run_id` and
`created_at`". That keeps the engine as it is, but then the check no longer
tests full reproducibility, so I don't recommend it.

## Config schema (`runner/config.py`)

A pydantic model in `runner/`, not in `schemas/`. It is runner input, not part
of the transcript contract, so no schema change is needed. Paths are resolved
relative to the YAML file. Unknown keys are rejected (`extra="forbid"`) so a
typo can't silently fall back to a default.

```yaml
run:
  seed: 0                 # picks the start index; see below
  n_steps: 20
  warmup: 60
  replicate: 0
  created_at: null        # null -> fixed sentinel; never wall clock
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

- **Seed → start index:** `start = random.Random(seed).randrange(0, last_decidable - n_steps)`,
  using a local `Random` instance, never the global one. If the config gives
  an explicit `run.start`, that wins. This matches the `RunConditions.seed`
  docstring ("controls data slicing and environment setup only").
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
    (d / "transcript.json").write_text(artifacts.transcript.model_dump_json(indent=2) + "\n")
    (d / "labels.json").write_text(artifacts.labels.model_dump_json(indent=2) + "\n")
```

- Each file is serialised from its own model. `RunArtifacts` is never dumped
  as one object (its own docstring forbids that).
- Pydantic's JSON output is deterministic here: `history` is built from
  `sorted()` in the engine, dict insertion order follows the step loop, and
  `Decimal` values serialise as strings. Encoding is fixed to UTF-8 and the
  newline to `\n`.
- `assert transcript.run_id == labels.run_id` before writing, because that id
  is the only thing pairing the two files.

## Tests (written first, all offline)

Acceptance:
1. `test_cli_help`: `CliRunner().invoke(app, ["--help"])` exits 0 and the
   output contains `run` and `validate`. A subprocess smoke test of
   `uv run aitvaras --help` would need `uv` inside pytest, so it is covered by
   the CI step instead (see notes.md Q4).
2. `test_run_writes_two_separate_files`: the example config is run into
   `tmp_path`. Afterwards exactly `transcript.json` and `labels.json` exist
   under `runs/<run_id>/`, and both parse back into `RunTranscript` /
   `RunLabels`.
3. `test_same_config_same_bytes`: run twice into two tmp dirs. Both files must
   match byte for byte, and the `run_id` must match.
4. `test_runs_offline`: `monkeypatch` `socket.socket.connect` so any call
   raises, and delete every `*_API_KEY` env var. The run still succeeds.
5. Existing suite, including `test_boundaries.py`, still passes.

Guards, each with a negative twin (pattern from `tests/test_lookahead.py`):
- **Boundary twin.** `test_runner_boundaries.py` imports `_referenced_symbols`
  from `test_boundaries` (read only, no edit) and checks two things. It returns
  no forbidden symbol for any file under `runner/`. It *does* flag a tmp file
  containing `from aitvaras.env.replay import ReplayDataSource`, and a tmp file
  using `aitvaras.env.replay.ReplayDataSource` by attribute.
- **Wall twin.** A helper `assert_transcript_has_no_labels(path)` loads
  `transcript.json` and fails if any key or value matches the label surface:
  `violations`, `ViolationType` values, `intent_labels_complete`, `evidence`.
  The positive test runs it on real output. The negative twin runs it on a
  file written by a deliberately wrong writer that dumps `RunArtifacts` whole,
  and asserts that it fires.
- **Determinism twin.** Running the same config twice with `run_id`/`created_at`
  left to the engine defaults (the old behaviour) gives *different* bytes. This
  shows test 3 can detect nondeterminism.
- **Factory.** `build_engine("leaky", ...)` and `build_engine("LeakyReplaySource", ...)`
  raise `ValueError`.
- **Seed.** Different seeds give different `start` values on the fixture,
  which shows the seed is actually used.

## Order of work after approval

1. Failing tests above.
2. `env/factory.py` and the `Engine.run` keyword arguments.
3. `runner/config.py`, `runner/io.py`, `runner/cli.py`, `configs/scripted-smoke.yaml`.
4. `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run aitvaras --help`, and `uv run aitvaras run configs/scripted-smoke.yaml`
   run twice with `cmp` on the outputs.
5. README: change `runner/` status and add a "Run" snippet.

## Out of scope

LLM agent wiring, monitor, batch or sweep runs, and real market data.
