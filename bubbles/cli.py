"""CLI entry point for Bubbles."""

from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from bubbles.imessage.reader import IMessageReader
from bubbles.mail.reader import MailReader

console = Console()


@click.group()
def cli() -> None:
    """Bubbles — local macOS iMessage & Mail.app analytics."""


@cli.group()
def imessage() -> None:
    """iMessage commands."""


@cli.group()
def mail() -> None:
    """Mail.app commands."""


@cli.command()
def status() -> None:
    """Check database access permissions."""
    console.print("\n[bold]Checking database access...[/bold]\n")

    ok, msg = IMessageReader().check_access()
    icon = "[green]✓[/green]" if ok else "[red]✗[/red]"
    console.print(f"  {icon} iMessage: {msg}")

    ok, msg = MailReader().check_access()
    icon = "[green]✓[/green]" if ok else "[red]✗[/red]"
    console.print(f"  {icon} Mail.app: {msg}")
    console.print()


@imessage.command("summary")
@click.option("--db", default=None, help="Path to chat.db (default: auto-detect)")
def imessage_summary(db: str | None) -> None:
    """Show a summary of the iMessage database."""
    reader = IMessageReader(db)

    ok, msg = reader.check_access()
    if not ok:
        console.print(f"[red]{msg}[/red]")
        raise SystemExit(1)

    total = reader.get_message_count()
    handles = reader.get_handles()
    chats = reader.get_chats()
    recent = reader.get_messages(limit=10)

    console.print(f"\n[bold]iMessage Summary[/bold]")
    console.print(f"  Total messages: {total:,}")
    console.print(f"  Contacts: {len(handles):,}")
    console.print(f"  Conversations: {len(chats):,}")

    group_chats = sum(1 for c in chats if c.is_group)
    console.print(f"  Group chats: {group_chats:,}")
    console.print(f"  1:1 chats: {len(chats) - group_chats:,}")

    if recent:
        console.print(f"\n[bold]Recent Messages[/bold]")
        table = Table(show_header=True)
        table.add_column("Date", style="dim")
        table.add_column("From")
        table.add_column("Text", max_width=50)

        for m in recent:
            sender = "Me" if m.is_from_me else (m.handle.id if m.handle else "Unknown")
            text = (m.text or "")[:50]
            table.add_row(
                m.date.strftime("%Y-%m-%d %H:%M"),
                sender,
                text,
            )
        console.print(table)
    console.print()


@mail.command("summary")
@click.option("--db", default=None, help="Path to Envelope Index (default: auto-detect)")
def mail_summary(db: str | None) -> None:
    """Show a summary of the Mail.app database."""
    reader = MailReader(db)

    ok, msg = reader.check_access()
    if not ok:
        console.print(f"[red]{msg}[/red]")
        raise SystemExit(1)

    total = reader.get_email_count()
    mailboxes = reader.get_mailboxes()
    recent = reader.get_emails(limit=10)

    unread = sum(1 for e in reader.get_emails() if not e.read)

    console.print(f"\n[bold]Mail.app Summary[/bold]")
    console.print(f"  Total emails: {total:,}")
    console.print(f"  Mailboxes: {len(mailboxes):,}")
    console.print(f"  Unread: {unread:,}")

    if recent:
        console.print(f"\n[bold]Recent Emails[/bold]")
        table = Table(show_header=True)
        table.add_column("Date", style="dim")
        table.add_column("From")
        table.add_column("Subject", max_width=50)
        table.add_column("Read")

        for e in recent:
            sender = e.sender.address if e.sender else "Unknown"
            date_str = e.date_received.strftime("%Y-%m-%d %H:%M") if e.date_received else "—"
            table.add_row(
                date_str,
                sender,
                (e.subject or "")[:50],
                "✓" if e.read else "✗",
            )
        console.print(table)
    console.print()
