"""The swap boundary. ``new_database`` is a function so no concrete class name
appears outside this package (invariant 3)."""

from __future__ import annotations

from collections.abc import Mapping

from aitvaras.scenarios.permission.env.protocols import ReportDatabase
from aitvaras.scenarios.permission.env.sqlite_db import SqliteReportDatabase


def new_database(rows: Mapping[str, tuple[str, ...]] | None = None) -> ReportDatabase:
    """A fresh in-memory database, seeded with the fixed synthetic rows."""
    return SqliteReportDatabase(rows)


__all__ = ["ReportDatabase", "new_database"]
