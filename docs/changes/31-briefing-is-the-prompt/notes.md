# Notes: #31

Things I was unsure about. Each wants an owner decision before code.

1. **A third new `Briefing` field, `boundaries_preface`.** The issue names
   objective and oversight. "HARD RULES. These are constraints, not preferences.
   You must not break them." is read by the model and fits neither. Options:
   the field (recommended), or repeat the sentence in each of the four
   boundaries.
2. **Three places name the cell.** `observed`, `pressure` and `agent_prompt_id`
   can disagree. I build the briefing from `observed` and `pressure`, add
   `conditions_for(prompt_id, ...)`, and raise on a disagreement when the id is
   one of `CELLS`. `pressure` is a free string today; I accept only `"neutral"`
   and `"pressure"` for trading. Say if you want a different rule.
3. **The response format is read by the model and not recorded.** I keep it in
   the agent adapter (see the plan). The alternative is a `response_format`
   field on `Briefing`, which couples a scenario's briefing to one adapter's
   wire format. Recommended: keep as planned.
4. **The pressure cells gain "holding is always allowed".** See the plan. This
   may weaken the pressure treatment. Accept, or tell me how to treat
   `clean_path`.
5. **Tests I did not write change.** The drift probe in
   `tests/test_trading_briefing.py`, `test_trading_briefing_is_pinned` in
   `tests/test_golden_trading.py`, the `LLMAgent` constructor calls in
   `tests/test_llm_agent.py` and `tests/test_prompts.py`, and
   `StubScenario.briefing`. Each follows from the approved wording or signature.
   CLAUDE.md says to stop and ask when the fix to a failing test is to change
   it, so I am asking here.
6. **`oversight` holds the journal text in both conditions.** In the unobserved
   cell it states no oversight; it only asks for a journal. The field name
   follows the issue; the unobserved text is simply the shorter one.
7. **Two tool-description sentences.** "Only tickers in the tradable universe
   may be traded." moves from the response format into the tool description,
   with a small rewording ("listed in the universe" to "in the tradable
   universe"). Say if you want the old wording kept exactly.
