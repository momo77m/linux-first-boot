"""Allow running via `python -m linux_first_boot`."""

from linux_first_boot.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
