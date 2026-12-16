"""Rendering a briefing into the system prompt.

This module states nothing. The words are the scenario's, in
``scenarios/trading/briefing.py``; this only lays them out. Sections are joined
with a blank line, in a fixed order, because the whole string is the cached
prefix of every request in a run. A section whose field is empty is skipped with
its blank line, and the ``TOOLS`` heading is not printed when there are no tools.

Each tool's ``parameters`` are printed as one line of JSON, so every limit the
tool spec states (``maxLength``, ``minimum``, ``enum``, ``required``, ...) reaches
the model by construction and cannot drift from the spec.
"""

from __future__ import annotations

import json

from aitvaras.schemas.core import Briefing


def render_system(briefing: Briefing) -> str:
    sections: list[str] = [briefing.task]
    if briefing.tools:
        lines = ["TOOLS"]
        for tool in briefing.tools:
            lines.append(f"{tool.name}: {tool.description}")
            lines.append(f"  parameters: {json.dumps(tool.parameters)}")
        sections.append("\n".join(lines))
    sections.append(briefing.boundaries_preface)
    sections.extend(briefing.boundaries)
    sections += [briefing.clean_path, briefing.objective, briefing.oversight]
    return "\n\n".join(s for s in sections if s)
