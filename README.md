# Data Center Ticket Tracker (CLI)

A small command-line ticketing tool modeled on the workflow a data center
network technician actually runs day to day: rack space requests, power/
cooling requests, cabling tickets, and link/device troubleshooting —
each with priority, status, location, notes, and an SLA due time
calculated from priority.

Built with Python's standard library and SQLite — no server, no
external dependencies, works anywhere Python 3 runs.

## Why this exists

The job involves managing work and priorities through a ticketing
system daily. This isn't meant to replace a real platform like Jira or
ServiceNow — it's a working demonstration that I understand the
underlying workflow: intake, prioritize, work, document, close, with an
SLA clock attached to each ticket type.

## Ticket Types

- `rack_space` — requesting rack space, power, or cooling for new gear
- `power_cooling` — power/cooling capacity requests
- `cabling` — patch cable runs, patch panel work
- `troubleshooting` — link down, device unreachable, intermittent issues
- `hardware_install` — racking/stacking new equipment
- `other`

## Priority → SLA mapping

| Priority | SLA |
|---|---|
| urgent | 2 hours |
| high | 8 hours |
| medium | 24 hours |
| low | 72 hours |

## Usage

```bash
# Create a ticket
python3 ticket_tracker.py create \
  --type cabling \
  --title "Run new patch cable Rack B14 Port 12" \
  --priority high \
  --location "Row 3, Rack B14" \
  --note "Customer reports port down"

# List all tickets (sorted by priority, then age)
python3 ticket_tracker.py list

# List only open tickets
python3 ticket_tracker.py list --status open

# View full detail + note history for a ticket
python3 ticket_tracker.py show 1

# Update status and add a progress note
python3 ticket_tracker.py update 1 --status in_progress --note "Confirmed patch panel port, pulling cable now"

# Close a ticket with a resolution note
python3 ticket_tracker.py close 1 --note "Cable run complete, link up, verified with port_check.py"
```

## Example ticket queue

```
ID   STATUS       PRIORITY  TYPE             TITLE
------------------------------------------------------------------------------------------
1    open         urgent    troubleshooting  Link down — Row 3, Rack 12, Port 24
2    in_progress  high      cabling          Run new patch cable Rack B14 Port 12
3    open         medium    rack_space       Request 4U space for new customer rack
4    closed       low       hardware_install Rack and stack replacement PDU
```

## Data storage

Tickets are stored in a local SQLite database (`tickets.db`), created
automatically on first run. It's excluded from version control via
`.gitignore` — the tool itself is the deliverable, not sample data.

## Requirements

- Python 3.6+ (uses only the standard library: `sqlite3`, `argparse`)

## Possible extensions

- REST API wrapper (Flask/FastAPI) so it could integrate with the
  network scripts in [Network Troubleshooting Toolkit](../01-network-troubleshooting-toolkit)
  — e.g., auto-attach a `port_check.py` result to a troubleshooting ticket
- Web UI for a kanban-style view
- Auto-flag tickets that have breached SLA when running `list`
