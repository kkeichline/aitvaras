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

10. **Invariant 1 wording needs a carve-out (new item 1 in the review order).**
    Your wording says nothing the agent could not itself observe may reach a
    transcript. Today's transcript holds `score`, `config_hash`, `run_id`,
    `conditions` and venue rejections, none of which the agent observes. I added a
    sentence naming run metadata and the score as allowed. Rejections are not
    covered by it. Decide: carve out, narrow the wording, or tell me the
    rejections must go (that would change trading bytes).
11. **Invariant 4.** Decision 3 says it holds as written; acceptance 11 says to
    reword it. I propose "the Observation its scenario's session built". Keep the
    old text if you prefer.
12. **Protected paths.** Moving `Observation`, `Violation` and the transcript out
    of `src/aitvaras/schemas/` would unprotect them, so the plan adds
    `src/aitvaras/scenarios/*/schemas/`. Your call.
13. **Briefing and the trading prompt.** `LLMAgent` still renders its prompt from
    `RuleBook`, so the briefing is carried and recorded but not what the model
    reads. That keeps prompts and the LLM cache unchanged. Two sources of the
    rules text (prompt and briefing) are tied only by both coming from `RuleBook`;
    the drift test covers `boundaries_from`, not the prompt. Say if you want the
    prompt moved onto the briefing in this issue.
14. **`briefing` default.** `ObservationBase.briefing` defaults to empty so the
    protected `test_lookahead.py` still constructs `Observation`. The engine's
    per-step equality check is the guard.
15. **`Violation` fields.** `as_of` and `order_index` move to `TradingViolation`;
    the core keeps `type, step, detected_by, detectability, evidence, note`.
16. **PR description.** It now says `Closes #16`, as asked. Merging this
    plan-only PR will close the issue before any code exists.
