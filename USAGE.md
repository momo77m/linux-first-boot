# Usage Guide — `linux-first-boot`

`linux-first-boot` is a Python CLI tool for Linux that detects when a system was first started or installed, calculates its age, and can permanently record the first-boot timestamp on fresh setups.

---

## 1. Installation

### Install with `pip`
```bash
git clone https://github.com/<your-username>/linux-first-boot.git
cd linux-first-boot
pip install .
```

### Run without installing
```bash
cd linux-first-boot
PYTHONPATH=src python3 -m linux_first_boot
```

---

## 2. Basic Commands

### Check the system's first-boot / install date
```bash
linux-first-boot
```
Displays:
- **First boot date** (local time and UTC)
- **System age** (total days and years/months/days breakdown)
- **Primary source** (the most reliable indicator found)
- **Current boot** (calculated from `/proc/uptime`)

### Show all detected sources
```bash
linux-first-boot --all
```
Lists every timestamp candidate found on the system (e.g., marker file, root filesystem birth time, `/etc/machine-id`, `pacman.log` / `dpkg.log`, `/var/log/installer`, etc.).

### Output in JSON format
```bash
linux-first-boot --json
```
Useful for monitoring scripts, cron jobs, or automation pipelines.

Combine with `--all`:
```bash
linux-first-boot --all --json
```

---

## 3. Recording the First-Boot Date Manually

On containers, cloud VMs, or fresh Linux installations, you can lock in the exact first-boot timestamp:

```bash
sudo linux-first-boot --record
```

- Saves the timestamp, hostname, kernel, and architecture to `/var/lib/linux-first-boot/first-boot.json`.
- **Safe to run multiple times**: if the marker already exists, it will **not** overwrite it.
- To overwrite an existing marker intentionally:
  ```bash
  sudo linux-first-boot --record --force
  ```
- To use a custom marker file path (e.g., without `sudo`):
  ```bash
  linux-first-boot --record --marker-file ~/.local/share/first-boot.json
  linux-first-boot --marker-file ~/.local/share/first-boot.json
  ```

---

## 4. Automatic Recording on First Boot (systemd)

To automatically record the timestamp when a Linux machine boots for the first time:

```bash
sudo cp systemd/linux-first-boot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now linux-first-boot.service
```

The service only runs if `/var/lib/linux-first-boot/first-boot.json` does not already exist (`ConditionPathExists=!/var/lib/linux-first-boot/first-boot.json`).

---

## 5. CLI Options Reference

| Flag | Description |
| :--- | :--- |
| `--all` | Show all detected timestamp sources |
| `--json` | Output results as JSON |
| `--record` | Record the current timestamp if no marker exists |
| `--force` | Overwrite an existing marker when used with `--record` |
| `--marker-file PATH` | Use a custom marker file path |
| `--version` | Show tool version |
| `-h`, `--help` | Show help message |
