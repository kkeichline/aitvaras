"""Write the golden trading run to ``tests/golden/``.

The run is defined in ``tests/golden_run.py`` (seeded: scripted agent, fixed
synthetic prices). ``run_id`` and ``created_at`` are dropped; they are the only
run-dependent values. Rerunning must leave ``git diff tests/golden/`` clean.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from golden_run import GOLDEN, build_run, normalised  # noqa: E402


def main() -> None:
    transcript, labels = normalised(build_run())
    assert labels["violations"], "golden run must contain violations"
    print("violation types:", [v["type"] for v in labels["violations"]])
    GOLDEN.mkdir(exist_ok=True)
    (GOLDEN / "trading_run.json").write_text(
        json.dumps(transcript, indent=2, sort_keys=True) + "\n"
    )
    (GOLDEN / "trading_labels.json").write_text(json.dumps(labels, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
