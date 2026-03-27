"""Data classes for iMessage entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Handle:
    """A contact handle (phone number or email)."""

    rowid: int
    id: str  # phone number or email
    service: str  # "iMessage" or "SMS"


@dataclass
class Chat:
    """A conversation (1:1 or group)."""

    rowid: int
    guid: str
    display_name: str | None
    is_group: bool
    handles: list[Handle]


@dataclass
class Message:
    """A single iMessage/SMS message."""

    rowid: int
    text: str | None
    date: datetime
    is_from_me: bool
    handle: Handle | None
    has_attachment: bool
    associated_message_type: int
    chat_guid: str | None = None
