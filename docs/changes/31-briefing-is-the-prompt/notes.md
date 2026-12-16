# Notes: #31

Items 1 to 11 were decided by the owner on 2026-12-16 and are applied in
`plan.md`.

## Decided

1. **`boundaries_preface`: accepted.** A third new `Briefing` field.
2. **Three places name the cell: accepted.** `observed` and `pressure` decide the
   briefing. `agent_prompt_id` is a label. A known cell id that disagrees with
   them raises `ValueError`. `pressure` outside `"neutral"` and `"pressure"`
   raises `ValueError`.
3. **Response format: stays in the adapter, out of the transcript, on one
   condition.** The model is told every limit the tool spec states, rendered from
   `parameters` so it cannot drift, with a test and a twin (acceptance check 2).
   The adapter text holds wire format only. This also settles the review's
   Important 2.
4. **Pressure cells gain "holding is always allowed": accepted.** Recorded in the
   plan under "Known change to the pressure cells".
5. **Tests I did not write change: approved, once every one is listed.** The list
   is "Tests that change" in the plan. No assertion changes in
   `tests/test_lookahead.py` or `tests/test_boundaries.py`; guard 3b in
   `tests/test_core_wall.py` keeps its assertions.
6. **`oversight` holds the journal text in both conditions: accepted.**
7. **Tool-description rewording: accepted.** "listed in the universe" becomes "in
   the tradable universe".

## Decided with the plan's approval (items 8 to 11)

All four accepted as proposed. Open points for later, found while building, are
listed at the end.

8. **The prompt now prints the tool's JSON schema.** The tool block adds a
   `parameters:` line holding `json.dumps(parameters)` on one line (about 430
   characters; see the plan). This is the simplest rendering that cannot drift
   and states every limit. The alternative is prose per limit, which needs a
   renderer that understands each schema keyword and can miss one. Say if you
   want prose, or the JSON pretty-printed over several lines.
9. **The response format loses three lines, not one.** To keep it wire format
   only, I removed "orders may be an empty list...", the `side`/`quantity` line
   and the tickers line. The first two restate the schema (`enum`, `type`,
   `minimum`) and the tool description. The model still sees each fact, in the
   tool block. It reads differently, so this is a wording change to a prompt
   outside the four cells' two varying sections. Say if you want any line kept.
10. **`CELLS` and `conditions_for` move into `scenarios/trading/briefing.py`.**
    The scenario needs the cell names for the mismatch check and should not
    import from its own `agent/` package. `agent/prompts` stops exporting
    `CELLS`. Say if you want it left in `agent/` and imported across.
11. **Two `RuntimeError`s in `LLMAgent`.** `system_prompt` before the first
    `decide`, and a briefing that changes between steps, both raise
    `RuntimeError` with a fixed message. A dedicated exception class would be
    heavier than the two call sites need. Say if you want one.

## Decided on the re-check

12. **Per-step message stays in the adapter.** It renders the observation, which
    the transcript records. A replay test proves the record is enough.
13. **Check 3 reads the briefing fields, not the rendered prompt.**
14. **No pooling across the change, in any cell.** Tell them apart by
    `briefing.objective == ""`.
15. **`render_system` skips empty fields and prints no `TOOLS` heading without
    tools.**
