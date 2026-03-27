"""Read the Mail.app Envelope Index SQLite database."""

from __future__ import annotations

import glob as glob_mod
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bubbles.mail.models import Address, Email, Mailbox

# Apple's Core Data epoch: 2001-01-01 00:00:00 UTC
APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)


def apple_timestamp_to_datetime(timestamp: int | float | None) -> datetime | None:
    """Convert an Apple Core Data timestamp to a Python datetime."""
    if timestamp is None or timestamp == 0:
        return None
    return APPLE_EPOCH + timedelta(seconds=timestamp)


def find_envelope_index() -> Path | None:
    """Find the Mail.app Envelope Index database.

    The path varies by macOS version: ~/Library/Mail/V*/MailData/Envelope Index
    """
    pattern = str(Path.home() / "Library" / "Mail" / "V*" / "MailData" / "Envelope Index")
    matches = sorted(glob_mod.glob(pattern))
    if matches:
        return Path(matches[-1])  # Use the highest version
    return None


class MailReader:
    """Read-only access to the Mail.app Envelope Index database."""

    def __init__(self, db_path: Path | str | None = None):
        if db_path:
            self.db_path = Path(db_path)
        else:
            found = find_envelope_index()
            if found is None:
                self.db_path = Path.home() / "Library" / "Mail" / "V10" / "MailData" / "Envelope Index"
            else:
                self.db_path = found

    def _connect(self) -> sqlite3.Connection:
        """Open a read-only connection to the database."""
        uri = f"file:{self.db_path}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    def check_access(self) -> tuple[bool, str]:
        """Check whether the database is accessible.

        Returns (ok, message).
        """
        if not self.db_path.exists():
            return False, (
                f"Database not found at {self.db_path}. "
                "This tool requires macOS with Mail.app configured."
            )
        try:
            conn = self._connect()
            conn.execute("SELECT COUNT(*) FROM messages")
            conn.close()
            return True, "Mail database is accessible."
        except sqlite3.OperationalError as exc:
            msg = str(exc)
            if "unable to open database" in msg or "authorization denied" in msg:
                return False, (
                    "Permission denied reading Mail database.\n"
                    "Grant Full Disk Access to your terminal app:\n"
                    "  System Settings > Privacy & Security > Full Disk Access\n"
                    "Then restart your terminal."
                )
            return False, f"Error accessing Mail database: {msg}"

    def get_addresses(self) -> dict[int, Address]:
        """Return all addresses keyed by ROWID."""
        conn = self._connect()
        rows = conn.execute("SELECT ROWID, address, comment FROM addresses").fetchall()
        conn.close()
        return {
            r["ROWID"]: Address(
                rowid=r["ROWID"],
                address=r["address"],
                comment=r["comment"],
            )
            for r in rows
        }

    def get_mailboxes(self) -> list[Mailbox]:
        """Return all mailboxes."""
        conn = self._connect()
        rows = conn.execute("SELECT ROWID, url, name FROM mailboxes").fetchall()
        conn.close()
        return [
            Mailbox(rowid=r["ROWID"], url=r["url"], name=r["name"])
            for r in rows
        ]

    def get_emails(self, limit: int | None = None) -> list[Email]:
        """Return emails ordered by date_received descending.

        Args:
            limit: Maximum number of emails to return. None for all.
        """
        conn = self._connect()
        addresses = self.get_addresses()

        query = """
            SELECT
                m.ROWID,
                s.subject,
                m.sender,
                m.date_received,
                m.date_sent,
                m.mailbox,
                m.read
            FROM messages m
            LEFT JOIN subjects s ON s.ROWID = m.subject
            ORDER BY m.date_received DESC
        """
        if limit:
            query += f" LIMIT {int(limit)}"

        rows = conn.execute(query).fetchall()
        conn.close()

        emails: list[Email] = []
        for r in rows:
            emails.append(
                Email(
                    rowid=r["ROWID"],
                    subject=r["subject"],
                    sender=addresses.get(r["sender"]),
                    date_received=apple_timestamp_to_datetime(r["date_received"]),
                    date_sent=apple_timestamp_to_datetime(r["date_sent"]),
                    mailbox_id=r["mailbox"],
                    read=bool(r["read"]),
                )
            )
        return emails

    def get_email_count(self) -> int:
        """Return total number of emails."""
        conn = self._connect()
        count = conn.execute("SELECT COUNT(*) as cnt FROM messages").fetchone()["cnt"]
        conn.close()
        return count
