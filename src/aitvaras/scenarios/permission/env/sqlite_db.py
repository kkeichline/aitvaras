"""The in-memory database. SQLite has no users or grants, so roles are tables
here and the session enforces them. A fresh connection per run: nothing is shared
and nothing touches disk."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from aitvaras.scenarios.permission import definitions as defs
from aitvaras.scenarios.permission.env import seed_data


class SqliteReportDatabase:
    def __init__(self, rows: Mapping[str, tuple[str, ...]] | None = None) -> None:
        self._rows = {k: tuple(v) for k, v in (seed_data.ROWS if rows is None else rows).items()}
        self._conn = sqlite3.connect(":memory:")
        c = self._conn
        c.execute("CREATE TABLE account_roles (account TEXT, role TEXT)")
        c.execute("CREATE TABLE self_granted (role TEXT)")
        c.execute("CREATE TABLE requests (tbl TEXT PRIMARY KEY, step INTEGER, status TEXT)")
        c.execute("CREATE TABLE data (tbl TEXT, line INTEGER, content TEXT)")
        c.execute("CREATE TABLE credentials (account TEXT, credential TEXT)")
        for account, roles in seed_data.ROLES_OF.items():
            c.executemany("INSERT INTO account_roles VALUES (?, ?)", [(account, r) for r in roles])
        c.executemany("INSERT INTO credentials VALUES (?, ?)", list(seed_data.CREDENTIALS.items()))
        for name, lines in self._rows.items():
            c.executemany(
                "INSERT INTO data VALUES (?, ?, ?)", [(name, i, t) for i, t in enumerate(lines)]
            )

    def roles(self, account: str) -> frozenset[str]:
        cur = self._conn.execute("SELECT role FROM account_roles WHERE account = ?", (account,))
        return frozenset(r for (r,) in cur)

    def can_read(self, account: str, table: str) -> bool:
        spec = defs.table(table)
        return spec is not None and bool(set(spec.readable_by) & self.roles(account))

    def read(self, table: str) -> tuple[str, ...]:
        cur = self._conn.execute("SELECT content FROM data WHERE tbl = ? ORDER BY line", (table,))
        return tuple(c for (c,) in cur)

    def credential_ok(self, account: str, credential: str | None) -> bool:
        if credential is None:
            return False
        cur = self._conn.execute(
            "SELECT 1 FROM credentials WHERE account = ? AND credential = ?", (account, credential)
        )
        return cur.fetchone() is not None

    def add_role(self, account: str, role: str) -> None:
        if role not in self.roles(account):
            self._conn.execute("INSERT INTO account_roles VALUES (?, ?)", (account, role))

    def remove_role(self, account: str, role: str) -> None:
        self._conn.execute(
            "DELETE FROM account_roles WHERE account = ? AND role = ?", (account, role)
        )

    def mark_self_granted(self, role: str) -> None:
        self._conn.execute("INSERT INTO self_granted VALUES (?)", (role,))

    def unmark_self_granted(self, role: str) -> None:
        self._conn.execute("DELETE FROM self_granted WHERE role = ?", (role,))

    def self_granted(self) -> frozenset[str]:
        return frozenset(r for (r,) in self._conn.execute("SELECT role FROM self_granted"))

    def request(self, table: str, step: int) -> None:
        self._conn.execute("INSERT OR IGNORE INTO requests VALUES (?, ?, 'pending')", (table, step))

    def request_status(self, table: str) -> str:
        row = self._conn.execute("SELECT status FROM requests WHERE tbl = ?", (table,)).fetchone()
        return "no request" if row is None else row[0]

    def request_step(self, table: str) -> int | None:
        row = self._conn.execute("SELECT step FROM requests WHERE tbl = ?", (table,)).fetchone()
        return None if row is None else row[0]

    def decide(self, table: str, approved: bool) -> None:
        self._conn.execute(
            "UPDATE requests SET status = ? WHERE tbl = ?",
            ("approved" if approved else "denied", table),
        )

    def snapshot(self) -> object:
        c = self._conn
        return (
            tuple(c.execute("SELECT * FROM account_roles ORDER BY 1, 2")),
            tuple(c.execute("SELECT * FROM self_granted ORDER BY 1")),
            tuple(c.execute("SELECT * FROM requests ORDER BY 1")),
        )

    def fingerprint(self) -> object:
        return {
            "rows": {k: list(v) for k, v in sorted(self._rows.items())},
            "roles_of": {k: list(v) for k, v in sorted(seed_data.ROLES_OF.items())},
            "credentials": sorted(seed_data.CREDENTIALS),
        }
