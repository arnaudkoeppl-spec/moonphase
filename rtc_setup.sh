#!/usr/bin/env bash
# rtc_setup.sh — enables the DS3231 RTC so the Pi keeps time without internet
# Run once as root: sudo bash rtc_setup.sh
set -e

echo "Enabling DS3231 RTC…"

# Enable I2C in /boot/config.txt
if ! grep -q "dtparam=i2c_arm=on" /boot/config.txt; then
    echo "dtparam=i2c_arm=on" >> /boot/config.txt
fi

# Load the DS3231 overlay
if ! grep -q "dtoverlay=i2c-rtc,ds3231" /boot/config.txt; then
    echo "dtoverlay=i2c-rtc,ds3231" >> /boot/config.txt
fi

# Remove the fake hwclock (it conflicts with the real one)
apt-get remove -y fake-hwclock 2>/dev/null || true
update-rc.d -f fake-hwclock remove 2>/dev/null || true

# Fix /lib/udev/hwclock-set to not skip the RTC
sed -i '/if \[ -e \/run\/systemd\/system \]/,/fi/s/^/#/' \
    /lib/udev/hwclock-set 2>/dev/null || true

echo ""
echo "✓ RTC enabled. Please reboot the Pi now:"
echo "  sudo reboot"
echo ""
echo "After reboot, set the RTC clock once (while connected to internet):"
echo "  sudo hwclock -w"
echo "From then on, the Pi will keep correct time even without WiFi."
