# testbild

Testbilder für Röhrenfernseher über den Composite-Ausgang (Klinkenbuchse) des
Raspberry Pi 3B. Bedient wird per SSH, ein Joy-IT RB-TFT3.2-V2 zeigt das Bild mit.

## Installieren

Raspberry Pi OS (Bookworm oder neuer) mit aktiviertem SSH, dann:

```
git clone https://github.com/Serverlele30/testbild.git
sudo ./testbild/install.sh
```

Der Installer richtet alles ein und startet den Pi neu. **Danach ist HDMI aus.**
Ohne TFT: `sudo ./testbild/install.sh --ohne-tft`

## Benutzen

```
sudo testbild
```

| Taste | Wirkung |
|---|---|
| Pfeiltasten, 1 bis 0 | Bild wählen |
| A | Automatik, alle 8 Sekunden das nächste Bild |
| T | Testton 1 kHz: beide, links, rechts, aus |
| D | TFT um 180° drehen |
| F | Rot und Blau auf dem TFT tauschen |
| Q | Beenden |

Ein laufender Desktop wird beim Start beendet und beim Beenden wieder gestartet,
auch wenn die SSH-Verbindung abbricht.

## Spiegelung

Der Dienst `testbild-spiegel` kopiert den Composite-Framebuffer auf das TFT, also
Testbilder und Textkonsole. Der grafische Desktop schreibt nicht in diesen Puffer
und wird deshalb nicht gespiegelt.

## Fehlersuche

```
cat /proc/fb                          # vc4 und fb_ili9341 müssen erscheinen
systemctl status testbild-spiegel
journalctl -u testbild-spiegel -b
```

TFT bleibt weiß: Sitz auf der GPIO-Leiste prüfen. Die Pins (Reset 27, DC 22) stehen
in `src/bootkonfig.py`.

## Entfernen

```
sudo /opt/testbild/uninstall.sh
```

Sicherungen der Startdateien liegen als `*.vor-testbild` daneben.

## Tests

```
python3 -m unittest discover tests
```
