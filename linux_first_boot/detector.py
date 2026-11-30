"""Detect when a Linux system was first started or installed."""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

from linux_first_boot.recorder import DEFAULT_MARKER_PATH


@dataclass(frozen=True)
class DetectionResult:
    """A single timestamp candidate discovered from a system source."""

    source: str
    timestamp: datetime
    detail: str
    confidence: str  # "high", "medium", "low"

    def to_dict(self) -> dict[str, str]:
        """Serialize the detection result to a JSON-safe dictionary."""
        return {
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "detail": self.detail,
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class FirstBootReport:
    """Summary report of the system's estimated first-boot date."""

    first_boot: Optional[datetime]
    primary_source: Optional[DetectionResult]
    candidates: list[DetectionResult]
    age_days: Optional[int]
    current_boot: Optional[datetime]

    def to_dict(self) -> dict[str, object]:
        """Serialize the report to a JSON-safe dictionary."""
        return {
            "first_boot": self.first_boot.isoformat() if self.first_boot else None,
            "age_days": self.age_days,
            "current_boot": self.current_boot.isoformat() if self.current_boot else None,
            "primary_source": self.primary_source.to_dict() if self.primary_source else None,
            "candidates": [c.to_dict() for c in self.candidates],
        }


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _from_epoch(epoch: float) -> Optional[datetime]:
    if epoch <= 0:
        return None
    return datetime.fromtimestamp(epoch, tz=timezone.utc)


def _stat_birth_or_ctime(path: Path) -> Optional[datetime]:
    """Return birth time (if supported) or earliest valid stat timestamp for a path."""
    try:
        st = path.stat()
    except OSError:
        return None

    birth = getattr(st, "st_birthtime", None)
    if isinstance(birth, (int, float)) and birth > 0:
        return _from_epoch(birth)

    # Fallback to ctime/mtime if birthtime is unavailable on Python/OS
    candidates = [t for t in (st.st_ctime, st.st_mtime) if t > 0]
    if not candidates:
        return None
    return _from_epoch(min(candidates))


def check_marker_file(marker_path: Path = DEFAULT_MARKER_PATH) -> Optional[DetectionResult]:
    """Read the persisted first-boot marker file if present."""
    if not marker_path.is_file():
        return None
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8"))
        raw_ts = data.get("first_boot_utc")
        if not isinstance(raw_ts, str):
            return None
        dt = _to_utc(datetime.fromisoformat(raw_ts))
        return DetectionResult(
            source="marker_file",
            timestamp=dt,
            detail=f"Recorded marker at {marker_path}",
            confidence="high",
        )
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def check_root_filesystem_stat(
    run_cmd: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> Optional[DetectionResult]:
    """Inspect root filesystem '/' birth time via `stat -c %W /` or Python stat."""
    try:
        proc = run_cmd(
            ["stat", "-c", "%W", "/"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0:
            raw = proc.stdout.strip()
            if raw.isdigit() and int(raw) > 0:
                dt = _from_epoch(int(raw))
                if dt:
                    return DetectionResult(
                        source="root_fs_birth",
                        timestamp=dt,
                        detail="Root filesystem (/) birth time via stat",
                        confidence="high",
                    )
    except (OSError, subprocess.SubprocessError):
        pass

    dt = _stat_birth_or_ctime(Path("/"))
    if dt:
        return DetectionResult(
            source="root_fs_stat",
            timestamp=dt,
            detail="Root directory (/) metadata timestamp",
            confidence="medium",
        )
    return None


def check_machine_id(path: Path = Path("/etc/machine-id")) -> Optional[DetectionResult]:
    """Check /etc/machine-id timestamp, typically created on first boot or install."""
    if not path.exists():
        return None
    dt = _stat_birth_or_ctime(path)
    if not dt:
        return None
    return DetectionResult(
        source="machine_id",
        timestamp=dt,
        detail=f"Timestamp of {path}",
        confidence="high",
    )


def check_installer_artifacts(
    paths: Optional[Iterable[Path]] = None,
) -> Optional[DetectionResult]:
    """Check common Linux installer directories/logs for the earliest timestamp."""
    target_paths = list(
        paths
        if paths is not None
        else (
            Path("/var/log/installer"),
            Path("/var/log/anaconda"),
            Path("/etc/os-release"),
            Path("/root"),
        )
    )

    earliest: Optional[tuple[datetime, Path]] = None
    for p in target_paths:
        if not p.exists():
            continue
        dt = _stat_birth_or_ctime(p)
        if dt and (earliest is None or dt < earliest[0]):
            earliest = (dt, p)

    if earliest is None:
        return None

    dt, matched_path = earliest
    confidence = "high" if "installer" in str(matched_path) or "anaconda" in str(matched_path) else "low"
    return DetectionResult(
        source="installer_artifact",
        timestamp=dt,
        detail=f"Earliest system artifact at {matched_path}",
        confidence=confidence,
    )


def check_package_manager_logs(
    pacman_log: Path = Path("/var/log/pacman.log"),
    dpkg_log: Path = Path("/var/log/dpkg.log"),
) -> Optional[DetectionResult]:
    """Parse the first timestamp from pacman.log or dpkg.log if available."""
    if pacman_log.is_file():
        try:
            with pacman_log.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    # Example: [2024-03-15T10:22:01+0000] [PACMAN] ...
                    match = re.match(r"^\[(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[+-]\d{4}|Z)?)\]", line)
                    if match:
                        dt = _to_utc(datetime.fromisoformat(match.group(1)))
                        return DetectionResult(
                            source="pacman_log",
                            timestamp=dt,
                            detail=f"First entry in {pacman_log}",
                            confidence="high",
                        )
        except (OSError, ValueError):
            pass

    if dpkg_log.is_file():
        try:
            with dpkg_log.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    # Example: 2024-03-15 10:22:01 startup archives unpack
                    match = re.match(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\b", line)
                    if match:
                        dt = _to_utc(datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S"))
                        return DetectionResult(
                            source="dpkg_log",
                            timestamp=dt,
                            detail=f"First entry in {dpkg_log}",
                            confidence="medium",
                        )
        except (OSError, ValueError):
            pass

    return None


def get_current_boot_time(proc_uptime: Path = Path("/proc/uptime")) -> Optional[datetime]:
    """Read /proc/uptime to calculate the current boot timestamp in UTC."""
    if not proc_uptime.is_file():
        return None
    try:
        content = proc_uptime.read_text(encoding="utf-8").strip()
        uptime_seconds = float(content.split()[0])
        now = datetime.now(timezone.utc)
        return datetime.fromtimestamp(now.timestamp() - uptime_seconds, tz=timezone.utc)
    except (OSError, ValueError, IndexError):
        return None


def detect_first_boot(
    marker_path: Path = DEFAULT_MARKER_PATH,
    now: Optional[datetime] = None,
) -> FirstBootReport:
    """Collect all available first-boot indicators and return a consolidated report."""
    current_time = _to_utc(now) if now else datetime.now(timezone.utc)

    candidates: list[DetectionResult] = []
    for checker in (
        lambda: check_marker_file(marker_path),
        check_root_filesystem_stat,
        check_machine_id,
        check_package_manager_logs,
        check_installer_artifacts,
    ):
        result = checker()
        if result is not None:
            candidates.append(result)

    # Sort chronologically (earliest first)
    candidates.sort(key=lambda c: c.timestamp)

    # Prefer explicit marker_file if present; otherwise pick the earliest high/medium candidate,
    # falling back to earliest overall candidate.
    marker = next((c for c in candidates if c.source == "marker_file"), None)
    if marker is not None:
        primary = marker
    else:
        reliable = [c for c in candidates if c.confidence in ("high", "medium")]
        primary = reliable[0] if reliable else (candidates[0] if candidates else None)

    first_boot = primary.timestamp if primary else None
    age_days = max(0, (current_time - first_boot).days) if first_boot else None

    return FirstBootReport(
        first_boot=first_boot,
        primary_source=primary,
        candidates=candidates,
        age_days=age_days,
        current_boot=get_current_boot_time(),
    )
