"""Safely verify and restore a research backup into a separate destination.

Never extracts into the repository data directory by default. The destination
must be new or empty; archive paths are checked before extraction.
"""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path, PurePosixPath

try:
    from scripts.backup_data import verify_archive
except ModuleNotFoundError:  # supports direct execution: python scripts/verify_restore.py
    from backup_data import verify_archive


def verify_and_restore(archive: Path, destination: Path) -> tuple[bool, str]:
    valid, message = verify_archive(archive)
    if not valid:
        return False, message

    destination = destination.resolve()
    if destination.exists() and any(destination.iterdir()):
        return False, "Restore destination must be empty; no files were changed."

    try:
        with zipfile.ZipFile(archive, "r") as zf:
            members = zf.namelist()
            for name in members:
                if name == "BACKUP_MANIFEST_SHA256.txt":
                    continue
                member = PurePosixPath(name)
                if member.is_absolute() or ".." in member.parts:
                    return False, f"Unsafe archive path rejected: {name}"
                if not member.parts or member.parts[0] != "data":
                    return False, f"Unexpected archive root rejected: {name}"
            destination.mkdir(parents=True, exist_ok=True)
            for name in members:
                if name == "BACKUP_MANIFEST_SHA256.txt":
                    continue
                target = (destination / name).resolve()
                if destination != target and destination not in target.parents:
                    return False, f"Archive path escapes destination: {name}"
            zf.extractall(destination, members=[n for n in members if n != "BACKUP_MANIFEST_SHA256.txt"])
        return True, f"{message}; restored to {destination}"
    except (OSError, zipfile.BadZipFile) as exc:
        return False, f"Restore failed: {exc}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--destination", type=Path, required=True,
                        help="A new or empty folder, preferably under /tmp for a test restore.")
    args = parser.parse_args()
    ok, result = verify_and_restore(args.archive, args.destination)
    print(result)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
