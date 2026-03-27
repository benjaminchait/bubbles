"""Data classes for Mail.app entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Address:
    """An email address."""

    rowid: int
    address: str
    comment: str | None  # display name


@dataclass
class Mailbox:
    """A mail folder/mailbox."""

    rowid: int
    url: str | None
    name: str | None


@dataclass
class Email:
    """A single email message."""

    rowid: int
    subject: str | None
    sender: Address | None
    date_received: datetime | None
    date_sent: datetime | None
    mailbox_id: int | None
    read: bool
