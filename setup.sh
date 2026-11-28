#!/usr/bin/env bash
# setup.sh — run once on the Pi as root: sudo bash setup.sh
set -e

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Moon Phase Watch — Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── System packages ────────────────────────────────────────────────────────
apt-get update -y
apt-get install -y python3-pip python3-dev git \
    libatlas-base-dev avahi-daemon libnss-mdns

# ── Python packages ────────────────────────────────────────────────────────
pip3 install flask ephem apscheduler

# ── rpi-rgb-led-matrix library ────────────────────────────────────────────
if [ ! -d /opt/rpi-rgb-led-matrix ]; then
    git clone https://github.com/hzeller/rpi-rgb-led-matrix.git /opt/rpi-rgb-led-matrix
fi
cd /opt/rpi-rgb-led-matrix
make build-python PYTHON=$(which python3)
pip3 install -e bindings/python

# ── Hostname (for moonphase.local mDNS) ───────────────────────────────────
hostnamectl set-hostname moonphase
sed -i 's/127\.0\.1\.1.*/127.0.1.1\tmoonphase/' /etc/hosts
systemctl enable avahi-daemon
systemctl start  avahi-daemon

# ── Copy project files ─────────────────────────────────────────────────────
DEST=/home/pi/moonphase
mkdir -p "$DEST"
cp -r "$(dirname "$0")"/* "$DEST"/
chown -R pi:pi "$DEST"

# ── systemd service ────────────────────────────────────────────────────────
cat > /etc/systemd/system/moonphase.service << 'EOF'
[Unit]
Description=Moon Phase Watch
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/home/pi/moonphase
ExecStart=/usr/bin/python3 /home/pi/moonphase/main.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable moonphase
systemctl start  moonphase

echo ""
echo "✓ Done! The moon phase display will start automatically on every boot."
echo "  Open http://moonphase.local on your phone to control brightness & schedule."
