"""Tests for the Mail.app reader using an in-memory SQLite database."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from bubbles.mail.reader import MailReader, apple_timestamp_to_datetime


# ---------------------------------------------------------------------------
# Timestamp conversion
# ---------------------------------------------------------------------------


class TestAppleTimestampMail:
    def test_none_returns_none(self):
        assert apple_timestamp_to_datetime(None) is None

    def test_zero_returns_none(self):
        assert apple_timestamp_to_datetime(0) is None

    def test_known_date(self):
        # 2024-01-01 00:00:00 UTC = 725760000 seconds after Apple epoch
        result = apple_timestamp_to_datetime(725760000)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 1


# ---------------------------------------------------------------------------
# Fixture: create a temporary Envelope Index with realistic schema
# ---------------------------------------------------------------------------


def _create_test_db(path: Path) -> None:
    """Create a minimal Mail.app-like database for testing."""
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE addresses (
            ROWID INTEGER PRIMARY KEY,
            address TEXT,
            comment TEXT
        );

        CREATE TABLE subjects (
            ROWID INTEGER PRIMARY KEY,
            subject TEXT
        );

        CREATE TABLE mailboxes (
            ROWID INTEGER PRIMARY KEY,
            url TEXT,
            name TEXT
        );

        CREATE TABLE messages (
            ROWID INTEGER PRIMARY KEY,
            subject INTEGER,
            sender INTEGER,
            date_received REAL,
            date_sent REAL,
            mailbox INTEGER,
            read INTEGER DEFAULT 0
        );

        -- Seed data
        INSERT INTO addresses VALUES (1, 'alice@example.com', 'Alice');
        INSERT INTO addresses VALUES (2, 'bob@example.com', 'Bob');

        INSERT INTO subjects VALUES (1, 'Hello there');
        INSERT INTO subjects VALUES (2, 'Meeting notes');
        INSERT INTO subjects VALUES (3, 'Unread item');

        INSERT INTO mailboxes VALUES (1, 'imap://mail.example.com/INBOX', 'INBOX');
        INSERT INTO mailboxes VALUES (2, 'imap://mail.example.com/Sent', 'Sent');

        -- Emails (timestamps in seconds since 2001-01-01)
        INSERT INTO messages VALUES (1, 1, 1, 700000000, 699999900, 1, 1);
        INSERT INTO messages VALUES (2, 2, 2, 700001000, 700000900, 1, 1);
        INSERT INTO messages VALUES (3, 3, 1, 700002000, 700001900, 1, 0);
        """
    )
    conn.close()


@pytest.fixture()
def test_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "Envelope Index"
    _create_test_db(db_path)
    return db_path


# ---------------------------------------------------------------------------
# Reader tests
# ---------------------------------------------------------------------------


class TestMailReader:
    def test_check_access_ok(self, test_db: Path):
        reader = MailReader(test_db)
        ok, msg = reader.check_access()
        assert ok is True

    def test_check_access_missing_file(self, tmp_path: Path):
        reader = MailReader(tmp_path / "nonexistent.db")
        ok, msg = reader.check_access()
        assert ok is False
        assert "not found" in msg.lower()

    def test_get_addresses(self, test_db: Path):
        reader = MailReader(test_db)
        addresses = reader.get_addresses()
        assert len(addresses) == 2
        assert addresses[1].address == "alice@example.com"
        assert addresses[1].comment == "Alice"

    def test_get_mailboxes(self, test_db: Path):
        reader = MailReader(test_db)
        mailboxes = reader.get_mailboxes()
        assert len(mailboxes) == 2
        names = {m.name for m in mailboxes}
        assert "INBOX" in names
        assert "Sent" in names

    def test_get_emails(self, test_db: Path):
        reader = MailReader(test_db)
        emails = reader.get_emails()
        assert len(emails) == 3

        # Ordered by date_received descending
        assert emails[0].rowid == 3
        assert emails[0].read is False
        assert emails[0].subject == "Unread item"

    def test_get_emails_limit(self, test_db: Path):
        reader = MailReader(test_db)
        emails = reader.get_emails(limit=2)
        assert len(emails) == 2

    def test_get_email_count(self, test_db: Path):
        reader = MailReader(test_db)
        assert reader.get_email_count() == 3

    def test_email_sender_resolved(self, test_db: Path):
        reader = MailReader(test_db)
        emails = reader.get_emails()
        for e in emails:
            assert e.sender is not None
            assert "@" in e.sender.address

    def test_email_dates_are_datetimes(self, test_db: Path):
        reader = MailReader(test_db)
        emails = reader.get_emails()
        for e in emails:
            assert isinstance(e.date_received, datetime)

    def test_unread_count(self, test_db: Path):
        reader = MailReader(test_db)
        emails = reader.get_emails()
        unread = [e for e in emails if not e.read]
        assert len(unread) == 1
