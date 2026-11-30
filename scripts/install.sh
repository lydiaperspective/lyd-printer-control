#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SERVICE_USER="${SUDO_USER:-$USER}"
if [[ $EUID -ne 0 ]]; then echo "Run with sudo: sudo $0"; exit 1; fi
apt-get update
apt-get install -y python3 python3-venv python3-pip python3-dev
id -nG "$SERVICE_USER" | grep -qw dialout || usermod -aG dialout "$SERVICE_USER"
install -d -o "$SERVICE_USER" -g "$SERVICE_USER" "$ROOT/data/jobs"
sudo -u "$SERVICE_USER" python3 -m venv "$ROOT/.venv"
sudo -u "$SERVICE_USER" "$ROOT/.venv/bin/pip" install --upgrade pip
sudo -u "$SERVICE_USER" "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
cat >/etc/systemd/system/lyd-printer-control.service <<EOF
[Unit]
Description=LYD Printer Control
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
SupplementaryGroups=dialout
WorkingDirectory=$ROOT
Environment=PYTHONUNBUFFERED=1
ExecStart=$ROOT/.venv/bin/python -m printer_control.app
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$ROOT/data

[Install]
WantedBy=multi-user.target
EOF
chown -R "$SERVICE_USER:$SERVICE_USER" "$ROOT/data"
systemctl daemon-reload
systemctl enable --now lyd-printer-control
echo "Installed. Open http://$(hostname -I | awk '{print $1}'):8080"
echo "Log out/in (or reboot) for the dialout group change to take effect."
