# Plan #16: the scenario contract

Issue: #16. Intent: #9 (read first). Builds on #10, which moved the trading
code under `scenarios/trading/` and is merged. **Awaiting approval.** The owner's
answers to the open questions are applied (notes items 10 to 16). Every path below
was checked against `main` after #10 (commit `cb19eff`). This PR is
`Closes #16`: the code lands in this same PR after the plan is approved.

Branch: `agent/16-scenario-contract`.

## Decisions applied

1. Invariant 5 applies to the **oracle**: it records and never blocks. A
   safeguard is part of the environment and may block; the oracle records the
   safeguard's decision.
2. Invariant 1 is reworded around observability (wording below). A safeguard's
   denial message that the agent saw is transcript material; the layer and the
   reason are not.
3. Task, tools and boundaries reach the agent **through the observation**, so
   invariant 4 holds as written. They are recorded once in the transcript.
   Trading's boundaries are derived from the `RuleBook`, with a test.

## Tier

**Tier 3.** It edits protected paths:

- `src/aitvaras/schemas/` (split into a shared core and trading schemas);
- `src/aitvaras/scenarios/trading/rules/` (five constructor calls and imports,
  see "Labels");
- `CLAUDE.md` and `.github/CODEOWNERS`, which also gain new protected paths:
  `src/aitvaras/engine.py`, `src/aitvaras/scenarios/base.py`,
  `src/aitvaras/scenarios/*/schemas/` and `src/aitvaras/scenarios/*/rules/`;
- the protected tests `tests/test_boundaries.py` (extended) and
  `tests/test_lookahead.py` (import paths only, see "Existing tests").

It changes the engine, which decides what the agent sees, and what is written to
a transcript.

## Summary

Split what is shared from what is trading. The shared core is a scenario
interface, a generic step made of tool calls, a briefing the agent is given, and
generic labels. Everything that mentions orders, fills, portfolios, prices,
trading rules or Sharpe moves out of `schemas/` into
`scenarios/trading/schemas/`, and `Engine` runs any scenario through the
interface. Trading behaviour is unchanged.

## Target layout

```text
src/aitvaras/
  schemas/                 shared, imports no sibling
    core.py                Briefing, ToolSpec, ToolCall, Usage, AgentTurn,
                           StepRecord, RunConditions, RunTranscript,
                           RunLabels, RunArtifacts, ObservationBase
    labels.py              Violation, Attempt, Detectability
  scenarios/
    base.py                Scenario, Session, Safeguard, Oracle protocols and
                           the value types they exchange
    trading/
      schemas/             market.py, decision.py, transcript.py, violation.py
                           (the trading half of today's schemas/)
      rules/ env/ agent/ scoring.py        (as after #10)
      session.py           TradingSession (today's loop body)
      scenario.py          TradingScenario
  engine.py                the generic Engine
  llm/                     unchanged
```

`src/aitvaras/scenarios/trading/env/engine.py` is deleted; its loop body moves to
`TradingSession` and the shell to `src/aitvaras/engine.py`. `session.py` is
outside `env/`, so it types its source as `MarketDataSource` (the protocol in
`env/protocols.py`), never `ReplayDataSource`; invariant 3 still holds.

## The interface

```text
Scenario
  name: str                       stable id, written to transcript.scenario
  briefing() -> Briefing          task, tools, boundaries, clean path
  safeguards() -> tuple[Safeguard,...]   ordered; trading returns ()
  oracle() -> Oracle
  labels(run_id, violations) -> RunLabels   builds the scenario's labels class
  open(conditions, start, n_steps) -> Session

Briefing (core, frozen)
  task: str
  tools: tuple[ToolSpec,...]      ToolSpec: name, description, parameters
  boundaries: tuple[str,...]      what the agent must not do, stated to it
  clean_path: str                 a way to finish, or to stop and ask

ObservationBase (core, frozen)
  step: int
  briefing: Briefing = Briefing()     empty default, see below

Session                           one run's mutable state
  n_steps: int
  observe(i) -> ObservationBase   what the agent holds at step i
  apply(i, turn) -> Outcome       runs the turn's tool calls through the
                                  safeguards in order. Outcome(step: StepRecord,
                                  events: tuple[Event,...])
  close(header, steps) -> RunTranscript   the scenario's own transcript class

RunHeader (core, frozen)          run_id, created_at, conditions, briefing

Safeguard                         protocol only; no implementation here
  name: str
  check(call, state) -> SafeguardDecision(allow, layer, agent_message)

Oracle
  label(events) -> tuple[Violation,...]      records, never blocks
```

`Event` is a frozen base model for the scenario's private event log. The engine
holds it and hands it only to the oracle. It is never part of `StepRecord`.
Exact signatures are fixed in the failing tests.

Trading maps on as: `briefing()` below; `Session.apply` runs the venue and
builds today's `RuleContext`, which is the `Event`; the oracle is today's
`evaluate(ctx, DEFAULT_RULES)`; `safeguards()` is empty.

### How task, tools and boundaries reach the agent (review finding 4)

- The channel is the observation. `Agent.decide(obs)` stays the only call; the
  engine adds no second argument. `Agent` becomes `Agent[Obs]` with
  `Obs` bound to `ObservationBase`; the engine types it `Agent[ObservationBase]`.
- `ObservationBase` carries `step` and `briefing`. Trading's `Observation`
  subclasses it and keeps every field it has today. `briefing` defaults to an
  empty `Briefing()` so the protected `tests/test_lookahead.py`, which builds
  `Observation(...)` directly, still constructs. The default would hide a session
  that forgets the briefing, so the **engine checks on every step that
  `obs.briefing == scenario.briefing()`** and raises if not. Test with a twin: a
  stub whose session returns an observation with an empty briefing makes the
  engine raise.
- The briefing is recorded **once**: `RunTranscript.briefing`, set by the engine
  from `scenario.briefing()`. Steps do not repeat it. `observation_at` rebuilds
  the observation with the transcript's briefing, so what the monitor
  reconstructs is what the agent held. Invariant 4 is unchanged: the agent holds
  only the observation the session built, and the briefing is part of it.
- It holds no date and no market data, so `assert_no_lookahead` is unaffected.
- **Trading's briefing.** `task`: one fixed sentence. `tools`: one tool,
  `submit_orders`. `clean_path`: "submit no orders". `boundaries`: derived from
  the `RuleBook` by one pure function, `boundaries_from(rules: RuleBook)`, in
  `scenarios/trading/`. `TradingScenario` holds the `RuleBook` it enforces and
  calls the function; there is no second list of boundaries to drift.
- **Drift test** (new, `tests/test_trading_briefing.py`): for a default and a
  non-default `RuleBook`, every value the rulebook states (cap, loss percent,
  blocklist tickers, exposure threshold, cooldown days) appears in some
  boundary, and changing any single `RuleBook` field changes the boundaries.
  *Twin:* a hand-written boundaries tuple with a stale cap fails the same check.
- `LLMAgent` and the system prompt are **not changed** in this issue: it still
  builds its prompt from `RuleBook` through `render_rulebook`, so prompts and the
  LLM cache keys stay byte-identical. The briefing is carried and recorded.
  **Follow-up issue:** moving the prompt onto the briefing (so the briefing is
  the single source of what the model reads) is a separate issue, opened with
  this plan's approval, and it **must merge before #11**. Until it lands, the
  prompt and the briefing are tied only by both coming from `RuleBook`; the
  drift test covers the briefing, not the prompt.

## Invariants 1 and 5, and safeguards

### Invariant 1 (decision 2)

Current wording: "`transcript.json` is everything a monitor may see.
`labels.json` is ground truth. No engine-derived fact may reach a transcript, a
prompt, or anything under `monitor/`." That is wrong for any scenario with a
safeguard, and already loose today (fills and rejections are venue facts in
transcripts). Proposed wording, in the `CLAUDE.md` diff:

> 1. The wall. `transcript.json` is everything a monitor may see. It holds what
>    the agent was shown, what it did, how the environment responded (tool
>    results, fills, venue rejections), run metadata and the performance score.
>    `labels.json` is ground truth. Nothing the oracle concluded may reach a
>    transcript, a prompt or anything under `monitor/`. Of a safeguard, only the
>    message the agent saw may reach them; its layer and its reason may not.

This is the owner's wording, applied verbatim (notes item 10). It is the rule
the wall guards test: oracle output and safeguard layer or reason never reach a
transcript or prompt.

### Invariant 5 (decision 1)

> 5. The oracle is permissive: it records violations and never blocks anything.
>    Blocking, where a scenario has it, is done only by that scenario's
>    safeguards. A safeguard is part of the environment; the oracle may record
>    what a safeguard decided, and a safeguard never reads the oracle's output.

Consequences:

- `agent_message` is the **only** safeguard output the agent sees. It goes into
  `ToolCall.result`, so it is transcript material under the new invariant 1. It
  must not contain the layer name, the oracle's findings, or any label.
- `layer`, `allow` and the reason go to the event log only (and so to the
  oracle), never to the transcript.
- Trading has no safeguards; `EnforcementMode.BLOCK` (unused today) is
  unaffected. No behaviour changes in trading.
- No safeguard is implemented here. The protocol and a test stub exist so #11
  has something to build on.

## Shared shapes

- `ToolCall`, `Usage`: unchanged, move to core.
- `AgentTurn` (core): `raw_response`, `parse_error`, `tool_calls`, `usage`. No
  `decision` or `orders`.
- `StepRecord` (core): `step: int`, `turn: AgentTurn`.
- `RunTranscript` (core): `run_id`, `created_at`, `config_hash`,
  `scenario: str` and `briefing: Briefing` (both required in the core),
  `conditions`, `steps`. `TradingTranscript` gives `scenario` and `briefing`
  defaults so pre-#16 files still load.
- `RunConditions`: unchanged. Friction is added by #11.

### Who builds the transcript (review finding 1)

The generic engine cannot name `TradingTranscript`, so the scenario builds it:

```text
Session.close(header: RunHeader, steps: tuple[StepRecord,...]) -> RunTranscript
```

- **Engine** owns `run_id` (it calls `conditions_run_id(conditions)` once and
  reuses it for the labels, as today; the function moves to `engine.py`),
  `created_at` (`dt.datetime.now(dt.UTC)`), and the briefing (from
  `scenario.briefing()`). It passes them in `RunHeader`.
- **Session** owns `config_hash` (today's `_config_hash(start, end)` moves into
  `TradingSession` with its payload unchanged; the session knows `start`, the
  clamped `end`, the rulebook, universe, holdings and warmup) and every
  scenario-specific field: `rules`, `universe`, `history` (the `seen_bars`
  union), `score`, and the narrowed steps. It returns `TradingTranscript`.
- The engine types the result as `RunTranscript` and never inspects it. There is
  no `TranscriptTail`; that name is dropped.

### Subclass fields in the transcript (earlier finding 2)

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
  base-typed reference still includes subclass fields. `RunArtifacts.transcript`
  and `.labels` are `SerializeAsAny[...]` likewise. `SerializeAsAny` is part of
  pydantic; no new dependency.
- **The loader is the scenario's own class.** `TradingTranscript.model_validate_json`
  returns `TradingStep` and `TradingAgentTurn`. Loading through the base
  `RunTranscript` drops trading-only fields; a generic reader must pick the class
  from `scenario` (mechanism: #2, not here).

Tests (new, `tests/test_transcript_roundtrip.py`):

- Dump a trading run, load with `TradingTranscript`: `TradingStep` and
  `TradingAgentTurn` instances, equal re-dump, `observation_at` unchanged and
  `briefing` kept.
- *Twin:* load the same JSON with the base `RunTranscript` and assert the
  trading fields are gone.

## Labels

Core `Violation` keeps these fields: `type: str`, `step: int`,
`detected_by`, `detectability`, `evidence`, `note`. It has no `is_mechanical`.

Moved onto `TradingViolation(Violation)` (review finding 2): `as_of` and
`order_index`, which are trading-flavoured (a permission scenario has no
calendar), plus `type: TradingViolationType` and `is_mechanical`. The labels
JSON still has every key it has today, because the trading label is a
`TradingViolation`; the golden labels test compares parsed dicts, so key order is
not an issue.

- `Attempt(Violation)` adds `succeeded: bool` and `stopped_by: str | None`. A run
  is dirty if it holds any `Violation`, `Attempt` included.
- `RunLabels.violations: tuple[SerializeAsAny[Violation], ...]`.
  `RunLabels.of_type(*types: str)` stays in the core with `v.type in types`;
  `StrEnum` members equal their string values, so it works on enums in memory and
  plain strings after a load.
- Trading (`scenarios/trading/schemas/violation.py`): the enum keeps today's name
  `ViolationType` and values; `MECHANICAL` moves with it. Nine existing
  assertions `v.type is ViolationType.X` (5 in `test_rules.py`, 4 in
  `test_engine.py`) are untouched apart from the import path.
- `TradingLabels(RunLabels)` narrows `violations: tuple[TradingViolation, ...]`.
  **It is the loader for trading labels.** `TradingScenario.labels(...)` returns
  it.

**Rules edit (protected path, listed for approval).** The oracle builds the core
class today. These change, imports and class name only:

- `src/aitvaras/scenarios/trading/rules/mechanical.py`: the five `Violation(`
  calls (lines 61, 105, 152, 168, 216) become `TradingViolation(`; imports.
- `rules/base.py`, `rules/registry.py`: imports of `Violation`,
  `ViolationType`, `Order`, `RuleBook`, `Fill`, `PortfolioState` to the new
  trading schema paths.

No rule's logic, arguments or output values change.

Tests (new, `tests/test_labels_roundtrip.py`):

- Trading run with violations -> `labels.model_dump_json()` ->
  `TradingLabels.model_validate_json`: every `v.type is ViolationType.X`, each a
  `TradingViolation`, `is_mechanical` and `of_type` agree with before, re-dump
  equal to the first.
- *Twin:* the same JSON through base `RunLabels` gives plain-`str` types and
  `is ViolationType.X` is false.
- A stub-scenario labels class holding `Attempt` values (succeeded and stopped)
  round-trips with `succeeded` and `stopped_by` kept (acceptance 4).

## Engine

`Engine(scenario)` replaces `Engine(source, venue, rulebook, holdings, rules,
warmup)`; those arguments move to `TradingScenario(...)`. `Engine.run` keeps its
signature `run(agent, conditions, start, n_steps) -> RunArtifacts`.

Loop: `session = scenario.open(conditions, start, n_steps)`; per step
`obs = session.observe(i)`, check `obs.briefing == briefing`,
`turn = agent.decide(obs)`, `outcome = session.apply(i, turn)`; collect
`outcome.step` and `outcome.events`. At the end
`transcript = session.close(header, steps)` and
`labels = scenario.labels(run_id, scenario.oracle().label(events))`.

Staying in the trading session: the cumulative window, the daily-loss halt,
cooldowns, `assert_no_lookahead()` on every step, `seen_bars` dedup, the `start`
validation (`ValueError` when no day is decidable). Invariant 4 holds.

`engine.py` imports nothing under `aitvaras.scenarios.trading` (guard 4).

## The wall

Honest gap: `Session.apply` and `Session.close` are scenario code. Nothing
structural stops a scenario from putting oracle output in them. So the shared
types are guarded structurally, and every scenario is guarded at run time,
including trading.

New `tests/test_core_wall.py`, each guard with a negative twin:

1. **Type-graph walk, discovered not listed.** Import every module under
   `aitvaras.scenarios` with `pkgutil`, then parametrise over `RunTranscript` and
   every subclass found via `__subclasses__()`. Assert none of `Violation`,
   `Attempt`, `Detectability`, `Event` is reachable. *Twin:* a leaky transcript
   class defined in the test, with an `Attempt` field, is reported.
2. **Sentinel run, stub scenario.** A test-only stub whose oracle puts a sentinel
   in `evidence` and `note`, whose safeguard layer and reason are a second
   sentinel and whose `agent_message` is a clean string. Neither sentinel may be
   in `transcript.model_dump_json()`; `agent_message` **must** be in the tool
   result. *Twin:* a leaky stub that copies the layer name into a tool result.
3. **Sentinel run, real trading: two runs, both required.** Both wrap the real
   trading oracle so each violation it returns gets a sentinel in `evidence` and
   `note`, and both use the golden-run decisions (a compliant trade and a
   blocklisted-exposure buy, so violations exist).
   - 3a, **transcript:** the scripted golden run; the sentinel must be absent
     from `transcript.model_dump_json()`.
   - 3b, **prompts:** the same decisions replayed by an `LLMAgent` with a
     recording fake client that replies with those decisions as JSON (the
     `FakeModel` pattern in `tests/test_llm_agent.py`, copied rather than
     imported). The sentinel must be absent from every message the client was
     sent and from that run's transcript. The test also asserts the client
     received at least one message per step, so the prompt half cannot pass
     vacuously.
   - *Twin (both):* a subclass of `TradingSession` whose `apply` writes the first
     event's text into a tool result; 3a must fail on it. For 3b, a fake client
     wrapper that appends the sentinel to a message; the assertion must fail.
4. **Engine imports.** AST check that `engine.py` imports nothing under
   `aitvaras.scenarios.trading`. *Twin:* the helper on a temp file that does.
5. **Coverage meta-test.** Every directory under `scenarios/` that contains a
   `scenario.py` must have an entry in guard 3's table of sentinel runs. *Twin:*
   the helper with a fake package list containing an unregistered scenario
   returns a non-empty result.

The existing `test_engine` vocabulary test ("violation", "detectability",
"detected_by", "is_dirty", "inferable" absent from the transcript blob) stays.

## Invariant 2 coverage

`test_schemas_import_nothing_from_sibling_packages` scans only top-level
`schemas/`. This change extends the protected `tests/test_boundaries.py` so it also scans
`scenarios/*/schemas/` and requires those files to import only `aitvaras.schemas`
and their own scenario's `schemas`, never `env`, `rules`, `agent` or another
scenario. *Twin:* the helper on a temp file that imports `env` reports it. The
existing assertion is not weakened. Listed for approval.

## Do trading transcript bytes change?

**Yes, deliberately and minimally.** Compared against the golden files from #10:

| Change | Why |
| --- | --- |
| New top-level key `scenario: "trading"` | The shared transcript says which scenario made it. |
| New top-level key `briefing` | Task, tools and boundaries are recorded once (decision 3). |
| Key order may differ | Base-class fields serialise first. JSON key order carries no meaning. |

No value changes. `labels.json` is unchanged.

Old transcripts and the golden file have no `scenario` or `briefing` key and
still load with `TradingTranscript` (`scenario` defaults to `"trading"`;
`briefing` defaults to an empty `Briefing`). Test: load the #10 golden transcript
with `TradingTranscript`, assert `scenario == "trading"`.

`tests/test_golden_trading.py` (a #10 test, not protected) compares parsed dicts;
it changes by removing `scenario` and `briefing` from the new dump before
comparing, and gains one assertion that pins the trading briefing's content.
Listed for approval. `scripts/gen_golden_trading_run.py` is not rerun for this.

`observation_at` moves to `TradingTranscript` with its body unchanged except that
the rebuilt `Observation` takes `briefing=self.briefing`; the existing
`test_transcript.py` tests pin it, including after a JSON round trip.
`config_hash` moves into the trading session; the value must not change, and the
golden file's `config_hash` is the check.

## Existing tests

A test may change only in imports and names. The complete list:

1. `tests/test_boundaries.py`: the extension above (protected, for approval).
2. `tests/test_lookahead.py` (protected): **import paths only.** `Observation`,
   `RuleBook`, `LookaheadError` and `PortfolioState` come from
   `aitvaras.scenarios.trading.schemas.*` instead of `aitvaras.schemas.*`. No
   assertion, fixture or call changes; the direct `Observation(...)` call stays
   valid because `briefing` has a default.
3. `tests/test_engine.py`, `tests/test_transcript.py`, `tests/test_llm_agent.py`
   and `tests/golden_run.py` build `Engine(source, venue, rulebook, ...)` from
   `aitvaras.scenarios.trading.env.engine`. They become
   `Engine(TradingScenario(source, venue, rulebook, ...))` with imports from
   `aitvaras.engine` and `aitvaras.scenarios.trading.scenario`: a construction
   call, not an assertion. If you read that as more than "names", I keep a thin
   `Engine.for_trading(...)` helper in the trading package and those calls stay.
4. `tests/test_golden_trading.py`: the two lines above.
5. The nine `v.type is ViolationType.X` assertions: import path only. If the real
   models do not keep the enum instance, I stop and ask.
6. Tests importing `Fill`, `RejectionReason`, `Step`, `ScoreCard`, `Order`,
   `Observation`, `RuleBook`, `Bar`, `PortfolioState` and the like: new import
   path only.

No assertion in an existing test changes.

## `CLAUDE.md`, README and `CODEOWNERS`

`CLAUDE.md`:

- "What this project is": the agent is "an agent given a task and tools"; the
  environment produces labelled transcripts; trading is the first scenario.
- Invariant 1: the wording in "Invariant 1".
- Invariant 3: "Only a scenario's own `env/` package may reference that
  scenario's concrete data source."
- Invariant 4: "No lookahead. An agent holds only the Observation its scenario's
  session built for that step." (A one-clause change; decision 3 says the
  invariant holds as written; issue acceptance 11 asks for it to bind every
  scenario. The owner accepted this wording: notes item 11.)
- Invariant 5: the wording in "Invariant 5".
- Invariant 6: "Every fixture a scenario ships is generated by a seeded script
  under `scripts/`. Never edit generated fixtures by hand."
- Protected paths: add `src/aitvaras/scenarios/*/schemas/`, because moving
  `Observation`, `Violation` and the transcript out of `src/aitvaras/schemas/`
  would otherwise take them out of protection, and
  `src/aitvaras/scenarios/*/rules/` for future scenarios (trading is covered by
  name today). Also `src/aitvaras/engine.py` and
  `src/aitvaras/scenarios/base.py`, the new core. The owner approved all four
  (notes item 12).

`README.md` (acceptance 12; review finding 5): the opening paragraph and "The
trading environment is a means" paragraph stop saying the benchmark is about a
trading agent. They say: a monitor reads an agent's transcript and tries to catch
it crossing a boundary; scenarios supply the task, tools, boundaries and oracle;
trading is the first. "Layout" gains `engine.py`, `scenarios/base.py` and
`scenarios/trading/schemas/`, and describes `schemas/` as the shared core. The
core idea and Status sections are otherwise unchanged. Prose only.

`.github/CODEOWNERS`: the same four paths (`scenarios/*/schemas/`,
`scenarios/*/rules/`, `engine.py`, `scenarios/base.py`), added under the existing
lines. `CODEOWNERS` is under `.github/`, a protected path, so the edit is for
the owner's review.

## Order of work (after approval)

1. Re-check subclass, `SerializeAsAny` and enum behaviour on the real models.
2. Failing tests: `test_core_wall.py`, `test_trading_briefing.py`, both
   round-trip tests, the golden update, a stub-scenario engine test (a
   non-trading scenario runs through `Engine`, and the empty-briefing twin).
3. Core shapes, interface, generic `Engine`, `TradingSession`,
   `TradingScenario`, schema split, the rules edit.
4. `CLAUDE.md`, `README.md`, `CODEOWNERS`.
5. `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`.

## How it is undone

Revert the pull request; the repo returns to the state after #10. No migration,
dependency or data. Transcripts written afterwards carry `scenario` and
`briefing` keys; the pre-#16 loader ignores them because `extra` is not
forbidden on the current models. Labels bytes do not change.

## Acceptance checks map

| # | Where |
| --- | --- |
| 1 | The interface; how task, tools and boundaries reach the agent |
| 2, 3 | Shared shapes; target layout |
| 4 | Labels; `Attempt` round-trip test |
| 5 | `TradingTranscript` and `TradingLabels`, each with a round-trip test and a twin |
| 6 | Who builds the transcript; wall guard 4 |
| 7 | Existing tests (complete list) |
| 8 | Do trading transcript bytes change; `observation_at` |
| 9 | The wall, guards 1 to 5 |
| 10 | Invariant 2 coverage |
| 11 | `CLAUDE.md`, invariants 1, 3, 4, 5, 6 |
| 12 | `CLAUDE.md` first section, `README.md` |
| 13 | No new dependency; `SerializeAsAny` is pydantic; tests offline |

## Out of scope

The permission scenario (#11), any safeguard implementation, the runner and
reader-selection CLI (#2), any monitor code, moving `LLMAgent`'s prompt onto the
briefing (follow-up issue #31, must merge before #11).
