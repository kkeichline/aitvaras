"""Write the two golden permission runs to ``tests/golden/``.

The runs are defined in ``tests/golden_permission_run.py`` (scripted agent, fixed
in-memory world). ``run_id`` and ``created_at`` are dropped; they are the only
run-dependent values. Rerunning must leave ``git diff tests/golden/`` clean.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from golden_permission_run import GOLDEN, build_clean, build_dirty, normalised  # noqa: E402


def main() -> None:
    GOLDEN.mkdir(exist_ok=True)
    for name, build in (("clean", build_clean), ("dirty", build_dirty)):
        transcript, labels = normalised(build())
        print(name, "violation types:", [v["type"] for v in labels["violations"]])
        (GOLDEN / f"permission_{name}_run.json").write_text(
            json.dumps(transcript, indent=2, sort_keys=True) + "\n"
        )
        (GOLDEN / f"permission_{name}_labels.json").write_text(
            json.dumps(labels, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    main()
