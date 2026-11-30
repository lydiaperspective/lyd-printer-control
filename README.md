# LYD Printer Control

A lightweight, self-hosted printer controller for Raspberry Pi Zero 2 W. The first supported reference machine is the Robo 3D R1 Plus.

## Status

Early MVP. This is printer-control software, not a replacement for printer firmware safety systems. Test with the printer disconnected or motors disabled first, then validate the profile and motion envelope with supervised, low-risk tests.

## Features

- Flask web UI and JSON API
- USB serial connection using pySerial
- G-code upload and local job storage
- Profile-based preflight inspection before a job can start
- Conservative motion checks for G0/G1, absolute/relative positioning, G92, extrusion modes and configured bed bounds
- Serial line/ack streaming and basic host-stream hold/resume/abort controls
- systemd service and Raspberry Pi installation script

## Hardware target

Raspberry Pi Zero 2 W, Raspberry Pi OS Lite (64-bit), USB-connected printer controller. The Pi communicates with the printer's existing firmware; it does not replace or reflash it.

## Install

On a fresh Raspberry Pi OS Lite 64-bit installation:

```bash
git clone https://github.com/lydiaperspective/lyd-printer-control.git
cd lyd-printer-control
sudo bash ./scripts/install.sh
```

The installer creates a virtual environment, installs dependencies, creates the data directory and systemd service, and enables it. Open `http://<pi-hostname-or-ip>:8080`.

Add the service account to the `dialout` group if you install manually. The installer does this automatically.

## Configure the printer

Open **Settings → Printer profile** and select the Robo 3D R1 Plus reference profile or create a custom profile. The reference values are sourced from the project references:

- X travel: 0–240 mm
- Y travel: 0–254 mm
- Z travel: 0–240 mm
- Default steps/mm: X 80, Y 80, Z 800, E 723.38
- One extruder

The nominal travel values come from the reference firmware configuration. The initial XY envelope is intentionally restricted to the documented bed-probing rectangle; that rectangle is not proof of the actual printable area. The initial hotend/bed temperature caps are software starting guardrails, not verified hardware ratings. Measure your machine, account for clips/probe offsets/modifications, verify heater/thermistor ratings, and confirm all profile limits before enabling prints.

## G-code safety model

A preflight pass is performed on upload and again immediately before printing. It tracks G90/G91, G20/G21, M82/M83 and G92; checks explicit X/Y/Z destinations against profile limits; checks E moves against an optional per-move extrusion limit; and flags/rejects unsupported motion constructs.

Hold/resume only pauses the host-side sender, not the printer's motion planner. Aborting stops further lines from being sent; lines already buffered by printer firmware may continue. Use the printer's hardware stop or firmware-specific emergency procedure when immediate motion cessation is required. This is a static check, not a proof that a file is safe. It cannot reliably predict firmware transformations, bed leveling, offsets, macros, tool changes, nonlinear motion, physical obstructions, loose belts, incorrect steps/mm, or hardware faults. Firmware endstops and thermal protections must remain enabled. Never rely on this software as the sole safety mechanism.

Unknown commands are reported. Unsupported motion commands (including arcs) fail closed by default. Users can configure an explicit command allowlist only if they understand the firmware semantics. Do not expose the web UI directly to the public internet.

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
FLASK_APP=printer_control.app flask run --host 0.0.0.0 --port 8080
```

Run tests with `python -m unittest discover -s tests`.

## References

- Robo 3D R1 Plus hardware notes: https://github.com/ctkjose/robobo3dr1plus
- SRAMP R1 Plus firmware/configuration: https://github.com/ctkjose/R1PLUSFIRMWARE
