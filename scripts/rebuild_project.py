"""One-command environment setup and local validation; does not start data collection."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIRS = (
    "data/raw/us_news",
    "data/raw/tw_news",
    "data/raw/economic_calendar",
    "data/raw/006208",
    "data/source_responses/us_news",
    "data/source_responses/tw_news",
    "data/source_responses/economic_calendar",
    "data/state",
    "data/logs",
    "data/backups",
)


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    for relative in DATA_DIRS:
        (ROOT / relative).mkdir(parents=True, exist_ok=True)

    run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    run([sys.executable, "-m", "compileall", "-q", "."])
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])

    print("\nSetup and validation completed.")
    print("No crawler, historical download, calendar API, or Google Drive upload was started.")


if __name__ == "__main__":
    main()
