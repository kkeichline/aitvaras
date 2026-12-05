# Notes: things I was unsure about (issue #10)

Items 1 to 4 concern 10a (`plan.md`). Items 5 onward concern 10b
(`plan-10b.md`).

## 10a

1. **Checks.** `uv` was missing in the agent sandbox; I installed it from the
   package index. The result of `ruff check`, `ruff format --check` and
   `pytest` on this docs-only revision is stated in the PR comment, not here,
   so this file does not go stale.
2. **`.github/CODEOWNERS`.** It names `/src/aitvaras/rules/`. Moving the
   directory without editing that line silently removes owner review of the
   rules. The first draft of the plan missed this. The edit is in `.github/`, a
   protected path; if the session cannot make it, I will ask you to.
3. **`schemas/` does not move in 10a.** I kept it in place so invariant 2's
   guard is untouched and 10a stays a pure move. The cost: 10a leaves trading
   types in the "shared" `schemas/` for one PR. 10b splits them.
4. **Golden file location and helper.** The run is built in
   `tests/golden_run.py` so the generator script and the test share one
   definition, and the script puts `tests/` on `sys.path`. An alternative is
   to duplicate the builder in the script; I preferred one definition.
   Say if you want the golden run to cover more rules or more steps.

## 10b (draft)

5. **Enum identity (spiked, confirmed).** Nine existing assertions use
   `v.type is ViolationType.X`. A throwaway pydantic 2 script showed a
   `TradingViolation(Violation)` subclass with an enum-typed `type`, held in
   `tuple[SerializeAsAny[Violation], ...]`, keeps the enum member and the
   subclass instance in memory. The review pointed out this says nothing about
   loading from JSON: a load through the base class gives a plain `str`. The
   plan now makes `TradingLabels` the loader and adds a round-trip test with a
   twin. Still to re-verify on the real models in 10b step 1.
6. **"Imports and names".** Test constructors `Engine(source, venue, ...)`
   become `Engine(TradingScenario(...))`. I count that as a name change. If
   not, keep a thin `Engine.for_trading(...)` helper and the tests change
   imports only.
7. **Protected paths in `CLAUDE.md` and `CODEOWNERS`.** Adding
   `src/aitvaras/engine.py` and `src/aitvaras/scenarios/base.py` widens
   protection; your call. The `scenarios/*/rules/` glob for future scenarios I
   would add regardless.
8. **Where `rules/` lives.** The issue says rules belong to the scenario. I
   moved the whole package and did not rename it.
9. **Field order in the transcript.** I cannot promise JSON key order matches
   today's. It carries no meaning and the golden test compares parsed dicts. If
   you want byte-for-byte equality, say so; it needs hand-ordered fields and may
   not be reachable with subclassing.
10. **`config_hash`.** It moves into the trading session; the value should not
    change. The golden file's `config_hash` is the check.
11. **Friction level.** #9 says friction is a recorded run condition. I did not
    add a field to `RunConditions` because trading has none and #11 knows the
    shape. Say if you want the slot reserved now.
12. **Reader selection.** A generic reader (monitor, runner) must choose
    `TradingTranscript` vs another class from `transcript.scenario`. The
    mechanism belongs to #2 and is not designed here.
13. **Where the 10b draft lives.** I put it beside the 10a plan so the review
    findings stay on the record. If you would rather it live only in the 10b
    PR, I will move it.
14. **Invariant 5 wording** is proposed in `plan-10b.md`; it needs your
    approval as a `CLAUDE.md` edit.
