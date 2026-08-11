#!/usr/bin/env python3
"""
ticket_tracker.py — A small CLI ticketing system modeled on the kind of
workflow a data center network technician actually uses day to day:
rack space requests, power/cooling requests, cabling tickets, and
link/device troubleshooting tickets.

This isn't trying to replace a real ticketing platform (Jira, ServiceNow,
etc.) — it's a small, self-contained tool that demonstrates the workflow:
create, assign, update status, add notes, and track SLA-relevant
timestamps, backed by SQLite so data persists between runs.

Usage:
    python3 ticket_tracker.py create --type cabling --title "Run new patch cable Rack B14 Port 12" --priority high
    python3 ticket_tracker.py list
    python3 ticket_tracker.py list --status open
    python3 ticket_tracker.py show 1
    python3 ticket_tracker.py update 1 --status in_progress --note "Confirmed patch panel port, pulling cable now"
    python3 ticket_tracker.py close 1 --note "Cable run complete, link up, verified with port_check.py"
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "tickets.db"

TICKET_TYPES = ["rack_space", "power_cooling", "cabling", "troubleshooting", "hardware_install", "other"]
PRIORITIES = ["low", "medium", "high", "urgent"]
STATUSES = ["open", "in_progress", "blocked", "closed"]

SLA_HOURS = {
    "urgent": 2,
    "high": 8,
    "medium": 24,
    "low": 72,
}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            type TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            location TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            closed_at TEXT,
            sla_due_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            note TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (ticket_id) REFERENCES tickets (id)
        )
    """)
    conn.commit()
    conn.close()


def sla_due(priority, created_at):
    from datetime import timedelta
    hours = SLA_HOURS.get(priority, 24)
    created = datetime.fromisoformat(created_at)
    return (created + timedelta(hours=hours)).isoformat(timespec="seconds")


def cmd_create(args):
    if args.type not in TICKET_TYPES:
        print(f"Invalid type. Choose from: {', '.join(TICKET_TYPES)}")
        sys.exit(1)
    if args.priority not in PRIORITIES:
        print(f"Invalid priority. Choose from: {', '.join(PRIORITIES)}")
        sys.exit(1)

    now = datetime.now().isoformat(timespec="seconds")
    due = sla_due(args.priority, now)

    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO tickets (title, type, priority, status, location, created_at, updated_at, sla_due_at) "
        "VALUES (?, ?, ?, 'open', ?, ?, ?, ?)",
        (args.title, args.type, args.priority, args.location, now, now, due),
    )
    ticket_id = cur.lastrowid
    if args.note:
        conn.execute(
            "INSERT INTO notes (ticket_id, note, created_at) VALUES (?, ?, ?)",
            (ticket_id, args.note, now),
        )
    conn.commit()
    conn.close()
    print(f"Created ticket #{ticket_id}: {args.title}")
    print(f"  Type: {args.type} | Priority: {args.priority} | SLA due: {due}")


def cmd_list(args):
    conn = get_conn()
    query = "SELECT * FROM tickets"
    params = []
    if args.status:
        query += " WHERE status = ?"
        params.append(args.status)
    query += " ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, created_at"

    rows = conn.execute(query, params).fetchall()
    conn.close()

    if not rows:
        print("No tickets found.")
        return

    print(f"{'ID':<4} {'STATUS':<12} {'PRIORITY':<9} {'TYPE':<16} {'TITLE'}")
    print("-" * 90)
    for row in rows:
        print(f"{row['id']:<4} {row['status']:<12} {row['priority']:<9} {row['type']:<16} {row['title']}")


def cmd_show(args):
    conn = get_conn()
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (args.id,)).fetchone()
    if not ticket:
        print(f"Ticket #{args.id} not found.")
        sys.exit(1)

    notes = conn.execute("SELECT * FROM notes WHERE ticket_id = ? ORDER BY created_at", (args.id,)).fetchall()
    conn.close()

    print(f"Ticket #{ticket['id']}: {ticket['title']}")
    print("=" * 60)
    print(f"Type:      {ticket['type']}")
    print(f"Priority:  {ticket['priority']}")
    print(f"Status:    {ticket['status']}")
    print(f"Location:  {ticket['location'] or 'n/a'}")
    print(f"Created:   {ticket['created_at']}")
    print(f"Updated:   {ticket['updated_at']}")
    print(f"SLA due:   {ticket['sla_due_at']}")
    if ticket["closed_at"]:
        print(f"Closed:    {ticket['closed_at']}")
    print("\nNotes:")
    if notes:
        for n in notes:
            print(f"  [{n['created_at']}] {n['note']}")
    else:
        print("  (none)")


def cmd_update(args):
    conn = get_conn()
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (args.id,)).fetchone()
    if not ticket:
        print(f"Ticket #{args.id} not found.")
        sys.exit(1)

    now = datetime.now().isoformat(timespec="seconds")
    new_status = args.status if args.status else ticket["status"]
    if args.status and args.status not in STATUSES:
        print(f"Invalid status. Choose from: {', '.join(STATUSES)}")
        sys.exit(1)

    conn.execute("UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?", (new_status, now, args.id))
    if args.note:
        conn.execute("INSERT INTO notes (ticket_id, note, created_at) VALUES (?, ?, ?)", (args.id, args.note, now))
    conn.commit()
    conn.close()
    print(f"Ticket #{args.id} updated. Status: {new_status}")


def cmd_close(args):
    conn = get_conn()
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (args.id,)).fetchone()
    if not ticket:
        print(f"Ticket #{args.id} not found.")
        sys.exit(1)

    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE tickets SET status = 'closed', updated_at = ?, closed_at = ? WHERE id = ?", (now, now, args.id))
    if args.note:
        conn.execute("INSERT INTO notes (ticket_id, note, created_at) VALUES (?, ?, ?)", (args.id, args.note, now))
    conn.commit()
    conn.close()
    print(f"Ticket #{args.id} closed.")


def main():
    init_db()
    parser = argparse.ArgumentParser(description="Data center ticket tracker (CLI)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser("create", help="Create a new ticket")
    p_create.add_argument("--title", required=True)
    p_create.add_argument("--type", required=True, help=f"One of: {', '.join(TICKET_TYPES)}")
    p_create.add_argument("--priority", default="medium", help=f"One of: {', '.join(PRIORITIES)}")
    p_create.add_argument("--location", help="e.g. 'Row 3, Rack 12'")
    p_create.add_argument("--note", help="Initial note")
    p_create.set_defaults(func=cmd_create)

    p_list = sub.add_parser("list", help="List tickets")
    p_list.add_argument("--status", help=f"Filter by status: {', '.join(STATUSES)}")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show ticket detail")
    p_show.add_argument("id", type=int)
    p_show.set_defaults(func=cmd_show)

    p_update = sub.add_parser("update", help="Update a ticket")
    p_update.add_argument("id", type=int)
    p_update.add_argument("--status", help=f"One of: {', '.join(STATUSES)}")
    p_update.add_argument("--note", help="Add a note")
    p_update.set_defaults(func=cmd_update)

    p_close = sub.add_parser("close", help="Close a ticket")
    p_close.add_argument("id", type=int)
    p_close.add_argument("--note", help="Closing note")
    p_close.set_defaults(func=cmd_close)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
