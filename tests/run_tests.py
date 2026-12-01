#!/usr/bin/env python3
"""Stdlib test runner: python3 tests/run_tests.py (exit 0 = all pass)."""
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import broker_optout_ledger as bol

FAILURES = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILURES.append(name)

def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(ROOT / "broker_optout_ledger.py"), *args],
                          capture_output=True, text=True, cwd=cwd)

# deadline math, incl. month boundary
row = {"broker": "X", "jurisdiction": "ccpa", "sent_date": "2026-10-01", "status": "sent"}
check("ccpa 45d due 2026-11-15", bol.due_date(row) == date(2026, 11, 15))
row = {"broker": "X", "jurisdiction": "lgpd", "sent_date": "2026-12-20", "status": "sent"}
check("lgpd crosses year", bol.due_date(row) == date(2027, 1, 4))
row = {"broker": "X", "jurisdiction": "gdpr", "sent_date": "", "status": "not_sent"}
check("no sent date -> no due", bol.due_date(row) is None)
check("state not sent", bol.row_state(row, date(2026, 12, 1)) == "NOT SENT")
row = {"broker": "X", "jurisdiction": "ccpa", "sent_date": "2026-10-01", "status": "sent"}
check("overdue after due", bol.row_state(row, date(2026, 12, 1)) == "OVERDUE")
check("waiting on due date", bol.row_state(row, date(2026, 11, 15)) == "WAITING")
row["status"] = "confirmed"
check("confirmed is done even if late", bol.row_state(row, date(2026, 12, 1)) == "DONE")
row = {"broker": "X", "jurisdiction": "ccpa", "sent_date": "2026-10-01", "status": "sent", "deadline_days": "10"}
check("override days", bol.due_date(row) == date(2026, 10, 11))

# letters: right law, no ID request, done brokers skipped
text = bol.letter_text({"broker": "Acme", "contact": "p@a.example", "jurisdiction": "gdpr"}, "Jane Doe", "Berlin")
check("letter names GDPR", "General Data Protection Regulation" in text)
check("letter refuses ID", "will not provide a copy of a government ID" in text)
check("letter has name+city", "Jane Doe" in text and "Berlin" in text)

# CLI status on example: Acme overdue at 2026-12-01 -> exit 1
r = run_cli("status", "--csv", str(ROOT / "examples" / "brokers.csv"), "--today", "2026-12-01")
check("status exit 1 when overdue", r.returncode == 1)
check("status shows OVERDUE", "OVERDUE" in r.stdout)
check("status shows DONE", "DONE" in r.stdout)
r = run_cli("status", "--csv", str(ROOT / "examples" / "brokers.csv"), "--today", "2026-10-02")
check("status exit 0 when none overdue", r.returncode == 0)

# CLI letters writes 3 (confirmed skipped)
with tempfile.TemporaryDirectory() as td:
    r = run_cli("letters", "--csv", str(ROOT / "examples" / "brokers.csv"),
                "--out", td, "--name", "Jane Doe", "--city", "Berlin")
    files = sorted(p.name for p in Path(td).glob("*.txt"))
    check("letters exit 0", r.returncode == 0)
    check("letters count 3", len(files) == 3)
    check("confirmed skipped", "maplemetrics.txt" not in files)

# input errors -> exit 2
r = run_cli("status", "--csv", "/nonexistent/brokers.csv")
check("missing csv exit 2", r.returncode == 2)
with tempfile.TemporaryDirectory() as td:
    bad = Path(td) / "bad.csv"
    bad.write_text("broker,contact\nX,x@example.com\n")
    r = run_cli("status", "--csv", str(bad))
    check("bad columns exit 2", r.returncode == 2)
    bad.write_text("broker,contact,jurisdiction,sent_date,status\nX,x@example.com,mars,2026-01-01,sent\n")
    r = run_cli("status", "--csv", str(bad))
    check("bad jurisdiction exit 2", r.returncode == 2)
    r = run_cli("init", "--csv", str(Path(td) / "new.csv"))
    check("init exit 0", r.returncode == 0)
    r = run_cli("init", "--csv", str(Path(td) / "new.csv"))
    check("init refuses overwrite exit 2", r.returncode == 2)

print(f"\n{len(FAILURES)} failure(s)" if FAILURES else "\nall tests passed")
raise SystemExit(1 if FAILURES else 0)
