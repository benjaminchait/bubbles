"""Read the iMessage chat.db SQLite database."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bubbles.imessage.models import Chat, Handle, Message

# Apple's Core Data epoch: 2001-01-01 00:00:00 UTC
APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)

# After macOS High Sierra (10.13), dates are stored in nanoseconds
NANOSECOND_THRESHOLD = 1_000_000_000

DEFAULT_DB_PATH = Path.home() / "Library" / "Messages" / "chat.db"


def apple_timestamp_to_datetime(timestamp: int | float | None) -> datetime | None:
    """Convert an Apple Core Data timestamp to a Python datetime.

    Apple stores timestamps as seconds (or nanoseconds in newer macOS)
    since 2001-01-01 00:00:00 UTC.
    """
    if timestamp is None or timestamp == 0:
        return None
    # Newer macOS stores timestamps in nanoseconds
    if abs(timestamp) > NANOSECOND_THRESHOLD:
        timestamp = timestamp / 1_000_000_000
    return APPLE_EPOCH + timedelta(seconds=timestamp)


class IMessageReader:
    """Read-only access to the iMessage chat.db database."""

    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH

    def _connect(self) -> sqlite3.Connection:
        """Open a read-only connection to the database."""
        uri = f"file:{self.db_path}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    def check_access(self) -> tuple[bool, str]:
        """Check whether the database is accessible.

        Returns (ok, message) — if not ok, the message explains the problem.
        """
        if not self.db_path.exists():
            return False, (
                f"Database not found at {self.db_path}. "
                "This tool requires macOS with iMessage configured."
            )
        try:
            conn = self._connect()
            conn.execute("SELECT COUNT(*) FROM message")
            conn.close()
            return True, "iMessage database is accessible."
        except sqlite3.OperationalError as exc:
            msg = str(exc)
            if "unable to open database" in msg or "authorization denied" in msg:
                return False, (
                    "Permission denied reading iMessage database.\n"
                    "Grant Full Disk Access to your terminal app:\n"
                    "  System Settings > Privacy & Security > Full Disk Access\n"
                    "Then restart your terminal."
                )
            return False, f"Error accessing iMessage database: {msg}"

    def get_handles(self) -> list[Handle]:
        """Return all contact handles."""
        conn = self._connect()
        rows = conn.execute("SELECT ROWID, id, service FROM handle").fetchall()
        conn.close()
        return [Handle(rowid=r["ROWID"], id=r["id"], service=r["service"]) for r in rows]

    def get_chats(self) -> list[Chat]:
        """Return all chats with their associated handles."""
        conn = self._connect()

        chat_rows = conn.execute(
            "SELECT ROWID, guid, display_name FROM chat"
        ).fetchall()

        chats: list[Chat] = []
        for cr in chat_rows:
            handle_rows = conn.execute(
                """
                SELECT h.ROWID, h.id, h.service
                FROM handle h
                JOIN chat_handle_join chj ON chj.handle_id = h.ROWID
                WHERE chj.chat_id = ?
                """,
                (cr["ROWID"],),
            ).fetchall()

            handles = [
                Handle(rowid=hr["ROWID"], id=hr["id"], service=hr["service"])
                for hr in handle_rows
            ]

            chats.append(
                Chat(
                    rowid=cr["ROWID"],
                    guid=cr["guid"],
                    display_name=cr["display_name"],
                    is_group=len(handles) > 1,
                    handles=handles,
                )
            )

        conn.close()
        return chats

    def get_messages(self, limit: int | None = None) -> list[Message]:
        """Return messages ordered by date descending.

        Args:
            limit: Maximum number of messages to return. None for all.
        """
        conn = self._connect()

        # Build handle lookup
        handles_by_id: dict[int, Handle] = {}
        for h in self.get_handles():
            handles_by_id[h.rowid] = h

        query = """
            SELECT
                m.ROWID,
                m.text,
                m.date,
                m.is_from_me,
                m.handle_id,
                m.cache_has_attachments,
                m.associated_message_type,
                c.guid AS chat_guid
            FROM message m
            LEFT JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
            LEFT JOIN chat c ON c.ROWID = cmj.chat_id
            ORDER BY m.date DESC
        """
        if limit:
            query += f" LIMIT {int(limit)}"

        rows = conn.execute(query).fetchall()
        conn.close()

        messages: list[Message] = []
        for r in rows:
            dt = apple_timestamp_to_datetime(r["date"])
            if dt is None:
                continue
            messages.append(
                Message(
                    rowid=r["ROWID"],
                    text=r["text"],
                    date=dt,
                    is_from_me=bool(r["is_from_me"]),
                    handle=handles_by_id.get(r["handle_id"]),
                    has_attachment=bool(r["cache_has_attachments"]),
                    associated_message_type=r["associated_message_type"] or 0,
                    chat_guid=r["chat_guid"],
                )
            )
        return messages

    def get_message_count(self) -> int:
        """Return total number of messages."""
        conn = self._connect()
        count = conn.execute("SELECT COUNT(*) as cnt FROM message").fetchone()["cnt"]
        conn.close()
        return count
