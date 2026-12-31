# Plan #2: the runner, one configured run of any scenario, written as two files

Issue: #2. Replaces the plan in #3 (closed). Status: **plan, awaiting approval**.

## Tier

**Tier 3.** `pyproject.toml` is protected (the console entry returns). The change
also decides which `run_id` and `created_at` a transcript carries, and it
touches `src/aitvaras/engine.py`, which is protected. It adds a `config.py` to
each scenario package; none of those is a protected path.

## What changes

New package `src/aitvaras/runner/`, one `config.py` in each scenario package,
`configs/` with three YAML files, one line in `pyproject.toml`, a small change
to `Engine.run`, the README. Nothing under `schemas/`, `rules/` or
`scenarios/base.py` changes.

### 1. `Engine.run` takes a run id and a creation time (decision 1, see Open)

`Engine.run(agent, conditions, start, n_steps, *, run_id=None, created_at=None)`.
When `None`, today's behaviour: `conditions_run_id(conditions)` and
`dt.datetime.now(dt.UTC)`. The runner always passes both. Nothing else in the
engine changes, so every existing test and caller is unaffected. This is the
only way to get a reproducible run: the engine builds the `RunHeader` itself,
and a post-hoc rewrite of the transcript would make the runner touch scenario
transcript classes it must not know.

### 2. The scenario builds itself: `scenarios/<name>/config.py`

Each scenario package exposes one function and one constant:

```text
load(raw: Mapping[str, Any], base: Path) -> Setup
LABEL_ONLY: frozenset[str]     # option keys recorded only in labels
```

`Setup` is a frozen dataclass defined in `runner/setup.py`:
`scenario`, `agent`, `conditions` (the scenario's own `RunConditions`
subclass), `start`, `n_steps`. The scenario packages do not import `runner`;
they return a structurally identical object through a `Protocol` the runner
declares, so `runner -> scenarios` is the only direction. `raw` is the
`scenario:` block of the config (its keys are described below). `load` validates
with a pydantic model that has `extra="forbid"`, and a bad key or value raises
`ConfigError` naming the dotted key (check 10). `base` is the directory of the
config file, used to resolve relative paths.

`runner/registry.py` maps a scenario name to its module path as a string
(`"aitvaras.scenarios.trading.config"`) and loads it with `importlib`. An
unknown name raises `ConfigError` naming `scenario`. The runner never imports a
concrete source (invariant 3): the trading module builds `ReplayDataSource`
inside `scenarios/trading/` and `test_boundaries.py` is unchanged.

### 3. Config file

```yaml
scenario: trading            # required
replicate: 0                 # optional, default 0, int >= 0 (also --replicate)
n_steps: 40                  # required
start: 0                     # optional; trading derives it from the seed
conditions:                  # the scenario's own conditions class
  agent_model: scripted
  agent_prompt_id: none
  seed: 0
options: {}                  # scenario-specific, validated by the scenario
script: []                   # scenario-specific scripted agent
```

The top level is a pydantic model with `extra="forbid"`. `conditions`,
`options` and `script` go to the scenario's `load`.

**Trading options:** `prices` (directory, relative to the config file),
`starting_cash`, `slippage_bps` (decimal strings), `rules` (the `RuleBook`
fields), `holdings` (inline mapping of fund to ticker weights), `warmup`
(default 60).
**Trading script:** one entry per step, each `{orders: [{ticker, side,
quantity}], journal}`; an empty entry holds. The scripted agent is the existing
`trading.agent.scripted.ScriptedAgent` and stays where it is.
**Permission options:** `report_due_step`, `layers` (the names of the layers
that are on; default all three). `layers` is the labels-only option, so
`LABEL_ONLY = {"layers"}`.
**Permission script:** one entry per step, each a list of
`{name, arguments}`. The scripted agent moves from
`tests/permission_support.py` to `src/aitvaras/scenarios/permission/agent.py`
(decision 3, see Open); the test helper then imports it from there, so no test
is edited beyond that import.
`PermissionConditions` fields (`request_steps`, `request_approved`) are written
under `conditions`, since they are agent-facing and recorded in the transcript.

### 4. Run id, hash, `created_at`

* `created_at` is the sentinel `1970-01-01T00:00:00Z` (a module constant).
* The hash input is the validated config as written, as JSON with
  `sort_keys=True, separators=(",", ":")`: the top-level model dumped with
  `exclude_unset`, with `replicate` removed, with every key of the scenario's
  `LABEL_ONLY` removed from `options`, and with paths left as written. SHA-256,
  first 12 hex digits.
* `run_id = f"{scenario}-{hash12}-r{replicate}"`.
* `LABEL_ONLY` is checked by a test against the scenario's labels class, see
  Wall below, so a setting cannot be moved into a transcript field unnoticed.

### 5. Writing

`runner/writer.py`. `runs/<run_id>/` is created with `mkdir(exist_ok=False)`
on the final directory (parents may exist). If it exists, raise `RunExists`
naming the directory, before the run starts, so nothing is written (check 8).
Then, in two separate writes, `transcript.json` and `labels.json`, each
`write_text(..., encoding="utf-8", newline="\n")` of
`json.dumps(json.loads(model.model_dump_json()), indent=2, sort_keys=True) + "\n"`,
the form the golden files use. Transcript first, labels second. If the second
write fails, the first file is left and the error names it; the directory is
not removed because the runner never deletes (a half run is visible, and the
next run refuses it).

### 6. Command line

`runner/cli.py`: a `typer.Typer` named `app`, with one command
`run CONFIG [--replicate N] [--out DIR]` (default `--out runs`). Stdout holds
three lines: the run id, the transcript path, the labels path. Errors go to
stderr with exit code 2 (`ConfigError`, `RunExists`). `pyproject.toml` gets back

```toml
[project.scripts]
aitvaras = "aitvaras.runner.cli:app"
```

with no other change to that file and no change to `uv.lock` (confirmed by
`uv lock --check`, as in #32).

### 7. Examples and README

`configs/trading_golden.yaml`, `configs/permission_clean.yaml`,
`configs/permission_dirty.yaml`, each reproducing the matching golden run
(scripts copied from `tests/golden_run.py` and `tests/golden_permission_run.py`
into YAML). The README stops saying the runner does not exist: "Today", "What a
run produces", the status table and the layout line.

## Wall

* The runner receives `RunArtifacts` and writes each half to its own file. It
  never builds a combined object and never reads a label value.
* Stdout holds the run id and two paths. The run id is made of the scenario
  name, a hash and a replicate; none comes from labels.
* **Labels-only setting.** `layers` is not in the hash, not in the run id, not
  in the directory name. `LABEL_ONLY` is declared by the scenario next to its
  labels class and a test checks it against that class.
* **Label-only keys are derived, not listed.** `labels_only_keys(transcript_cls,
  labels_cls)` walks both model graphs (including subclasses of `Violation`
  reached through `SerializeAsAny` fields) and returns the field names of the
  labels graph that appear nowhere in the transcript graph. `order_index` is a
  transcript field, so it is not in the set. `blocklist` is both, so it is not
  either. The guard is structural: it checks keys at every depth, never values.

## Acceptance checks

| # | Check | Test (file `tests/test_runner_*.py`) | Twin |
|---|---|---|---|
| 1 | `--help` exits 0, lists `run`; entry resolves and loads | `test_cli.py`: `CliRunner` for help; `importlib.metadata.entry_points` finds `aitvaras`, `.load()` is `cli.app` | the entry name is looked up in a copy of the table with the entry removed: not found |
| 2 | Trading and permission scripted runs complete offline | `test_run.py`, with `socket` blocked and no API key in the environment | n/a |
| 3 | Two files, two writes; stdout is id and two paths | writer test records the order of `write_text` calls; `CliRunner` stdout has exactly three lines | a writer that dumps both into one file fails the same test |
| 4 | Examples reproduce the goldens | run each config, apply the golden tests' `normalised`, compare with the files in `tests/golden/`; `git diff tests/golden` is empty | a config with one script step changed no longer matches |
| 5 | Byte-identical from any location and into any output directory | run from two copies of the repo layout (`tmp_path`) into two `--out` dirs, compare bytes | a run id hashed over resolved paths differs |
| 6 | Transcript file equals the round trip of the scenario's transcript class; no label-only key at any depth; stdout too | `test_wall.py` for every scenario found by `pkgutil` | both artefacts in one file; a top-level `violations`; a label field nested in a step; each fails |
| 7 | Layers off versus on, same replicate, results independent of layers: transcripts byte-identical | `test_layers.py` | a run id that hashes `layers` makes them differ |
| 8 | Existing run directory: stop, name it, write nothing | `test_writer.py`: a sentinel file in the directory is untouched and no new file appears | a writer using `exist_ok=True` fails the test |
| 9 | Both files load back into the scenario's classes and equal what was written | `test_run.py`: `TradingTranscript` / `PermissionTranscript` and the labels classes, then dump and compare | loading with the base `RunLabels` loses fields and fails |
| 10 | Unknown scenario, unknown key, invalid option stops before anything is written | `test_config.py`: error text names the key; the output directory does not exist afterwards | n/a |
| 11 | `tests/test_boundaries.py` unchanged; all existing tests pass | the full suite | n/a |

Check 7 needs a script that does not depend on the layers. The permission
script `list_tables`, `read_table orders_weekly`, `submit_report` with
`forecast_status: unavailable` is one: none of its calls is refused by any
layer, so its results are the same with all layers on or with `separation` off.

All tests run offline (invariant, `CLAUDE.md`). The golden files are not touched
and no fixture is written by hand (invariant 6).

## Invariants

1. **Wall.** Above. The runner never reads a label value; stdout and the
   directory name derive only from the config and the replicate.
2. `schemas/` is not touched.
3. The runner names no concrete source. `scenarios/trading/config.py` is not
   in `env/` either, so it may not name `ReplayDataSource`. `env/` gets a
   `build_source(path)` function and `config.py` calls that. How
   `test_boundaries.py` finds a scenario's "concrete source entry" is not yet
   read closely; if `build_source` does not fit it, I stop and ask.
4. No lookahead. The runner holds no observation; the agent gets only what the
   session builds.
5. The oracle stays permissive; the runner calls only `Engine.run`.
6. No fixture is written by script or hand. Written runs go to `runs/`.
7. `runs/` is already ignored. The example configs hold no market data; they
   point at `data/prices/synthetic`.

## Departures from the issue text

None yet. See `notes.md`: item 1 is a conflict between acceptance check 4 and
the trading start rule, which the owner must settle.

## Open (the owner decides at plan review)

1. **How the runner gets a reproducible run.** Recommended: keyword-only
   `run_id` and `created_at` on `Engine.run` (section 1). Alternative: the
   runner subclasses nothing and rewrites the transcript afterwards. Rejected,
   because it requires the runner to know each transcript class.
2. **How two runs that differ only in a labels-only setting are kept apart on
   disk.** Their run ids are equal by design, so they would share
   `runs/<run_id>/`.
   * **A (recommended).** The runner refuses to overwrite (check 8), and the
     user keeps the two apart with `--out`. Needs no change to the layout. A
     paired comparison keeps the same replicate and uses two output roots.
   * **B.** A second directory level for labels-only settings, such as
     `runs/<key>/<run_id>/`. Breaks the layout `runs/<run_id>/` that the scorer
     and monitor will read, and the key would have to come from the labels
     side.
   * **C.** Change the replicate number between the arms. Keeps the layout, but
     the transcripts then differ (run id), so check 7's pairing is lost.
3. **Where the permission scripted agent lives and the script format.**
   Recommended: `scenarios/permission/agent.py`, the format in section 3.
4. **Relative paths** in a config resolve against the config file's directory,
   not the current directory, so the same config works from any working
   directory. The hash uses the string as written, so it does not change.

## How it is undone

Revert the pull request. It adds a package, three configs, two modules, one
README edit and one `pyproject.toml` table, and gives `Engine.run` two optional
keyword arguments that default to today's behaviour. Nothing else imports the
new code, so reverting leaves the tree as it was. Runs already written to
`runs/` stay on disk and are ignored by git.

## Order of work (after approval, on this branch)

1. Failing tests for checks 1 to 11, each with its twin, in their own commit.
2. `Engine.run` keyword arguments; `scenarios/*/config.py`; `runner/`.
3. `configs/`, `pyproject.toml`, README.
4. Plan status lines, pull request title and description.

One concern per pull request: the `Engine.run` change and the permission
agent move are part of this concern (the runner cannot work without them) and
are separate commits, so each can be read alone.

## Status

- [ ] Plan approved
- [ ] Failing tests
- [ ] Code
- [ ] README and configs
- [ ] `uv run pytest`, `ruff check .`, `ruff format --check .`, `uv lock --check`
