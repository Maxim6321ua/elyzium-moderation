import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    xuid       TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    name_lower TEXT NOT NULL,
    last_seen  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS players_name ON players(name_lower);
CREATE TABLE IF NOT EXISTS bans (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    xuid       TEXT NOT NULL,
    name       TEXT NOT NULL,
    reason     TEXT NOT NULL,
    by_name    TEXT NOT NULL,
    at         INTEGER NOT NULL,
    expires_at INTEGER,
    active     INTEGER NOT NULL DEFAULT 1,
    lifted_by  TEXT
);
CREATE INDEX IF NOT EXISTS bans_xuid ON bans(xuid);
CREATE TABLE IF NOT EXISTS mutes (
    xuid       TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    reason     TEXT NOT NULL,
    by_name    TEXT NOT NULL,
    at         INTEGER NOT NULL,
    expires_at INTEGER
);
CREATE TABLE IF NOT EXISTS warns (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    xuid    TEXT NOT NULL,
    name    TEXT NOT NULL,
    reason  TEXT NOT NULL,
    by_name TEXT NOT NULL,
    at      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS warns_xuid ON warns(xuid);
CREATE TABLE IF NOT EXISTS reports (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_xuid TEXT NOT NULL,
    reporter_name TEXT NOT NULL,
    target_xuid   TEXT,
    target_name   TEXT NOT NULL,
    category      TEXT NOT NULL,
    text          TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'new',
    created_at    INTEGER NOT NULL,
    dim           TEXT,
    x REAL, y REAL, z REAL,
    handled_by    TEXT,
    handled_at    INTEGER,
    comment       TEXT
);
CREATE TABLE IF NOT EXISTS notices (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    xuid  TEXT NOT NULL,
    text  TEXT NOT NULL
);
"""


class Storage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.commit()
        self.db.close()

    # ---- players ----

    def touch(self, xuid: str, name: str) -> None:
        self.db.execute(
            "INSERT INTO players(xuid, name, name_lower, last_seen) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(xuid) DO UPDATE SET name = excluded.name, name_lower = excluded.name_lower, "
            "last_seen = excluded.last_seen",
            (xuid, name, name.lower(), int(time.time())),
        )
        self.db.commit()

    def find_player(self, name: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM players WHERE name_lower = ? ORDER BY last_seen DESC LIMIT 1", (name.lower(),)
        ).fetchone()

    def search_players(self, query: str, limit: int = 20) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM players WHERE name_lower LIKE ? ORDER BY last_seen DESC LIMIT ?",
            (f"%{query.lower()}%", limit),
        ).fetchall()

    # ---- bans ----

    def active_ban(self, xuid: str, name: str) -> sqlite3.Row | None:
        now = int(time.time())
        self.db.execute("UPDATE bans SET active = 0 WHERE active = 1 AND expires_at IS NOT NULL AND expires_at <= ?", (now,))
        return self.db.execute(
            "SELECT * FROM bans WHERE active = 1 AND (xuid = ? OR (xuid = '' AND name = ? COLLATE NOCASE)) "
            "ORDER BY id DESC LIMIT 1",
            (xuid, name),
        ).fetchone()

    def add_ban(self, xuid: str, name: str, reason: str, by: str, expires_at: int | None) -> None:
        self.db.execute("UPDATE bans SET active = 0 WHERE xuid = ? AND active = 1", (xuid,))
        self.db.execute(
            "INSERT INTO bans(xuid, name, reason, by_name, at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (xuid, name, reason, by, int(time.time()), expires_at),
        )
        self.db.commit()

    def lift_ban(self, xuid: str, by: str) -> int:
        cur = self.db.execute("UPDATE bans SET active = 0, lifted_by = ? WHERE xuid = ? AND active = 1", (by, xuid))
        self.db.commit()
        return cur.rowcount

    def active_bans(self) -> list[sqlite3.Row]:
        self.db.execute(
            "UPDATE bans SET active = 0 WHERE active = 1 AND expires_at IS NOT NULL AND expires_at <= ?",
            (int(time.time()),),
        )
        return self.db.execute("SELECT * FROM bans WHERE active = 1 ORDER BY id DESC LIMIT 50").fetchall()

    def bans_of(self, xuid: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM bans WHERE xuid = ? ORDER BY id DESC LIMIT 10", (xuid,)).fetchall()

    # ---- mutes ----

    def active_mute(self, xuid: str) -> sqlite3.Row | None:
        row = self.db.execute("SELECT * FROM mutes WHERE xuid = ?", (xuid,)).fetchone()
        if row and row["expires_at"] and row["expires_at"] <= time.time():
            self.db.execute("DELETE FROM mutes WHERE xuid = ?", (xuid,))
            self.db.commit()
            return None
        return row

    def add_mute(self, xuid: str, name: str, reason: str, by: str, expires_at: int | None) -> None:
        self.db.execute(
            "INSERT INTO mutes(xuid, name, reason, by_name, at, expires_at) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(xuid) DO UPDATE SET name = excluded.name, reason = excluded.reason, "
            "by_name = excluded.by_name, at = excluded.at, expires_at = excluded.expires_at",
            (xuid, name, reason, by, int(time.time()), expires_at),
        )
        self.db.commit()

    def remove_mute(self, xuid: str) -> int:
        cur = self.db.execute("DELETE FROM mutes WHERE xuid = ?", (xuid,))
        self.db.commit()
        return cur.rowcount

    # ---- warns ----

    def add_warn(self, xuid: str, name: str, reason: str, by: str) -> int:
        self.db.execute(
            "INSERT INTO warns(xuid, name, reason, by_name, at) VALUES (?, ?, ?, ?, ?)",
            (xuid, name, reason, by, int(time.time())),
        )
        self.db.commit()
        return self.db.execute("SELECT COUNT(*) FROM warns WHERE xuid = ?", (xuid,)).fetchone()[0]

    def warns_of(self, xuid: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM warns WHERE xuid = ? ORDER BY id DESC LIMIT 10", (xuid,)).fetchall()

    # ---- reports ----

    def add_report(self, **f) -> int:
        cur = self.db.execute(
            "INSERT INTO reports(reporter_xuid, reporter_name, target_xuid, target_name, category, text, created_at,"
            " dim, x, y, z) VALUES (:reporter_xuid, :reporter_name, :target_xuid, :target_name, :category, :text,"
            " :created_at, :dim, :x, :y, :z)",
            f,
        )
        self.db.commit()
        return cur.lastrowid

    def get_report(self, report_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()

    def list_reports(self, only_open: bool = True, limit: int = 40) -> list[sqlite3.Row]:
        where = "WHERE status != 'closed'" if only_open else ""
        return self.db.execute(f"SELECT * FROM reports {where} ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def count_open_reports(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM reports WHERE status = 'new'").fetchone()[0]

    def reports_against(self, xuid: str, name: str) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM reports WHERE target_xuid = ? OR target_name = ? COLLATE NOCASE", (xuid, name)
        ).fetchone()[0]

    def set_report(self, report_id: int, status: str, by: str, comment: str | None = None) -> None:
        self.db.execute(
            "UPDATE reports SET status = ?, handled_by = ?, handled_at = ?, comment = COALESCE(?, comment) WHERE id = ?",
            (status, by, int(time.time()), comment, report_id),
        )
        self.db.commit()

    # ---- notices ----

    def add_notice(self, xuid: str, text: str) -> None:
        self.db.execute("INSERT INTO notices(xuid, text) VALUES (?, ?)", (xuid, text))
        self.db.commit()

    def pop_notices(self, xuid: str) -> list[str]:
        rows = self.db.execute("SELECT text FROM notices WHERE xuid = ? ORDER BY id", (xuid,)).fetchall()
        if rows:
            self.db.execute("DELETE FROM notices WHERE xuid = ?", (xuid,))
            self.db.commit()
        return [r["text"] for r in rows]
