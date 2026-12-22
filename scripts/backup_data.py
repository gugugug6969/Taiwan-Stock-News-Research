"""Create a timestamped, checksummed archive of research data and optionally copy it to Google Drive via rclone."""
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
INCLUDE_DIRS = ("raw", "state", "logs")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = BACKUPS / f"research_data_{stamp}.zip"
    manifest = []

    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for folder in INCLUDE_DIRS:
            source = DATA / folder
            if not source.exists():
                continue
            for path in sorted(source.rglob("*")):
                if path.is_file():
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

    remote = os.getenv("GDRIVE_REMOTE", "").strip()
    if remote:
        destination = f"{remote.rstrip('/')}/Taiwan-Stock-News-Research/backups"
        subprocess.run(
            ["rclone", "--config", str(RCLONE_CONFIG), "copy", str(archive), destination, "--progress"],
            check=True,
        )
        print(f"Uploaded to Google Drive: {destination}")
    else:
        print("GDRIVE_REMOTE is not set; archive remains in data/backups for manual download.")


if __name__ == "__main__":
    main()
