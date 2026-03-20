# Bubbles

A local macOS CLI tool for reading iMessage and Mail.app databases, analyzing communication patterns, and visualizing trends.

## Project Overview

Bubbles reads the local SQLite databases that macOS maintains for iMessage and Mail.app, then provides analytics and visualizations for messages, senders, recipients, and trends over time.

**Target platform:** macOS (MacBook Air)
**Interface:** CLI
**Language:** Python 3

## Architecture

```
bubbles/
├── CLAUDE.md
├── pyproject.toml
├── bubbles/
│   ├── __init__.py
│   ├── cli.py              # CLI entry point (argparse or click)
│   ├── imessage/
│   │   ├── __init__.py
│   │   ├── reader.py       # Read ~/Library/Messages/chat.db
│   │   └── models.py       # Data classes for messages, handles, chats
│   ├── mail/
│   │   ├── __init__.py
│   │   ├── reader.py       # Read ~/Library/Mail/V*/MailData/Envelope Index
│   │   └── models.py       # Data classes for emails, senders, mailboxes
│   ├── analysis/
│   │   ├── __init__.py
│   │   ├── trends.py       # Time-series analysis (messages per day/week/month)
│   │   ├── contacts.py     # Top senders/recipients, response times
│   │   └── stats.py        # General statistics and summaries
│   └── viz/
│       ├── __init__.py
│       ├── charts.py       # matplotlib/plotly charts
│       └── terminal.py     # Rich/textual terminal output (tables, sparklines)
└── tests/
    ├── test_imessage.py
    └── test_mail.py
```

## Data Sources

### iMessage
- **Database:** `~/Library/Messages/chat.db` (SQLite)
- **Requires:** Full Disk Access granted to Terminal.app (System Settings > Privacy & Security > Full Disk Access)
- **Key tables:** `message`, `handle`, `chat`, `chat_handle_join`, `chat_message_join`
- **Fields of interest:** text, date, is_from_me, handle_id, cache_has_attachments, associated_message_type

### Mail.app
- **Database:** `~/Library/Mail/V*/MailData/Envelope Index` (SQLite)
- **Requires:** Full Disk Access granted to Terminal.app
- **Key tables:** `messages`, `addresses`, `mailboxes`, `subjects`
- **Fields of interest:** sender, subject, date_received, date_sent, mailbox_id, read

## Key Features (Planned)

### Phase 1: Data Access
- [ ] Connect to and read iMessage chat.db
- [ ] Connect to and read Mail.app Envelope Index
- [ ] Handle macOS permissions (detect and guide user through Full Disk Access)
- [ ] Parse Apple's Core Data timestamp format (seconds since 2001-01-01)

### Phase 2: Analysis
- [ ] Message volume over time (daily, weekly, monthly)
- [ ] Top contacts by message count (sent and received)
- [ ] Response time analysis per contact
- [ ] Busiest hours/days of the week
- [ ] Group chat vs. 1:1 breakdown (iMessage)
- [ ] Email volume by mailbox/folder
- [ ] Unread email trends

### Phase 3: Visualization
- [ ] Terminal-based tables and summaries (rich)
- [ ] Time-series charts (matplotlib or plotly)
- [ ] Export to HTML report
- [ ] Optional: interactive TUI dashboard (textual)

## Dependencies

- **sqlite3** — stdlib, for reading databases
- **click** — CLI framework
- **rich** — terminal formatting, tables, progress bars
- **matplotlib** or **plotly** — charting
- **pandas** — data manipulation and time-series

## Development

```bash
# Setup
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run
python -m bubbles --help
bubbles imessage summary
bubbles mail summary
bubbles trends --period weekly

# Test
pytest tests/
```

## macOS Permissions

Before running, grant Full Disk Access to your terminal app:

1. Open **System Settings** > **Privacy & Security** > **Full Disk Access**
2. Enable your terminal app (Terminal.app, iTerm2, etc.)
3. Restart the terminal

Without this, reads to `chat.db` and `Envelope Index` will fail with a permission error.

## Notes

- All data stays local — nothing is sent to any server
- Databases are opened read-only (`?mode=ro`) to prevent any accidental writes
- Apple's timestamps use a different epoch (2001-01-01 00:00:00 UTC); convert with: `datetime(2001, 1, 1) + timedelta(seconds=timestamp)`
- The Mail.app database schema can vary between macOS versions; the `V*` in the path refers to the version directory
