# broker-optout-ledger

![broker-optout-ledger demo output](demo.png)

**The opt-out tools trending this week send deletion letters for you. This one never sends anything — it generates the letters, tracks the deadlines, and tells you who is overdue, in 0.053 seconds.** A stdlib-only Python CLI for people removing themselves from data brokers who want to read every letter before it leaves their own mailbox. Median demo run **0.0531 s** (7 runs, measured 2026-12-01). Fully offline: no network calls, no accounts, no ID copies.

## Why now

A script that sends opt-out and deletion requests to ~750 data brokers on your behalf (`gary23w/f-ck_data_brokers`, created 2026-11-26) hit 3,322 stars in five days and a 262-point Show HN. Sending is exactly where the risk sits — wrong law quoted, wrong address, an ID scan attached "to verify". The half nobody automated is the bookkeeping: who did I write to, when, under which law, and whose response deadline just passed? That is all this tool does.

## Quick start (30 seconds, zero setup)

```bash
git clone https://github.com/Mahgal/broker-optout-ledger.git
cd broker-optout-ledger
python3 broker_optout_ledger.py status --csv examples/brokers.csv --today 2026-12-01
python3 broker_optout_ledger.py init --csv brokers.csv          # your own list
python3 broker_optout_ledger.py letters --csv brokers.csv --name "Your Name" --city "Your City"
```

## Example output (real run, `demo.txt`)

```
broker-optout-ledger — status as of 2026-12-01
broker                   jurisdiction sent         due          state
Acme Data                ccpa         2026-10-01   2026-11-15   OVERDUE
EuroList                 gdpr         2026-11-20   2026-12-20   WAITING
MapleMetrics             pipeda       2026-11-01   2026-12-01   DONE
QuietBroker              generic      -            -            NOT SENT

4 broker(s), 1 overdue.
```

`status` exits **1** when anything is overdue, so a cron job or CI check can nag you. Exit **2** means bad input (missing columns, unknown jurisdiction, unparseable dates) — it fails loudly instead of guessing.

## How it works

Your CSV has five columns: `broker, contact, jurisdiction, sent_date, status`. Jurisdictions: `ccpa`, `gdpr`, `uk-gdpr`, `pipeda`, `lgpd`, `generic`. Default response windows (45/30/30/30/15/30 days) are starting points you can override per broker with a `deadline_days` column — they are bookkeeping defaults, **not legal advice**; verify your jurisdiction's current rules.

`letters` writes one plain-text deletion request per unfinished broker, quoting the matching law by name and stating up front that you will not provide a government ID copy, date of birth, or street address. You read each letter and send it yourself. Mark `status=confirmed` when a broker confirms deletion; confirmed brokers are skipped by `letters` and shown as DONE.

## Tests

```bash
python3 tests/run_tests.py   # 22 checks, stdlib only, exit 0 = pass
```

Covers deadline math across month/year boundaries, overdue boundaries (due date itself is still WAITING), letter contents, and every input-error path.

## License

MIT
