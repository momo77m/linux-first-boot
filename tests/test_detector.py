"""Unit tests for linux_first_boot.detector."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from linux_first_boot.detector import (
    check_installer_artifacts,
    check_machine_id,
    check_marker_file,
    check_package_manager_logs,
    check_root_filesystem_stat,
    detect_first_boot,
    get_current_boot_time,
)


class DetectorTests(unittest.TestCase):
    def test_check_marker_file_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "first-boot.json"
            marker.write_text(
                json.dumps({"first_boot_utc": "2024-01-15T08:30:00+00:00"}),
                encoding="utf-8",
            )
            res = check_marker_file(marker)
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.source, "marker_file")
            self.assertEqual(res.confidence, "high")
            self.assertEqual(res.timestamp, datetime(2024, 1, 15, 8, 30, 0, tzinfo=timezone.utc))

    def test_check_marker_file_missing_or_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope.json"
            self.assertIsNone(check_marker_file(missing))

            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertIsNone(check_marker_file(bad))

    def test_check_root_filesystem_stat_from_command(self) -> None:
        def fake_run(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                args=["stat", "-c", "%W", "/"],
                returncode=0,
                stdout="1700000000\n",
                stderr="",
            )

        res = check_root_filesystem_stat(run_cmd=fake_run)
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.source, "root_fs_birth")
        self.assertEqual(res.confidence, "high")
        self.assertEqual(res.timestamp, datetime.fromtimestamp(1700000000, tz=timezone.utc))

    def test_check_package_manager_logs_pacman_and_dpkg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pacman = Path(tmp) / "pacman.log"
            pacman.write_text(
                "[2023-05-10T14:20:05+0000] [PACMAN] Running 'pacman -Syu'\n",
                encoding="utf-8",
            )
            res = check_package_manager_logs(pacman_log=pacman, dpkg_log=Path(tmp) / "missing")
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.source, "pacman_log")
            self.assertEqual(res.timestamp, datetime(2023, 5, 10, 14, 20, 5, tzinfo=timezone.utc))

            dpkg = Path(tmp) / "dpkg.log"
            dpkg.write_text(
                "2023-06-01 09:00:01 startup archives unpack\n",
                encoding="utf-8",
            )
            res2 = check_package_manager_logs(pacman_log=Path(tmp) / "missing", dpkg_log=dpkg)
            self.assertIsNotNone(res2)
            assert res2 is not None
            self.assertEqual(res2.source, "dpkg_log")
            self.assertEqual(res2.timestamp, datetime(2023, 6, 1, 9, 0, 1, tzinfo=timezone.utc))

    def test_check_machine_id_and_installer_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mid = Path(tmp) / "machine-id"
            mid.write_text("abc123\n", encoding="utf-8")
            res = check_machine_id(mid)
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.source, "machine_id")

            installer_dir = Path(tmp) / "installer"
            installer_dir.mkdir()
            art = check_installer_artifacts(paths=[installer_dir])
            self.assertIsNotNone(art)
            assert art is not None
            self.assertEqual(art.confidence, "high")

    def test_get_current_boot_time(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            uptime = Path(tmp) / "uptime"
            uptime.write_text("3600.50 1200.00\n", encoding="utf-8")
            boot = get_current_boot_time(uptime)
            self.assertIsNotNone(boot)

    def test_detect_first_boot_prefers_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "first-boot.json"
            marker.write_text(
                json.dumps({"first_boot_utc": "2022-01-01T00:00:00+00:00"}),
                encoding="utf-8",
            )
            report = detect_first_boot(
                marker_path=marker,
                now=datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc),
            )
            self.assertIsNotNone(report.primary_source)
            assert report.primary_source is not None
            self.assertEqual(report.primary_source.source, "marker_file")
            self.assertEqual(report.age_days, 1461)


if __name__ == "__main__":
    unittest.main()
