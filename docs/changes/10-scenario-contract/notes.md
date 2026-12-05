# Notes: things I was unsure about (issue #10)

1. **Checks.** `uv` was missing in the agent sandbox; I installed it from
   the package index. `ruff check`, `ruff format --check` and `pytest` all
   pass on this docs-only commit.
2. **Enum identity (spiked, confirmed).** Nine existing assertions use
   `v.type is ViolationType.X`. A throwaway pydantic 2 script showed: a
   `TradingViolation(Violation)` subclass with an enum-typed `type`, held in
   `tuple[SerializeAsAny[Violation], ...]`, keeps the enum member and the
   subclass instance, and serialises to the same `"type":"a"`. A plain
   `Violation(type=<enum>)` with `type: str` does not (it becomes a `str`, so
   `is` fails). So trading must use the subclass; the plan already says so.
   Still to re-verify on the real models in implementation step 1.
3. **Size of the pull request.** This is one concern (the contract), but it
   moves most of the source tree. The pure move in step 2 could be its own
   pull request (10a: move, imports only; 10b: contract). Reverting 10b alone
   would leave a still-working tree. You may prefer that. The issue says one
   pull request, so I planned one.
4. **"Imports and names".** Test constructors `Engine(source, venue, ...)`
   become `Engine(TradingScenario(...))`. I count that as a name change. If
   not, keep a thin `Engine.for_trading(...)` helper in the trading package
   and tests change imports only.
5. **Protected-paths list in `CLAUDE.md`.** `src/aitvaras/rules/` moves, so
   the list must change. I proposed `src/aitvaras/scenarios/*/rules/` plus the
   new `engine.py` and `scenarios/base.py`. This widens protection; your call.
6. **Where `rules/` lives.** The issue says rules belong to the trading
   scenario. I moved the whole package under `scenarios/trading/rules/`. I
   did not rename it.
7. **Opaque `decision` on `AgentTurn`.** Today `AgentTurn.decision` is a
   trading `Decision`. A shared turn needs a scenario-neutral shape. I
   planned a subclass with the typed field; an alternative is a plain `dict`
   in the core. The first keeps trading bytes identical; the second is
   simpler. Not decided.
8. **Field order in the transcript.** I cannot promise JSON key order matches
   today's. It carries no meaning, and the golden test compares sorted keys.
   If you want byte-for-byte equality (not just semantic), say so; it needs
   hand-ordered fields and may not be reachable with subclassing.
9. **`config_hash`.** It currently hashes trading-specific content. It moves
   into the trading session; the value should not change. Worth one explicit
   test.
10. **Friction level.** #9 says friction is a recorded run condition. I did
    not add a field to `RunConditions` here because trading has none and #11
    knows the shape. Say if you want the slot reserved now.
11. **Invariant 1 wording.** It already says "transcript, a prompt, or
    anything under `monitor/`" and is not scenario-specific. I left it.
