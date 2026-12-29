#!/usr/bin/env bash
# Installiert testbild auf Raspberry Pi OS (Pi 3B und andere mit Composite, außer Pi 4/5).
#
#   sudo ./install.sh                  mit Joy-IT RB-TFT3.2-V2
#   sudo ./install.sh --ohne-tft       nur Fernseher
#   sudo ./install.sh --kein-neustart  am Ende nicht neu starten
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

die() { echo "FEHLER: $*" >&2; exit 1; }

TFT=1 REBOOT=1
for arg in "$@"; do
    case "$arg" in
        --ohne-tft)      TFT=0 ;;
        --kein-neustart) REBOOT=0 ;;
        *)               die "Unbekannte Option: $arg" ;;
    esac
done

[ "$(id -u)" = 0 ] || die "Bitte mit sudo starten: sudo ./install.sh"

MODEL="$(tr -d '\0' < /proc/device-tree/model 2>/dev/null || true)"
case "$MODEL" in
    *"Pi 4"*|*"Pi 5"*|*"Pi 400"*|*"Pi 500"*|*"Module 4"*|*"Module 5"*)
        die "$MODEL wird nicht unterstützt." ;;
    *"Raspberry Pi"*) echo "Gerät: $MODEL" ;;
    *) die "Das ist kein Raspberry Pi." ;;
esac

BOOT=/boot/firmware
[ -f "$BOOT/config.txt" ] || BOOT=/boot
[ -f "$BOOT/config.txt" ] && [ -f "$BOOT/cmdline.txt" ] || die "config.txt oder cmdline.txt nicht gefunden."

# HDMI ist danach aus. Ohne SSH käme man sonst nicht mehr auf den Pi.
systemctl is-active --quiet ssh || systemctl is-active --quiet ssh.socket ||
    die "SSH ist aus. Erst einschalten: sudo raspi-config nonint do_ssh 0"

echo "== Pakete"
apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get install -y -q \
    python3 python3-numpy python3-pil fonts-dejavu-core alsa-utils

echo "== Programm"
install -d /opt/testbild
install -m 644 src/*.py /opt/testbild/
install -m 755 uninstall.sh /opt/testbild/uninstall.sh
cat > /usr/local/bin/testbild <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /opt/testbild/testbild.py "$@"
EOF
chmod 755 /usr/local/bin/testbild

echo "== TFT-Spiegelung"
if [ "$TFT" = 1 ]; then
    install -m 644 testbild-spiegel.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable testbild-spiegel.service
    systemctl restart testbild-spiegel.service
    OPTS=()
else
    systemctl disable --now testbild-spiegel.service 2>/dev/null || true
    rm -f /etc/systemd/system/testbild-spiegel.service
    systemctl daemon-reload
    OPTS=(--ohne-tft)
fi

echo "== Startdateien in $BOOT"
RC=0
python3 src/bootkonfig.py setzen "$BOOT" "${OPTS[@]}" || RC=$?
case "$RC" in
    0) ;;
    3) echo "Schon richtig eingestellt."
       echo; echo "Fertig. Starten mit:  sudo testbild"; exit 0 ;;
    *) die "Startdateien konnten nicht angepasst werden." ;;
esac
sync

echo
echo "Fertig. Nach dem Neustart per SSH anmelden und starten mit:  sudo testbild"
echo "HDMI bleibt ab dann aus, das Bild kommt über die Klinkenbuchse."
if [ "$REBOOT" = 1 ]; then
    echo "Neustart in 10 Sekunden (Strg+C bricht nur den Neustart ab) ..."
    sleep 10
    reboot
else
    echo "Bitte selbst neu starten:  sudo reboot"
fi
