"""Unit tests for linux_first_boot.recorder and cli."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from linux_first_boot.cli import main
from linux_first_boot.recorder import record_first_boot


class RecorderAndCliTests(unittest.TestCase):
    def test_record_first_boot_idempotent_unless_forced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "nested" / "first-boot.json"
            t1 = datetime(2025, 2, 1, 12, 0, 0, tzinfo=timezone.utc)
            created, path, ts = record_first_boot(marker_path=marker, now=t1)
            self.assertTrue(created)
            self.assertEqual(path, marker)
            self.assertEqual(ts, t1)

            # Second call without force preserves original timestamp
            t2 = datetime(2026, 2, 1, 12, 0, 0, tzinfo=timezone.utc)
            created2, _, ts2 = record_first_boot(marker_path=marker, now=t2)
            self.assertFalse(created2)
            self.assertEqual(ts2, t1)

            # With force=True it overwrites
            created3, _, ts3 = record_first_boot(marker_path=marker, force=True, now=t2)
            self.assertTrue(created3)
            self.assertEqual(ts3, t2)

    def test_cli_record_and_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "first-boot.json"
            buf = StringIO()
            with patch("sys.stdout", buf):
                rc = main(["--record", "--marker-file", str(marker), "--json"])
            self.assertEqual(rc, 0)
            rec_payload = json.loads(buf.getvalue())
            self.assertEqual(rec_payload["status"], "recorded")

            buf2 = StringIO()
            with patch("sys.stdout", buf2):
                rc2 = main(["--marker-file", str(marker), "--all", "--json"])
            self.assertEqual(rc2, 0)
            rep_payload = json.loads(buf2.getvalue())
            self.assertEqual(rep_payload["primary_source"]["source"], "marker_file")
            self.assertGreaterEqual(len(rep_payload["candidates"]), 1)


if __name__ == "__main__":
    unittest.main()
