#!/usr/bin/env python3
"""broker-optout-ledger: track data-broker deletion requests without sending anything.

Data-broker opt-out tools that email brokers on your behalf are trending, but
sending is the risky part: wrong address, wrong law, an ID copy attached.
This tool does the opposite half of the job, entirely offline:

  1. `letters`  — generate one deletion-request letter per broker from your CSV
                  (jurisdiction template, your name/city only; never asks for
                  ID, date of birth, or street address),
  2. `status`   — a ledger view: who was sent when, the response deadline,
                  and who is OVERDUE (exit 1, so cron/CI can nag you),
  3. `init`     — write a starter CSV.

You send the letters yourself, from your own mailbox, after reading them.
Nothing here opens a network connection. Deadline defaults are starting
points, not legal advice — verify your jurisdiction's current rules.

Stdlib only. Exit codes: 0 ok, 1 overdue found (status), 2 usage/input error.
"""

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

# Default response windows in days. Starting points only; override per broker
# with a `deadline_days` column. Verify current law before relying on these.
DEADLINES = {
    "ccpa": 45,       # California CCPA/CPRA: 45 days
    "gdpr": 30,       # EU GDPR: one month
    "uk-gdpr": 30,    # UK GDPR: one month
    "pipeda": 30,     # Canada PIPEDA: 30 days
    "lgpd": 15,       # Brazil LGPD simplified access: 15 days
    "generic": 30,
}
LAW_NAMES = {
    "ccpa": "the California Consumer Privacy Act (CCPA/CPRA)",
    "gdpr": "the EU General Data Protection Regulation (GDPR)",
    "uk-gdpr": "the UK General Data Protection Regulation (UK GDPR)",
    "pipeda": "Canada's Personal Information Protection and Electronic Documents Act (PIPEDA)",
    "lgpd": "Brazil's Lei Geral de Proteção de Dados (LGPD)",
    "generic": "applicable data-protection law",
}
REQUIRED_COLUMNS = {"broker", "contact", "jurisdiction", "sent_date", "status"}
DONE_STATUSES = {"confirmed", "deleted", "closed"}


def load_rows(csv_path: Path) -> list[dict]:
    try:
        text = csv_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read {csv_path}: {exc}") from exc
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset({c.strip() for c in reader.fieldnames}):
        raise ValueError(f"CSV must have columns: {', '.join(sorted(REQUIRED_COLUMNS))}")
    rows = []
    for raw in reader:
        row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        if not row.get("broker"):
            continue
        row["jurisdiction"] = row["jurisdiction"].lower() or "generic"
        if row["jurisdiction"] not in DEADLINES:
            raise ValueError(f"unknown jurisdiction '{row['jurisdiction']}' for broker {row['broker']}; "
                             f"use one of: {', '.join(sorted(DEADLINES))}")
        rows.append(row)
    return rows


def deadline_days(row: dict) -> int:
    override = row.get("deadline_days", "")
    if override:
        try:
            days = int(override)
        except ValueError:
            raise ValueError(f"deadline_days '{override}' for {row['broker']} is not a number")
        if days <= 0:
            raise ValueError(f"deadline_days for {row['broker']} must be positive")
        return days
    return DEADLINES[row["jurisdiction"]]


def due_date(row: dict) -> date | None:
    if not row.get("sent_date"):
        return None
    try:
        sent = date.fromisoformat(row["sent_date"])
    except ValueError:
        raise ValueError(f"sent_date '{row['sent_date']}' for {row['broker']} is not YYYY-MM-DD")
    return sent + timedelta(days=deadline_days(row))


def row_state(row: dict, today: date) -> str:
    status = (row.get("status") or "not_sent").lower()
    if status in DONE_STATUSES:
        return "DONE"
    due = due_date(row)
    if due is None:
        return "NOT SENT"
    return "OVERDUE" if today > due else "WAITING"


def letter_text(row: dict, name: str, city: str) -> str:
    law = LAW_NAMES[row["jurisdiction"]]
    place = f" of {city}" if city else ""
    return (
        f"To: {row['contact']}\n"
        f"Subject: Request to delete my personal data — {name}\n\n"
        f"Hello {row['broker']} team,\n\n"
        f"I am {name}{place}. Under {law}, I request that you delete the personal "
        f"data you hold about me and stop selling or sharing it.\n\n"
        f"Please confirm deletion in writing. I will not provide a copy of a "
        f"government ID, my date of birth, or my street address; the name and "
        f"email address on this message are sufficient to locate the record.\n\n"
        f"Thank you,\n{name}\n"
    )


def cmd_letters(args) -> int:
    rows = load_rows(Path(args.csv))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for row in rows:
        if (row.get("status") or "").lower() in DONE_STATUSES:
            continue
        fname = "".join(c if c.isalnum() else "-" for c in row["broker"].lower()).strip("-") + ".txt"
        (out_dir / fname).write_text(letter_text(row, args.name, args.city), encoding="utf-8")
        written.append(fname)
    print(f"Wrote {len(written)} letter(s) to {out_dir}/ — read each one before sending it yourself.")
    for f in written:
        print(f"  {f}")
    return 0


def cmd_status(args) -> int:
    rows = load_rows(Path(args.csv))
    today = date.fromisoformat(args.today) if args.today else date.today()
    print(f"broker-optout-ledger — status as of {today.isoformat()}")
    print(f"{'broker':<24} {'jurisdiction':<12} {'sent':<12} {'due':<12} state")
    overdue = 0
    for row in rows:
        state = row_state(row, today)
        overdue += state == "OVERDUE"
        due = due_date(row)
        print(f"{row['broker']:<24} {row['jurisdiction']:<12} {(row.get('sent_date') or '-'):<12} "
              f"{(due.isoformat() if due else '-'):<12} {state}")
    print(f"\n{len(rows)} broker(s), {overdue} overdue.")
    return 1 if overdue else 0


def cmd_init(args) -> int:
    target = Path(args.csv)
    if target.exists():
        print(f"error: {target} already exists; not overwriting", file=sys.stderr)
        return 2
    target.write_text(
        "broker,contact,jurisdiction,sent_date,status\n"
        "Example Broker,privacy@example.com,ccpa,,not_sent\n",
        encoding="utf-8",
    )
    print(f"Wrote starter CSV to {target}. Add your brokers, then run: letters")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Offline ledger for data-broker deletion requests. Sends nothing.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("letters", help="generate one deletion-request letter per broker")
    p.add_argument("--csv", default="brokers.csv")
    p.add_argument("--out", default="letters")
    p.add_argument("--name", required=True, help="your name, as it appears in broker records")
    p.add_argument("--city", default="", help="optional city (never street address)")
    p.set_defaults(fn=cmd_letters)
    p = sub.add_parser("status", help="show deadlines; exit 1 if anything is overdue")
    p.add_argument("--csv", default="brokers.csv")
    p.add_argument("--today", default="", help="override today (YYYY-MM-DD), for reproducible checks")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("init", help="write a starter brokers.csv")
    p.add_argument("--csv", default="brokers.csv")
    p.set_defaults(fn=cmd_init)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
