"""Tests for the iMessage reader using an in-memory SQLite database."""

from __future__ import annotations

import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from bubbles.imessage.reader import (
    APPLE_EPOCH,
    IMessageReader,
    apple_timestamp_to_datetime,
)


# ---------------------------------------------------------------------------
# Timestamp conversion
# ---------------------------------------------------------------------------


class TestAppleTimestamp:
    def test_none_returns_none(self):
        assert apple_timestamp_to_datetime(None) is None

    def test_zero_returns_none(self):
        assert apple_timestamp_to_datetime(0) is None

    def test_seconds_since_2001(self):
        # 1 day = 86400 seconds after epoch
        result = apple_timestamp_to_datetime(86400)
        assert result is not None
        assert result.year == 2001
        assert result.month == 1
        assert result.day == 2

    def test_nanosecond_format(self):
        # Same 1-day offset but in nanoseconds
        ns = 86400 * 1_000_000_000
        result = apple_timestamp_to_datetime(ns)
        assert result is not None
        assert result.year == 2001
        assert result.month == 1
        assert result.day == 2

    def test_known_date(self):
        # 2024-01-01 00:00:00 UTC is 725760000 seconds after Apple epoch
        ts = 725760000
        result = apple_timestamp_to_datetime(ts)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 1


# ---------------------------------------------------------------------------
# Fixture: create a temporary chat.db with realistic schema
# ---------------------------------------------------------------------------


def _create_test_db(path: Path) -> None:
    """Create a minimal iMessage-like database for testing."""
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE handle (
            ROWID INTEGER PRIMARY KEY,
            id TEXT NOT NULL,
            service TEXT NOT NULL
        );

        CREATE TABLE chat (
            ROWID INTEGER PRIMARY KEY,
            guid TEXT NOT NULL,
            display_name TEXT
        );

        CREATE TABLE message (
            ROWID INTEGER PRIMARY KEY,
            text TEXT,
            date INTEGER,
            is_from_me INTEGER DEFAULT 0,
            handle_id INTEGER,
            cache_has_attachments INTEGER DEFAULT 0,
            associated_message_type INTEGER DEFAULT 0
        );

        CREATE TABLE chat_handle_join (
            chat_id INTEGER,
            handle_id INTEGER
        );

        CREATE TABLE chat_message_join (
            chat_id INTEGER,
            message_id INTEGER
        );

        -- Seed data: two contacts
        INSERT INTO handle VALUES (1, '+15551234567', 'iMessage');
        INSERT INTO handle VALUES (2, 'friend@example.com', 'iMessage');

        -- Two chats: one 1:1, one group
        INSERT INTO chat VALUES (1, 'iMessage;-;+15551234567', NULL);
        INSERT INTO chat VALUES (2, 'iMessage;-;chat123', 'Family Group');

        INSERT INTO chat_handle_join VALUES (1, 1);
        INSERT INTO chat_handle_join VALUES (2, 1);
        INSERT INTO chat_handle_join VALUES (2, 2);

        -- Messages (timestamps in seconds since 2001-01-01)
        INSERT INTO message VALUES (1, 'Hello!', 700000000, 0, 1, 0, 0);
        INSERT INTO message VALUES (2, 'Hi back!', 700000060, 1, 1, 0, 0);
        INSERT INTO message VALUES (3, 'Group msg', 700000120, 0, 2, 0, 0);
        INSERT INTO message VALUES (4, NULL, 700000180, 1, 1, 1, 0);

        INSERT INTO chat_message_join VALUES (1, 1);
        INSERT INTO chat_message_join VALUES (1, 2);
        INSERT INTO chat_message_join VALUES (2, 3);
        INSERT INTO chat_message_join VALUES (1, 4);
        """
    )
    conn.close()


@pytest.fixture()
def test_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "chat.db"
    _create_test_db(db_path)
    return db_path


# ---------------------------------------------------------------------------
# Reader tests
# ---------------------------------------------------------------------------


class TestIMessageReader:
    def test_check_access_ok(self, test_db: Path):
        reader = IMessageReader(test_db)
        ok, msg = reader.check_access()
        assert ok is True

    def test_check_access_missing_file(self, tmp_path: Path):
        reader = IMessageReader(tmp_path / "nonexistent.db")
        ok, msg = reader.check_access()
        assert ok is False
        assert "not found" in msg.lower()

    def test_get_handles(self, test_db: Path):
        reader = IMessageReader(test_db)
        handles = reader.get_handles()
        assert len(handles) == 2
        ids = {h.id for h in handles}
        assert "+15551234567" in ids
        assert "friend@example.com" in ids

    def test_get_chats(self, test_db: Path):
        reader = IMessageReader(test_db)
        chats = reader.get_chats()
        assert len(chats) == 2

        one_to_one = [c for c in chats if not c.is_group]
        groups = [c for c in chats if c.is_group]
        assert len(one_to_one) == 1
        assert len(groups) == 1
        assert groups[0].display_name == "Family Group"

    def test_get_messages(self, test_db: Path):
        reader = IMessageReader(test_db)
        messages = reader.get_messages()
        assert len(messages) == 4

        # Ordered by date descending — most recent first
        assert messages[0].rowid == 4
        assert messages[0].has_attachment is True
        assert messages[0].text is None

    def test_get_messages_limit(self, test_db: Path):
        reader = IMessageReader(test_db)
        messages = reader.get_messages(limit=2)
        assert len(messages) == 2

    def test_get_message_count(self, test_db: Path):
        reader = IMessageReader(test_db)
        assert reader.get_message_count() == 4

    def test_message_dates_are_datetimes(self, test_db: Path):
        reader = IMessageReader(test_db)
        messages = reader.get_messages()
        for m in messages:
            assert isinstance(m.date, datetime)

    def test_message_from_me_flag(self, test_db: Path):
        reader = IMessageReader(test_db)
        messages = reader.get_messages()
        from_me = [m for m in messages if m.is_from_me]
        assert len(from_me) == 2

    def test_message_has_chat_guid(self, test_db: Path):
        reader = IMessageReader(test_db)
        messages = reader.get_messages()
        for m in messages:
            assert m.chat_guid is not None
