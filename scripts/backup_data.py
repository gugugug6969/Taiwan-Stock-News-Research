"""Create timestamped checksummed archive; optionally copy via rclone."""
from __future__ import annotations

import hashlib
import os
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BACKUPS = DATA / "backups"
RCLONE_CONFIG = ROOT / ".secrets" / "rclone.conf"
INCLUDE_DIRS = ("raw", "source_responses", "state", "logs", "sentiment")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_archive(archive: Path) -> tuple[bool, str]:
    """Verify ZIP integrity and every archived file against its SHA-256 manifest."""
    try:
        with zipfile.ZipFile(archive, "r") as zf:
            bad_member = zf.testzip()
            if bad_member:
                return False, f"Corrupt ZIP member: {bad_member}"
            manifest_name = "BACKUP_MANIFEST_SHA256.txt"
            if manifest_name not in zf.namelist():
                return False, "Missing SHA-256 manifest"
            manifest_text = zf.read(manifest_name).decode("utf-8")
            expected = {}
            for line in manifest_text.splitlines():
                if not line.strip():
                    continue
                digest, name = line.split("  ", 1)
                expected[name] = digest
            actual_names = set(zf.namelist()) - {manifest_name}
            if actual_names != set(expected):
                return False, "Manifest file list does not match ZIP contents"
            for name, digest in expected.items():
                actual = hashlib.sha256(zf.read(name)).hexdigest()
                if actual != digest:
                    return False, f"SHA-256 mismatch: {name}"
        return True, f"Verified {len(expected)} files"
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, ValueError) as exc:
        return False, f"Backup verification failed: {exc}"


def main() -> None:
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = BACKUPS / f"research_data_{stamp}.zip"
    manifest = []
    files_to_backup = []
    for folder in INCLUDE_DIRS:
        source = DATA / folder
        if source.exists():
            files_to_backup.extend(path for path in sorted(source.rglob("*")) if path.is_file())

    if not files_to_backup:
        raise RuntimeError(
            "No research data files found in data/raw, data/source_responses, "
            "data/state, or data/logs. Refusing to create an empty backup."
        )

    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files_to_backup:
            arcname = path.relative_to(ROOT).as_posix()
            zf.write(path, arcname)
            manifest.append(f"{sha256(path)}  {arcname}")
        zf.writestr(
            "BACKUP_MANIFEST_SHA256.txt",
            "\n".join(manifest) + ("\n" if manifest else ""),
        )

    print(f"Created: {archive}")
    print(f"Size: {archive.stat().st_size:,} bytes")
    print(f"Files included: {len(manifest)}")
    valid, message = verify_archive(archive)
    print(message)
    if not valid:
        raise RuntimeError("Backup archive failed verification; upload cancelled.")

    remote = os.getenv("GDRIVE_REMOTE", "gdrive:").strip()
    if remote:
        destination = f"{remote.rstrip('/')}/Taiwan-Stock-News-Research/backups"
        subprocess.run(
            ["rclone", "--config", str(RCLONE_CONFIG), "copy", str(archive), destination, "--progress"],
            check=True,
        )
        print(f"Uploaded to Google Drive: {destination}")
    else:
        print("GDRIVE_REMOTE is not set; archive remains local. No upload was attempted.")


if __name__ == "__main__":
    main()
