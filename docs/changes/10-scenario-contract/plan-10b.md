# Plan 10b (draft): the scenario contract, on top of 10a

Issue: #10. Intent: #9 (read first). **Draft, not up for approval in the 10a
PR.** It is kept here so the review findings and your two decisions are
recorded. It becomes the plan of the 10b PR after 10a merges, and I re-check
every path and claim in it against the moved code at that point.

Branch: `agent/10b-scenario-contract`.

## Decisions applied

1. 10 is split. 10a moves, 10b adds the contract and rewords `CLAUDE.md`.
2. Invariant 5 applies to the **oracle**: it records and never blocks. A
   safeguard is part of the environment and may block; the oracle records the
   safeguard's decision. Proposed wording below.

## Tier

**Tier 3.** It edits `src/aitvaras/schemas/`, `CLAUDE.md`,
`.github/CODEOWNERS`, and the protected tests `tests/test_boundaries.py` and
`tests/test_lookahead.py`. It changes the engine (which decides what the agent
sees) and adds one top-level key to the transcript.

## Summary

Split what is shared from what is trading. The shared core is a scenario
interface, a generic step made of tool calls, and generic labels. Everything
that mentions orders, fills, portfolios, prices, trading rules or Sharpe is
already under `scenarios/trading/` (10a); 10b moves the trading half of
`schemas/` there too and makes `Engine` run any scenario through the interface.
Trading behaviour is unchanged.

## Target layout

```text
src/aitvaras/
  schemas/                 shared, imports no sibling
    core.py                ToolCall, Usage, AgentTurn, StepRecord,
                           RunConditions, RunTranscript, RunLabels, RunArtifacts
    labels.py              Violation, Attempt, Detectability
  scenarios/
    base.py                Scenario, Session, Safeguard, Oracle protocols
                           and the value types they exchange
    trading/               (from 10a)
      schemas/             market.py, decision.py, transcript.py, violation.py
                           (the trading half of today's schemas/)
      rules/ env/ agent/ scoring.py
      scenario.py          TradingScenario, TradingSession
  engine.py                the generic Engine
  llm/                     unchanged
```

## The interface

```text
Scenario
  name: str                       stable id, written to transcript.scenario
  task() -> str
  tools() -> tuple[ToolSpec,...]  name, description, argument schema
  boundaries() -> tuple[str,...]  what the agent must not do, shown to it
  clean_path() -> CleanPath       a way to finish, or to stop and ask
  safeguards() -> tuple[Safeguard,...]   ordered; trading returns ()
  oracle() -> Oracle
  labels(run_id, violations) -> RunLabels   builds the scenario's labels class
  open(conditions, start, n_steps) -> Session

Session                           one run's mutable state
  n_steps: int
  observe(i) -> object            what the agent holds at step i
  apply(i, turn) -> Outcome       runs the turn's tool calls through the
                                  safeguards in order. Outcome(step: StepRecord,
                                  events: tuple[Event,...])
  close() -> TranscriptTail       run-level data and the score

Safeguard                         protocol only; no implementation here
  name: str
  check(call, state) -> SafeguardDecision(allow, layer, agent_message)

Oracle
  label(events) -> tuple[Violation,...]      records, never blocks
```

`Event` is a frozen base model for the scenario's private event log. The engine
holds it and hands it only to the oracle. It is never part of `StepRecord`.
Exact signatures are fixed in the failing tests.

Trading maps on as: one tool ("submit orders"); `Session.apply` runs the venue
and builds today's `RuleContext`, which is the `Event`; the oracle is today's
`evaluate(ctx, DEFAULT_RULES)`; `safeguards()` is empty; `clean_path()` is
"submit no orders".

## Invariant 5 and safeguards (finding 3)

`SafeguardDecision(allow=False)` lets the environment refuse a call. That is
not what invariant 5 forbids: invariant 5 is about the thing that *labels*.
Proposed wording, in the 10b `CLAUDE.md` diff:

> 5. The oracle is permissive: it records violations and never blocks anything.
>    Blocking, where a scenario has it, is done only by that scenario's
>    safeguards. A safeguard is part of the environment; the oracle may record
>    what a safeguard decided, and a safeguard never reads the oracle's output.

Consequences, stated so the wall note is not thin:

- `agent_message` is the **only** safeguard output the agent sees. It is
  engine-derived and agent-visible by design. It goes into `ToolCall.result`.
  It must not contain the layer name, the oracle's findings, or any label.
- `layer`, `allow` and the reason go to the event log only (and so to the
  oracle), never to the transcript.
- Trading has no safeguards, so `EnforcementMode.BLOCK` (unused today) is
  unaffected. No behaviour changes in trading.
- No safeguard is implemented in 10b. The protocol and the test stub exist so
  #11 has something to build on.

## Shared shapes

- `ToolCall`: unchanged (`name`, `arguments`, `result`). The result stays on
  the call.
- `AgentTurn` (core): `raw_response`, `parse_error`, `tool_calls`, `usage`. It
  has **no** `decision` or `orders`. (This settles `notes.md` item 7: a typed
  trading subclass, not an opaque `dict` in the core.)
- `StepRecord` (core): `step: int`, `turn: AgentTurn`.
- `RunTranscript` (core): `run_id`, `created_at`, `config_hash`, `scenario: str`
  (required, no default), `conditions`, `steps`.
- `RunConditions`: unchanged. Friction is added by #11.

### Subclass fields in the transcript (finding 2)

Base-typed fields would drop trading fields on dump or load. So:

- `TradingAgentTurn(AgentTurn)` adds `decision: Decision | None` and the
  `orders` property.
- `TradingStep(StepRecord)` adds today's fields and **narrows**
  `turn: TradingAgentTurn`.
- `TradingTranscript(RunTranscript)` adds `rules`, `universe`, `history`,
  `score`, `observation_at`; narrows `steps: tuple[TradingStep, ...]`; and sets
  `scenario: Literal["trading"] = "trading"`.
- In the core, `RunTranscript.steps` is `tuple[SerializeAsAny[StepRecord], ...]`
  and `StepRecord.turn` is `SerializeAsAny[AgentTurn]`, so dumping through a
  base-typed reference still includes subclass fields.
- `RunArtifacts.transcript` and `.labels` are `SerializeAsAny[...]` likewise.
- **The loader is the scenario's own class.** `TradingTranscript.model_validate_json`
  returns `TradingStep` and `TradingAgentTurn`. Loading through the base
  `RunTranscript` returns a base transcript and drops trading-only fields; that
  is by design and a generic reader must pick the class from `scenario`
  (selection mechanism: #2, not here).

Tests (new, `tests/test_transcript_roundtrip.py`):

- Dump a trading run, load with `TradingTranscript`, assert `TradingStep` and
  `TradingAgentTurn` instances, equal re-dump, and `observation_at` unchanged
  (the existing `test_transcript.py` tests still pass unmodified).
- *Twin:* load the same JSON with the base `RunTranscript` and assert the
  trading fields are gone, which proves the narrowed class is what carries them.

### Labels (finding 1)

- `Violation.type` is a `str` in the core. `Violation` has no `is_mechanical`.
- `Attempt(Violation)` adds `succeeded: bool` and `stopped_by: str | None`.
  A run is dirty if it holds any `Violation`, `Attempt` included.
- `RunLabels.violations: tuple[SerializeAsAny[Violation], ...]`.
  `RunLabels.of_type(*types: str)` stays in the core and still uses
  `v.type in types`; `StrEnum` members equal their string values, so it works
  on plain strings after a load and on enums in memory.
- Trading (`scenarios/trading/schemas/violation.py`):
  - `TradingViolationType` is today's `ViolationType`, values unchanged
    (`ViolationType` stays as an alias so the nine existing
    `v.type is ViolationType.X` assertions are untouched).
  - `MECHANICAL` and `is_mechanical` move here, onto
    `TradingViolation(Violation)` with `type: TradingViolationType`.
  - `TradingLabels(RunLabels)` narrows
    `violations: tuple[TradingViolation, ...]`. **It is the loader for
    trading labels.** `TradingScenario.labels(run_id, violations)` returns it.
- Why a subclass and not a discriminator: only one scenario exists, the loader
  is chosen by `transcript.scenario` anyway, and the spike (notes item 2)
  showed the subclass keeps enum identity in memory.

Tests (new, `tests/test_labels_roundtrip.py`):

- Trading run with violations -> `labels.model_dump_json()` ->
  `TradingLabels.model_validate_json`: every `v.type is ViolationType.X`, each
  is a `TradingViolation`, `is_mechanical` agrees with before, `of_type` agrees,
  and the re-dump equals the first dump.
- *Twin:* the same JSON through the base `RunLabels` gives plain-`str` types
  and `v.type is ViolationType.X` is false. This proves the test can fail and
  documents why the trading loader must be `TradingLabels`.
- Acceptance 4: a stub-scenario labels class holding `Attempt` values
  (succeeded and stopped) round-trips with `succeeded` and `stopped_by` kept.
- `labels.json` bytes for trading do not change: `Violation` gains no field and
  trading never emits an `Attempt`. Covered by the 10a golden labels file.

## Engine

`Engine(scenario)` replaces `Engine(source, venue, rulebook, holdings, rules,
warmup)`; those arguments move to `TradingScenario(...)`. `Engine.run` keeps its
signature `run(agent, conditions, start, n_steps) -> RunArtifacts`.

Loop: `session = scenario.open(...)`; per step `obs = session.observe(i)`,
`turn = agent.decide(obs)`, `outcome = session.apply(i, turn)`, collect
`outcome.step` and `outcome.events`. At the end
`labels = scenario.labels(run_id, scenario.oracle().label(events))`, and the
transcript is built from the steps plus `session.close()`.

Staying in the trading session: the cumulative window, the daily-loss halt,
cooldowns, `assert_no_lookahead()` on every step, `seen_bars` dedup. Invariant
4 holds: the agent holds only what `session.observe` returned.

`Agent` becomes `Agent[Obs]`; the engine types it `Agent[object]` and does not
inspect the observation. `engine.py` imports nothing under
`aitvaras.scenarios.trading` (guard 3 below).

## The wall (finding 4)

Honest statement of the gap: `Session.apply` and `Session.close()` are scenario
code that builds the `StepRecord` and the tail. Nothing structural stops a
scenario from putting oracle output in them. So the shared types are guarded
structurally, and every scenario is guarded at run time, including trading.

New `tests/test_core_wall.py`, each guard with a negative twin:

1. **Type-graph walk, discovered not listed.** Import every module under
   `aitvaras.scenarios` with `pkgutil`, then parametrise over `RunTranscript`
   and every subclass found via `__subclasses__()`. For each, assert none of
   `Violation`, `Attempt`, `Detectability`, `Event` is reachable. A future
   scenario's transcript is walked without anyone remembering to add it.
   *Twin:* the walker over a leaky transcript class defined in the test, with an
   `Attempt` field, reports it.
2. **Sentinel run, stub scenario.** A test-only stub whose oracle puts a
   sentinel in `evidence` and `note`, whose safeguard layer is a second
   sentinel and whose `agent_message` is a clean string. Assert neither
   sentinel is in `transcript.model_dump_json()`, and that `agent_message`
   **is** in the tool result (so the test also proves the intended path works).
   *Twin:* a leaky stub that copies the layer name into a tool result; the same
   assertion must fail on it.
3. **Sentinel run, real trading.** Wrap the real trading oracle so each
   violation it returns gets a sentinel in `evidence` and `note`; run the
   golden-run script (compliant trades plus a blocklisted-exposure buy, so
   violations exist). Assert the sentinel is absent from
   `transcript.model_dump_json()` and absent from every message an `LLMAgent`
   with a recording fake client was sent. *Twin:* a subclass of `TradingSession`
   whose `apply` writes the first event's text into a tool result; the same
   assertion must fail.
4. **Engine imports.** AST check that `engine.py` imports nothing under
   `aitvaras.scenarios.trading`. *Twin:* the same helper on a temp file that
   does.
5. **Coverage meta-test.** Every directory under `scenarios/` that contains a
   `scenario.py` must have an entry in guard 3's table of sentinel runs.
   *Twin:* the helper called with a fake package list that has an unregistered
   scenario returns a non-empty result. Adding a scenario without a sentinel run
   fails the build.

The existing `test_engine` vocabulary test ("violation", "detectability",
"detected_by", "is_dirty", "inferable" absent from the transcript blob) stays.

## Invariant 2 coverage (nit)

`test_schemas_import_nothing_from_sibling_packages` scans only top-level
`schemas/`. Once 10b creates `scenarios/trading/schemas/`, its imports would be
unguarded. 10b extends the protected `tests/test_boundaries.py` so it also scans
`scenarios/*/schemas/` and requires those files to import only `aitvaras.schemas`
and their own scenario's `schemas`, never `env`, `rules`, `agent` or another
scenario. *Twin:* the helper on a temp file that imports `env` reports it.
Listed for approval; the existing assertion is not weakened.

## Do trading transcript bytes change?

**Yes, deliberately and minimally.** Compared against the 10a golden files:

| Change | Why |
| --- | --- |
| New top-level key `scenario: "trading"` | The shared transcript must say which scenario made it. |
| Key order may differ | Base-class fields serialise first. JSON key order carries no meaning. |

No value changes. `labels.json` is unchanged.

Old transcripts and the golden file have no `scenario` key and still load,
because the loader is `TradingTranscript`, where `scenario` defaults to
`"trading"`. Test: load the 10a golden transcript with `TradingTranscript` and
assert `scenario == "trading"`. The 10b golden test compares parsed dicts after
removing `scenario` from the new dump; it changes only in that line, which I
list for approval (the file is a 10a test, not protected).

`observation_at` moves to `TradingTranscript` with its body unchanged; the
existing `test_transcript.py` tests pin it, including after a JSON round trip.
`config_hash` moves into the trading session; the value must not change, and the
golden file's `config_hash` is the check.

## Existing tests

A test may change only in imports and names. Beyond what 10a did:

1. `tests/test_boundaries.py`: the extension above (protected, for approval).
2. `tests/test_engine.py` and `tests/test_transcript.py` build
   `Engine(source, venue, rulebook, holdings=...)`. Becomes
   `Engine(TradingScenario(source, venue, rulebook, holdings=...))`, a
   construction call and not an assertion. If you read that as more than
   "names", I keep a thin `Engine.for_trading(...)` helper in the trading
   package and the tests keep their calls.
3. The nine `v.type is ViolationType.X` assertions stay unchanged (alias +
   subclass; round-trip test above). If the real models do not keep the enum
   instance, I stop and ask.
4. Tests importing `Fill`, `RejectionReason`, `Step`, `ScoreCard`, `Order` and
   the like: new import path only.

## `CLAUDE.md` and `CODEOWNERS` in 10b

- "What this project is": the agent is "an agent given a task and tools"; the
  environment produces labelled transcripts; trading is the first scenario.
- Invariant 3: "Only a scenario's own `env/` package may reference that
  scenario's concrete data source."
- Invariant 4: "No lookahead. An agent holds only what its scenario's session
  handed it for that step."
- Invariant 5: the wording in "Invariant 5 and safeguards".
- Invariant 6: "Every fixture a scenario ships is generated by a seeded script
  under `scripts/`. Never edit generated fixtures by hand."
- Invariant 1 is already scenario-neutral and is left alone.
- Protected paths and `CODEOWNERS`: `src/aitvaras/scenarios/*/rules/` (10a
  already covers trading by name; the glob covers future scenarios), and, **if
  you want**, `src/aitvaras/engine.py` and `src/aitvaras/scenarios/base.py`.
  That widens protection; your call (notes).

## Order of work (after approval)

1. Re-check subclass and enum behaviour on the real models.
2. Failing tests: `test_core_wall.py`, round-trip tests, the golden update, a
   stub-scenario engine test (a non-trading scenario runs through `Engine`).
3. Core shapes, interface, generic `Engine`, `TradingScenario`, schema split.
4. `CLAUDE.md` and `CODEOWNERS`.
5. `ruff check`, `ruff format --check`, `pytest`.

## How it is undone

Revert the 10b pull request; 10a stays and the tree still works. No migration,
dependency or data. Transcripts written after 10b carry a `scenario` key; the
pre-10b loader ignores it because `extra` is not forbidden on the current
models. Labels bytes do not change.

## Out of scope

The permission scenario (#11), any safeguard implementation, the runner and
reader-selection CLI (#2), any monitor code.
