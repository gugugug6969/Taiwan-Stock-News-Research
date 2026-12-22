"""Run the complete historical collection pipeline with checkpoints and backups.

Google News RSS is a discovery index, not a guaranteed complete archive.
Trading Economics is attempted only when TE_API_KEY is configured and passes
a one-day entitlement smoke test. No credentials are printed.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(command: list[str]) -> None:
    print("\n>>> " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-12-22",
                        help="Last date currently available; extend later as new days pass.")
    parser.add_argument("--news-pause", type=float, default=1.5)
    parser.add_argument("--calendar-pause", type=float, default=1.5)
    parser.add_argument("--news-backup-every", type=int, default=24)
    parser.add_argument("--calendar-backup-every", type=int, default=12)
    args = parser.parse_args()

    if not os.getenv("GDRIVE_REMOTE"):
        print("[NOTICE] GDRIVE_REMOTE is not set: periodic backups will be local only.", flush=True)
    else:
        print("[NOTICE] Google Drive backup destination is configured; backup script will use rclone copy.", flush=True)

    # Historical news: 6 configured queries, resumable by query/date-window.
    run([
        sys.executable, "historical_news_run.py",
        "--start", args.start, "--end", args.end,
        "--window-days", "7", "--pause", str(args.news_pause),
        "--backup-every", str(args.news_backup_every),
    ])

    # Calendar: do not hammer the endpoint with an invalid key or missing entitlement.
    if not os.getenv("TE_API_KEY"):
        print("[SKIP] TE_API_KEY is not configured; calendar collection was not started.", flush=True)
    else:
        print("[CHECK] Testing Trading Economics access with a one-day request.", flush=True)
        from calendar_tradingeconomics import fetch_calendar
        from datetime import date
        probe_day = args.start
        rows, raw = fetch_calendar("united states", probe_day, probe_day)
        probe_dir = ROOT / "data" / "source_responses" / "economic_calendar" / "access_probe"
        probe_dir.mkdir(parents=True, exist_ok=True)
        (probe_dir / f"{probe_day}.json").write_bytes(raw)
        print(f"[OK] API access probe passed; returned {len(rows)} events.", flush=True)
        run([
            sys.executable, "economic_calendar_run.py",
            "--start", args.start, "--end", args.end,
            "--countries", "united states", "taiwan",
            "--pause", str(args.calendar_pause),
            "--backup-every", str(args.calendar_backup_every),
        ])

    # Always make a final verified local backup; Drive upload only if configured.
    run([sys.executable, "scripts/backup_data.py"])
    print("\n[COMPLETE] Collection pipeline finished. Check data/logs and checkpoint JSON files for failed windows.", flush=True)


if __name__ == "__main__":
    main()
