#!/usr/bin/env bash
# Entfernt testbild und schaltet nach dem Neustart wieder auf HDMI um.
#   sudo /opt/testbild/uninstall.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Bitte mit sudo starten." >&2; exit 1; }

BOOT=/boot/firmware
[ -f "$BOOT/config.txt" ] || BOOT=/boot

RC=0
python3 /opt/testbild/bootkonfig.py entfernen "$BOOT" || RC=$?
[ "$RC" = 0 ] || [ "$RC" = 3 ] || { echo "Startdateien nicht geändert, Abbruch." >&2; exit 1; }

systemctl disable --now testbild-spiegel.service 2>/dev/null || true
rm -f /etc/systemd/system/testbild-spiegel.service /usr/local/bin/testbild /etc/testbild.json
systemctl daemon-reload
rm -rf /opt/testbild
echo "Entfernt. Bitte neu starten:  sudo reboot"
echo "Hinweis: Ein von Hand gesetztes ',composite' in $BOOT/config.txt bleibt stehen."
