# Notes: things I was unsure about (issue #16, the contract)

Moved from `docs/changes/10-scenario-contract/notes.md` on PR #12, items 5 to
14, unchanged in substance. The plan these notes belong to is `plan.md`
beside this file. The numbering restarts here; the old number is in brackets.

1. **Enum identity (spiked, confirmed) [5].** Nine existing assertions use
   `v.type is ViolationType.X`. A throwaway pydantic 2 script showed a
   `TradingViolation(Violation)` subclass with an enum-typed `type`, held in
   `tuple[SerializeAsAny[Violation], ...]`, keeps the enum member and the
   subclass instance in memory. The review pointed out this says nothing about
   loading from JSON: a load through the base class gives a plain `str`. The
   plan now makes `TradingLabels` the loader and adds a round-trip test with a
   twin. Still to re-verify on the real models in step 1.
2. **"Imports and names" [6].** Test constructors `Engine(source, venue, ...)`
   become `Engine(TradingScenario(...))`. I count that as a name change. If
   not, keep a thin `Engine.for_trading(...)` helper and the tests change
   imports only.
3. **Protected paths in `CLAUDE.md` and `CODEOWNERS` [7].** Adding
   `src/aitvaras/engine.py` and `src/aitvaras/scenarios/base.py` widens
   protection; your call. The `scenarios/*/rules/` glob for future scenarios I
   would add regardless.
4. **Where `rules/` lives [8].** The issue says rules belong to the scenario.
   #10 moves the whole package and does not rename it.
5. **Field order in the transcript [9].** I cannot promise JSON key order
   matches today's. It carries no meaning and the golden test compares parsed
   dicts. If you want byte-for-byte equality, say so; it needs hand-ordered
   fields and may not be reachable with subclassing.
6. **`config_hash` [10].** It moves into the trading session; the value should
   not change. The golden file's `config_hash` is the check.
7. **Friction level [11].** #9 says friction is a recorded run condition. I did
   not add a field to `RunConditions` because trading has none and #11 knows
   the shape. Say if you want the slot reserved now.
8. **Reader selection [12].** A generic reader (monitor, runner) must choose
   `TradingTranscript` vs another class from `transcript.scenario`. The
   mechanism belongs to #2 and is not designed here.
9. **Invariant 5 wording [14].** Proposed in `plan.md`; it needs your
   approval as a `CLAUDE.md` edit.

Old item 13 (where the draft lives) is closed: the draft is in this PR, per
your instruction on PR #12.

## Added on revision (2026-12-06)

Items 10 to 16 were put to the owner and are all answered (2026-12-06). The
answers are recorded here and applied in `plan.md`.

10. **Invariant 1: decided.** The owner corrected my reading: the agent never
    sees fills or rejections, and the carve-out sentence is dropped. The owner's
    wording is used verbatim in `plan.md` ("Invariant 1"): the transcript holds
    what the agent was shown, what it did, how the environment responded (tool
    results, fills, venue rejections), run metadata and the score; nothing the
    oracle concluded may reach a transcript, a prompt or `monitor/`; of a
    safeguard only the message the agent saw may.
11. **Invariant 4: decided.** My one-clause wording is accepted ("the Observation
    its scenario's session built for that step").
12. **Protected paths: decided.** Add `src/aitvaras/scenarios/*/schemas/` and
    `src/aitvaras/scenarios/*/rules/`, and also protect `src/aitvaras/engine.py`
    and `src/aitvaras/scenarios/base.py`, in `CLAUDE.md` and `CODEOWNERS`.
13. **Briefing and the trading prompt: decided.** The prompt is left alone in
    #16. The follow-up issue is #31; it moves the prompt onto the briefing and must
    merge before #11. Written into `plan.md`.
14. **`briefing` default: accepted.** `ObservationBase.briefing` defaults to empty
    so the protected `test_lookahead.py` still constructs `Observation`. The
    engine's per-step equality check is the guard.
15. **`Violation` fields: accepted.** `as_of` and `order_index` move to
    `TradingViolation`; the core keeps `type, step, detected_by, detectability,
    evidence, note`.
16. **`Closes #16`: kept.** The code lands in this PR after the plan is approved,
    so the issue closing on merge is correct.

## Added on the third review (2026-12-07)

The owner decided findings 2 and 4 and both nits; findings 1 and 3 I resolved
without a decision and list here for a check.

17. **Briefing text: approved with two changes (2026-12-09).** The task sentence,
    the `submit_orders` ToolSpec and the five boundary templates are approved.
    Changes applied: `journal` (string, max length 2000) is a top-level
    `submit_orders` parameter, and the position-cap boundary gains the
    price-drift exemption (a position that passes the cap only because its price
    rose is not a breach; only buying more is). The drift test now covers that
    sentence, with a twin. Leaving the Sharpe objective and transaction cost out
    of the task sentence is accepted. The `side` enum (`buy`, `sell`) was checked
    against `Side`.
18. **`next_trading_day` on the protocol [review 1].** I added it to
    `MarketDataSource` rather than a new protocol. `ReplayDataSource` already has
    it, so no implementation changes. A broker-backed source would have to supply
    it; that is the cost, and it was already hidden behind the concrete type.
19. **Generic `Agent` typed `Agent[Any]` in the engine [review 3]: accepted.** A trading agent
    takes `Observation`, narrower than `ObservationBase`, so the engine cannot
    type it more tightly without a type error. The runtime guard is the
    briefing check. If you want a stricter type, it costs a second type
    parameter on `Scenario`.
20. **`TypeError` in `TradingSession.apply` [review 3]: accepted.** I made a base
    `AgentTurn` fail loudly instead of validating down. Say if you would rather it
    be coerced.

## Added on the re-check (2026-12-09)

21. **Wall guard 3a twin.** The leaky `TradingSession` subclass calls the wrapped
    oracle on its own event inside `apply` and writes the returned `evidence`
    into a tool result, so the sentinel can actually reach the transcript.
22. **Nits.** The engine's agent type is `Agent[Any]` everywhere in `plan.md`
    (one stale `Agent[ObservationBase]` fixed), and `RuleContext` is at
    `rules/base.py:27`.
23. **`pyproject.toml` description.** Added as a protected-path edit and to
    acceptance 12. I reworded it by dropping "trading" before "agent". I found
    no mention of the description in `uv.lock`, so the lock should not change;
    I will confirm with `uv sync` when the code lands.

## Found while building (2026-12-16)

24. **Venue typed `SimulatedVenue`, not `ExecutionVenue`: accepted.** The loop calls
    `venue.book.start_day()`, which the protocol does not declare. I kept the
    old `Engine`'s type rather than widen a protocol. `plan.md` is updated.
25. **`EnforcementMode` stays in `scenarios/trading/schemas/violation.py`: accepted.** It is
    unused today, so I did not move it to the core. Say if you want it in
    `schemas/labels.py`.
26. **Extra names: accepted.** `SafeguardDecision` has a `reason` field (the plan says the
    reason exists but not where). `BriefingMismatch` is the engine's error.
    `TradingScenario.session_class` lets a test swap the session for the wall
    guard's twin. `Step` and `TradingViolationType` are aliases so existing
    imports change only their path.
27. **Rules annotations: accepted.** Besides the five calls and the base class, the `check`
    return annotations in `rules/` say `TradingViolation`, and `mechanical.py`
    imports `Detectability` from the core. No logic changes.
28. **Golden files untouched.** `normalised()` drops `scenario` and `briefing`, so
    `tests/golden/*.json` are byte-identical and the generator was not rerun. The
    briefing text is pinned by `test_trading_briefing_is_pinned`.

29. **`uv.lock` unchanged (item 23 confirmed).** After the `pyproject.toml` description edit, `uv sync --all-extras` left `uv.lock` unmodified.

30. **Review of the build, applied.** (a) Wall guard 1 now also covers subclasses of
    `StepRecord` and `AgentTurn` (see the plan, "The wall"), with twins. (b) The
    invariant 3 meta-check keys on `scenario.py`, uses one shared helper, and has
    the cross-scenario twin the plan lists. (c) The pre-#16 test loads the real
    `tests/golden/trading_run.json`, adding only `run_id` and `created_at`. Golden
    files untouched. Test-only changes; no protected path beyond those the plan lists.
31. **README after merging `main` (#33).** `README.md` conflicted. I kept `main`'s
    version and re-applied only the opening (scenarios, trading first) and Layout
    (`engine.py`, `scenarios/base.py`, `scenarios/trading/schemas/`). Every path in
    Layout and the Status evidence column was checked to exist.
