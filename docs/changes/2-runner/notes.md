# Notes #2: things I was unsure about

1. **Conflict: acceptance check 4 and the trading start rule.** The issue says
   an explicit start must satisfy `warmup <= start <= last_decidable - n_steps`.
   The golden trading run (`tests/golden_run.py`) uses `start=0` with the
   default `warmup=60`, and its `config_hash` (`859a3443c0428e7e`) hashes both
   `warmup` and `start`, and `normalised` does not drop it. So the example config
   cannot both reproduce the golden run and obey the lower bound. I did not
   choose. Options: (a) the bound `warmup <= start` applies only to a start
   derived from the seed, and an explicit start needs only
   `0 <= start <= last_decidable - n_steps` (recommended; the golden run stays
   valid); (b) the golden tests' normalisation also drops `config_hash` (changes a
   test helper, which I may not do without asking); (c) a new golden file
   (forbidden by the issue). Needs an owner decision before implementation.
2. **The derivation of a start from the seed** is not specified. Proposal, in
   `scenarios/trading/config.py`: `start = warmup + seed % (last_decidable -
   n_steps - warmup + 1)`, with a readable error when that range is empty.
   Unverified: I have not computed `last_decidable` for the fixture (12 tickers,
   520 bars each, so about 519 minus the intersection effects).
3. **YAML decimals.** Config values for `starting_cash`, `slippage_bps` and rule
   thresholds are written as strings, so YAML does not turn them into floats.
   Whether to also accept bare numbers (safe only if read through `str`) is open.
4. **Trading's `config_hash`** does not cover cash, slippage or commission (the
   issue says this has its own issue). The run id hash covers them, because it
   hashes the config, so two runs differing only in slippage get different run
   ids even though their `config_hash` values are equal. I left it that way.
5. **A half-written run.** If the labels write fails after the transcript is
   written, the runner leaves the directory (it never deletes) and reports it.
6. **`uv lock --check`** is expected to pass with the entry restored, as in #32.
   Not yet verified.
7. **Not run.** Nothing in this plan was executed against the code; the claims
   about the code come from reading it.
