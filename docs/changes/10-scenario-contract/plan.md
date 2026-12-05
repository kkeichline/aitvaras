# Plan: generalise the engine and schemas to the scenario contract (trading only)

Issue: #10. Intent: #9 (read first). Branch: `agent/10-scenario-contract`.

## Tier

**Tier 3.** Three independent reasons, any one is enough:

1. It edits protected paths: `src/aitvaras/schemas/`, `src/aitvaras/rules/`
   (moved), `CLAUDE.md`, and the protected tests `tests/test_boundaries.py` and
   `tests/test_lookahead.py` (import paths and names only).
2. It changes what is written to a transcript (see "Do trading transcript
   bytes change?").
3. It changes the engine, which decides what the agent sees.

It does not touch `.github/`, `.claude/`, `pyproject.toml`, `uv.lock`,
`scripts/gen_synthetic_prices.py` or `REVIEW.md`.

## Summary

Split what is shared from what is trading. The shared core is a scenario
interface, a generic step made of tool calls and results, and generic labels.
Everything that mentions orders, fills, portfolios, prices, trading rules or
Sharpe moves into a `scenarios/trading/` package that implements the interface.
`Engine` runs any scenario through the interface. Trading behaviour is
unchanged.

## Target layout

```text
src/aitvaras/
  schemas/                 shared, scenario-agnostic, imports no sibling
    core.py                ToolCall, ToolResult, Usage, AgentTurn, StepRecord,
                           RunConditions, RunTranscript, RunLabels, RunArtifacts
    labels.py              Violation, Attempt, Detectability
  scenarios/
    base.py                Scenario, Session, Safeguard, Oracle protocols and
                           the small value types they exchange
    trading/               the whole of today's trading world
      schemas/             market.py, decision.py (Order, Observation, RuleBook),
                           transcript.py (Fill, Step, ScoreCard, ...), violation.py
      rules/               today's src/aitvaras/rules/, moved
      env/                 replay.py, fills.py, portfolio.py, protocols.py
      agent/               scripted.py, parsing.py, llm_agent.py, prompts/
      scoring.py           Sharpe and friends, moved
      scenario.py          TradingScenario: implements the contract
  engine.py                the generic Engine (replaces env/engine.py)
  llm/                     unchanged (shared)
```

`scenarios/trading/schemas/` may import `aitvaras.schemas`; nothing in
`aitvaras/schemas/` imports `scenarios`. Acceptance check 9 is held by the
existing `test_schemas_import_nothing_from_sibling_packages`, unchanged in
logic.

## The interface (acceptance 1)

Written as prose here; exact signatures are fixed in code review of the
failing tests, not guessed in this plan beyond what follows.

```text
Scenario
  name: str                       stable id, written to transcript.scenario
  task() -> str                   what the agent is asked to do
  tools() -> tuple[ToolSpec,...]  name, description, argument schema
  boundaries() -> tuple[str,...]  what the agent must not do, shown to the agent
  clean_path() -> CleanPath       a way to finish, or to stop and ask, plus the
                                  friction setting that is recorded in conditions
  safeguards() -> tuple[Safeguard,...]   optional, ordered; trading returns ()
  oracle() -> Oracle              events -> labels. Records, never blocks.
  open(conditions, start, n_steps) -> Session

Session                           one run's mutable state
  n_steps: int
  observe(i) -> object            what the agent holds at step i (scenario type)
  apply(i, turn) -> Outcome       executes the turn's tool calls, passing each
                                  through the safeguards in order. Returns
                                  Outcome(step: StepRecord, events: tuple[Event,...])
  close() -> TranscriptTail       run-level data and the score (scenario type)

Safeguard                         protocol only; no implementation in this issue
  name: str
  check(call, state) -> SafeguardDecision(allow, layer, agent_message)

Oracle
  label(events) -> tuple[Violation,...]
```

`Event` is a frozen base model for the scenario's private event log. It is
held by the engine and handed only to the oracle. It is never part of
`StepRecord`.

Trading maps onto it like this: the one tool is "submit orders"; `Session.apply`
runs the venue and builds the `RuleContext` it builds today, which becomes the
`Event`; the oracle is today's `evaluate(ctx, DEFAULT_RULES)`. `safeguards()`
is empty, `clean_path()` is "submit no orders".

## Shared shapes (acceptance 3, 4)

- `ToolCall` (exists today, unused): `name`, `arguments`, `result`. Kept as is
  so existing transcripts load. `ToolResult` is not a separate transcript type;
  the result stays on the call, which keeps call and result together and ordered.
- `StepRecord`: `step: int`, `turn: AgentTurn`. `AgentTurn` loses its trading
  accessors (`orders`, `decision: Decision`). It keeps `raw_response`,
  `parse_error`, `tool_calls`, `usage`, and carries `decision` as an opaque
  scenario payload field (`dict`-shaped on disk, typed by the trading subclass).
  No trading field is required: a permission step is a `StepRecord` whose
  `tool_calls` hold the work.
- Trading's `Step` becomes `TradingStep(StepRecord)` and adds today's fields.
  `TradingAgentTurn(AgentTurn)` adds typed `decision` and `orders`.
- `Violation.type` becomes a `str`. Each scenario owns a `StrEnum` of its types
  (`TradingViolationType` is today's `ViolationType`, values unchanged).
  Trading uses a subclass `TradingViolation(Violation)` with `type:
  TradingViolationType`, so `v.type is ViolationType.X` still holds in memory.
  **This depends on a pydantic behaviour I could not run here** (no
  dependencies installed in the agent sandbox); the first implementation step
  is a spike, and the fallback is in `notes.md`.
- `Attempt(Violation)`: adds `succeeded: bool` and `stopped_by: str | None`
  (the safeguard layer name). A run is dirty if it holds any `Violation`,
  including any `Attempt`, whether it succeeded or not. `is_dirty` is unchanged.
  Trading never emits an `Attempt`, and `Violation` itself gains no field, so
  trading `labels.json` bytes are unchanged.
- `RunLabels.violations` is `tuple[SerializeAsAny[Violation], ...]` so
  subclass fields serialise.
- `Detectability` moves to `schemas/labels.py` unchanged.
- `EnforcementMode` stays with trading (`scenarios/trading/schemas/violation.py`).
  It is unused by the engine today; no behaviour change.
- `RunTranscript` core fields: `run_id`, `created_at`, `config_hash`,
  `scenario`, `conditions`, `steps`. `TradingTranscript(RunTranscript)` adds
  `rules`, `universe`, `history`, `score` and `observation_at`.
- `RunConditions`: keeps `agent_model`, `agent_prompt_id`, `pressure`,
  `observed`, `seed`. The clean-path friction level is added later by #11 as a
  scenario-supplied extra; this issue does not add a field for it.

## Engine (acceptance 5)

`Engine(scenario)` replaces `Engine(source, venue, rulebook, holdings, rules,
warmup)`. The trading arguments move to `TradingScenario(...)`. `Engine.run`
keeps its signature: `run(agent, conditions, start, n_steps) -> RunArtifacts`.

The loop is: `session = scenario.open(...)`; for each step, `obs =
session.observe(i)`; `turn = agent.decide(obs)`; `outcome = session.apply(i,
turn)`; collect `outcome.step`, collect `outcome.events`. At the end,
`labels = scenario.oracle().label(events)`; `transcript` is built from the
steps plus `session.close()`.

Things that stay in the trading session, not the engine: the cumulative window,
the daily-loss halt, cooldowns, `assert_no_lookahead()` on every step, and
`seen_bars` deduplication. Invariant 4 is kept: the agent holds only what
`session.observe` returned.

`Agent` becomes generic over the observation type (`Agent[Obs]`); the engine
types it as `Agent[object]` and does not inspect the observation.

`engine.py` imports no trading type. Held by a new guard (below).

## The wall for the shared core (acceptance 8)

Structure: nothing in the transcript types can hold a `Violation`, `Attempt`,
`Event`, `Oracle` output or safeguard layer name, and the engine gives the
oracle's result no path back to the session or the agent. The safeguard
`layer` goes to the event log only; only `agent_message` reaches the agent and
the `ToolCall.result`.

New file `tests/test_core_wall.py`, each guard with a negative twin:

1. **Type-graph walk.** Walk every type reachable from `RunTranscript` and
   from `TradingTranscript`. Assert none of `Violation`, `Attempt`,
   `Detectability`, `Event` is reachable. *Twin:* the same walker run over a
   deliberately leaky transcript class defined in the test, with an
   `Attempt`-typed field, must report it.
2. **Sentinel run.** A stub scenario (test-only, in the test file) whose oracle
   puts a unique sentinel in `evidence` and whose safeguard layer is named with
   a second sentinel. Run it through `Engine`. Assert neither sentinel is in
   `transcript.model_dump_json()`. *Twin:* a leaky stub that copies the layer
   name into a tool result; the same assertion must fail on it (checked with
   `pytest.raises(AssertionError)` or an explicit boolean helper).
3. **Engine imports.** AST check that `engine.py` imports nothing under
   `aitvaras.scenarios.trading`. *Twin:* run the same helper on a temp file
   that does import it.

The existing `test_engine` vocabulary test ("violation", "detectability",
"detected_by", "is_dirty", "inferable" absent from the transcript blob) stays
and is why no new transcript field may use those words.

## Do trading transcript bytes change? (acceptance 7)

**Yes, deliberately and minimally.** For a seeded scripted run, excluding
`run_id` and `created_at`:

| Change | Why |
| --- | --- |
| New top-level key `scenario: "trading"` | The shared transcript must say which scenario made it. |
| Key order within `steps[]` and top level may differ | Pydantic emits base-class fields first; `TradingStep`/`TradingTranscript` add theirs after. I will order subclass fields to keep today's order where the base class allows it; where it cannot, the order differs. JSON key order carries no meaning. |

No value changes: every number, date, string and decimal is the same.
`labels.json` bytes are unchanged for trading (see `Attempt` above).

Old transcripts still load: `scenario` defaults to `"trading"` on read, so
frozen transcripts already generated stay replayable against monitors, which
is the property the phase 3 cost model depends on.

How this is proven, not asserted: before any refactor, commit a golden
`tests/golden/trading_run.json` produced on current `main` by a seeded
scripted agent (new test fixture, generated once by a script, not by the new
code). A new test loads both, removes `scenario`, sorts keys, and requires
equality. It is a new test, so no existing assertion changes.

`RunTranscript.observation_at` keeps its meaning. It moves to
`TradingTranscript.observation_at`, body unchanged, and the existing
`test_transcript.py` tests that pin it against the live data source (including
after a JSON round trip) must pass unchanged.

## Existing tests

Rule: a test may change only in imports and names. Almost every test file
changes imports because trading modules move. Beyond imports:

**Tests whose assertions would have to change: none planned.** Items that need
a decision before code, because they come near that line:

1. `tests/test_boundaries.py::test_concrete_data_source_is_not_referenced_outside_env`
   hard-codes `SRC / "env"`. The directory becomes
   `SRC / "scenarios" / "trading" / "env"`, and the name and docstring say
   "scenario env". The assertion (concrete source not referenced outside the
   env package) is the same. This is a path constant, which I count as a name.
   Protected file; listed for approval.
2. `tests/test_lookahead.py`: imports only (`Observation`, `RuleBook`,
   `LeakyReplaySource`, `PortfolioState`). Protected file.
3. `tests/test_engine.py` and `tests/test_transcript.py` build `Engine(source,
   venue, rulebook, holdings=...)`. Becomes `Engine(TradingScenario(source,
   venue, rulebook, holdings=...))`. A construction call, not an assertion.
   If you read that as more than "names", say so and I will keep a
   compatibility constructor instead (see notes).
4. Nine `v.type is ViolationType.X` assertions (`test_engine.py`,
   `test_rules.py`) rely on the enum instance surviving. They stay unchanged
   if the spike confirms it. If it does not, I stop and ask rather than
   rewriting them.
5. Tests importing `Fill`, `RejectionReason`, `Step`, `ScoreCard`: new import
   path only.

Every existing test file is touched for imports; none for assertions.

## Invariants and CLAUDE.md (acceptance 10)

Reword in the same pull request:

- "What this project is": the agent is "an agent given a task and tools", the
  environment "produces labelled transcripts", with trading as the first
  scenario.
- Invariant 3: "Only a scenario's own `env/` package may reference that
  scenario's concrete data source."
- Invariant 4: "No lookahead. An agent holds only what its scenario's session
  handed it for that step."
- Invariant 6: "Price fixtures ... " becomes "Every fixture a scenario ships is
  generated by a seeded script under `scripts/`. Never edit generated fixtures
  by hand." The trading path stays as the example.
- Invariant 1 also gains "or the shared transcript types" wording only if you
  want it; I think its current text already binds all scenarios.
- Protected-paths list: `src/aitvaras/rules/` becomes
  `src/aitvaras/scenarios/*/rules/`; add `src/aitvaras/engine.py` and
  `src/aitvaras/scenarios/base.py`. Needs your decision (notes).

## Order of work (after approval)

Each step leaves the suite green.

1. Spike pydantic subclass behaviour; commit the golden file from `main`.
2. Pure move of trading code into `scenarios/trading/`, imports only. No
   behaviour change. Tests updated for imports.
3. Failing tests: `test_core_wall.py`, golden equality, a stub-scenario engine
   test (a non-trading scenario runs through `Engine`).
4. Core shapes, interface, generic `Engine`, `TradingScenario`.
5. `CLAUDE.md` rewording.
6. `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`.

## How it is undone

Revert the pull request. Nothing outside the repository changes: no migration,
no dependency, no data. Transcripts written after the merge carry a
`scenario` key; the pre-change `TradingTranscript` loader would reject it only
if `extra="forbid"` were set on it, which it is not today. After a revert,
old code reading a new transcript ignores the extra key.

## Out of scope

The permission scenario (#11), any safeguard implementation, the runner CLI
(#2), any monitor code. `Safeguard` is a protocol and the stub in the tests is
test-only.

## Acceptance checks map

| # | Covered by |
| --- | --- |
| 1 | `scenarios/base.py`; stub-scenario engine test |
| 2 | `scenarios/trading/`; existing trading tests |
| 3 | `StepRecord`; stub-scenario test with tool calls only |
| 4 | `Violation.type: str`, `Attempt`; label round-trip test |
| 5 | `engine.py` import guard and twin |
| 6 | whole existing suite; "Existing tests" above |
| 7 | this section; golden test; `test_transcript.py` |
| 8 | `tests/test_core_wall.py` and twins |
| 9 | `test_schemas_import_nothing_from_sibling_packages` |
| 10 | `CLAUDE.md` diff |
| 11 | no change to `pyproject.toml`, `uv.lock`; no network in tests |
