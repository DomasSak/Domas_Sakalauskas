#!/usr/bin/env bash
# DeskLink on Linux: run from the tools folder:  bash install_linux.sh
# Sets up permissions (serial, DDC/CI over i2c, mouse HID), a Python venv,
# and a systemd user service that starts at login and restarts on crash.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$HOME/.local/share/desklink-venv"

echo "== system permissions (needs sudo) =="
echo i2c-dev | sudo tee /etc/modules-load.d/i2c-dev.conf >/dev/null
sudo modprobe i2c-dev
getent group i2c >/dev/null || sudo groupadd --system i2c
sudo tee /etc/udev/rules.d/60-desklink.rules >/dev/null <<'RULES'
# monitors over DDC/CI
KERNEL=="i2c-[0-9]*", GROUP="i2c", MODE="0660"
# ESP32-S3 board: keep ModemManager off it
SUBSYSTEM=="tty", ATTRS{idVendor}=="303a", ENV{ID_MM_DEVICE_IGNORE}="1"
# WLmouse receiver (battery)
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="36a7", MODE="0660", TAG+="uaccess"
RULES
sudo udevadm control --reload-rules && sudo udevadm trigger
SERIAL_GROUP=dialout; getent group dialout >/dev/null || SERIAL_GROUP=uucp   # Arch uses uucp
sudo usermod -aG "$SERIAL_GROUP",i2c "$USER"

echo "== python venv =="
python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q pyserial monitorcontrol pyudev hidapi pandas

echo "== MangoHud (FPS for the board, replaces RivaTuner) =="
command -v mangohud >/dev/null || sudo dnf install -y mangohud
MH_DIR="$HOME/.local/share/desklink-mangohud"; mkdir -p "$MH_DIR" "$HOME/.config/MangoHud" "$HOME/.config/environment.d"
CONF="$HOME/.config/MangoHud/MangoHud.conf"
[ -f "$CONF" ] && ! grep -q desklink "$CONF" && cp "$CONF" "$CONF.bak"
cat > "$CONF" <<MH
# desklink: log every frame so DeskLink can send FPS/lows to the board
output_folder=$MH_DIR
autostart_log=1
log_interval=0
# overlay hidden; Shift_R+F12 shows it
no_display
MH
# MangoHud in every Vulkan game (Proton/DXVK included). OpenGL-only games: launch option  mangohud %command%
echo "MANGOHUD=1" > "$HOME/.config/environment.d/mangohud.conf"

echo "== autostart (systemd user service) =="
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/desklink.service" <<UNIT
[Unit]
Description=DeskLink (ESP32 desk display + monitor auto-brightness)
After=graphical-session.target

[Service]
WorkingDirectory=$DIR
ExecStart=$VENV/bin/python "$DIR/auto_brightness.py" --background
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable desklink.service

echo
echo "Done. Log out and back in (new groups apply then); DeskLink starts by itself."
echo "Status:  systemctl --user status desklink"
echo "Log:     $DIR/logs/desklink.log"
echo "Stop it before flashing:  systemctl --user stop desklink"
