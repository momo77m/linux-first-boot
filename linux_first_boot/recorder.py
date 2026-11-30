"""Persist a first-boot timestamp marker on Linux systems."""

from __future__ import annotations

import json
import platform
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DEFAULT_MARKER_PATH = Path("/var/lib/linux-first-boot/first-boot.json")


def record_first_boot(
    marker_path: Path = DEFAULT_MARKER_PATH,
    force: bool = False,
    now: Optional[datetime] = None,
) -> tuple[bool, Path, datetime]:
    """Record the first-boot timestamp to ``marker_path``.

    Returns a tuple of ``(created, path, timestamp)`` where ``created`` is
    ``False`` if an existing marker was preserved (unless ``force=True``).
    """
    if marker_path.exists() and not force:
        try:
            existing = json.loads(marker_path.read_text(encoding="utf-8"))
            ts = datetime.fromisoformat(existing["first_boot_utc"])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            return False, marker_path, ts.astimezone(timezone.utc)
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            pass

    timestamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    payload = {
        "first_boot_utc": timestamp.isoformat(),
        "hostname": socket.gethostname(),
        "kernel": platform.release(),
        "machine": platform.machine(),
    }

    marker_path.parent.mkdir(parents=True, exist_ok=True)
    marker_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return True, marker_path, timestamp
