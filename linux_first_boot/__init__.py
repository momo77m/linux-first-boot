"""linux-first-boot: Detect, record, and report Linux system first-boot date."""

from linux_first_boot.detector import DetectionResult, FirstBootReport, detect_first_boot
from linux_first_boot.recorder import DEFAULT_MARKER_PATH, record_first_boot

__all__ = [
    "DEFAULT_MARKER_PATH",
    "DetectionResult",
    "FirstBootReport",
    "detect_first_boot",
    "record_first_boot",
]

__version__ = "0.1.0"
