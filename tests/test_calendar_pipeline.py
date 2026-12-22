import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from calendar_tradingeconomics import fetch_calendar
from economic_calendar_run import month_ranges, write_partition
from scripts.backup_data import verify_archive


class FakeResponse:
    content = b'[{"CalendarId":123,"Country":"United States","Event":"CPI","Actual":"3.1"}]'

    def raise_for_status(self):
        pass

    def json(self):
        return json.loads(self.content)


class TestCalendarPipeline(unittest.TestCase):
    def test_month_ranges_across_year_boundary(self):
        self.assertEqual(list(month_ranges("2023-12-20", "2024-02-02")), [
            ("2023-12-20", "2023-12-31"),
            ("2024-01-01", "2024-01-31"),
            ("2024-02-01", "2024-02-02"),
        ])

    @patch("calendar_tradingeconomics.requests.get", return_value=FakeResponse())
    def test_calendar_returns_rows_and_exact_raw_json(self, mocked_get):
        rows, raw = fetch_calendar("united states", "2023-01-01", "2023-01-31", api_key="test-key")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Event"], "CPI")
        self.assertEqual(rows[0]["vintage_status"], "historical_response_pit_not_verified")
        self.assertEqual(raw, FakeResponse.content)
        self.assertEqual(mocked_get.call_args.kwargs["params"]["c"], "test-key")

    def test_calendar_requires_key_without_network(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(RuntimeError):
                fetch_calendar("taiwan", "2023-01-01", "2023-01-31")

    def test_partition_replacement_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "us" / "2023-01.csv"
            write_partition(path, [{"Event": "CPI", "Actual": "3.1"}])
            first = path.read_bytes()
            write_partition(path, [{"Event": "CPI", "Actual": "3.1"}])
            self.assertEqual(path.read_bytes(), first)
            self.assertFalse(path.with_suffix(".csv.tmp").exists())

    def test_backup_manifest_verification_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "backup.zip"
            payload = b"research-data"
            digest = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("data/raw/sample.csv", payload)
                zf.writestr("BACKUP_MANIFEST_SHA256.txt", f"{digest}  data/raw/sample.csv\n")
            self.assertEqual(verify_archive(archive), (True, "Verified 1 files"))

            tampered = Path(tmp) / "tampered.zip"
            with zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("data/raw/sample.csv", b"changed")
                zf.writestr("BACKUP_MANIFEST_SHA256.txt", f"{digest}  data/raw/sample.csv\n")
            ok, message = verify_archive(tampered)
            self.assertFalse(ok)
            self.assertIn("SHA-256 mismatch", message)


    def test_restore_extracts_only_to_empty_destination(self):
        from scripts.verify_restore import verify_and_restore
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "backup.zip"
            payload = b"restore-me"
            digest = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("data/raw/sample.csv", payload)
                zf.writestr("BACKUP_MANIFEST_SHA256.txt", f"{digest}  data/raw/sample.csv\\n")
            destination = root / "restore"
            ok, message = verify_and_restore(archive, destination)
            self.assertTrue(ok, message)
            self.assertEqual((destination / "data/raw/sample.csv").read_bytes(), payload)

            blocked = root / "not-empty"
            blocked.mkdir()
            (blocked / "keep.txt").write_text("keep")
            ok, message = verify_and_restore(archive, blocked)
            self.assertFalse(ok)
            self.assertTrue((blocked / "keep.txt").exists())

    def test_restore_rejects_path_traversal(self):
        from scripts.verify_restore import verify_and_restore
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "unsafe.zip"
            payload = b"bad"
            digest = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("../escape.txt", payload)
                zf.writestr("BACKUP_MANIFEST_SHA256.txt", f"{digest}  ../escape.txt\\n")
            ok, message = verify_and_restore(archive, root / "restore")
            self.assertFalse(ok)
            self.assertIn("Unsafe archive path", message)

    @patch("economic_calendar_run.time.sleep")
    @patch("economic_calendar_run.fetch_calendar", return_value=([{"Event": "CPI"}], b"[]"))
    def test_runner_checkpoint_prevents_refetch(self, mocked_fetch, _sleep):
        import sys
        import economic_calendar_run as runner
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(runner, "STATE_PATH", root / "state.json"), \\
                 patch.object(runner, "ERROR_PATH", root / "errors.csv"), \\
                 patch.object(runner, "RAW_DIR", root / "raw"), \\
                 patch.object(runner, "RESPONSE_DIR", root / "responses"), \\
                 patch.object(sys, "argv", ["economic_calendar_run.py", "--start", "2023-01-01",
                                            "--end", "2023-01-31", "--countries", "taiwan",
                                            "--pause", "0"]):
                runner.main()
                runner.main()
            self.assertEqual(mocked_fetch.call_count, 1)
            self.assertTrue((root / "responses/taiwan/2023-01-01_2023-01-31.json").exists())
            state = json.loads((root / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(len(state["completed"]), 1)


if __name__ == "__main__":
    unittest.main()
