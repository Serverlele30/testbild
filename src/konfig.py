"""Kleine Einstellungsdatei für das TFT (gelesen von Programm und Spiegel)."""
import json
import os

PATH = os.environ.get("TESTBILD_CONF", "/etc/testbild.json")
DEFAULT = {"tft_gedreht": False, "tft_rot_blau_tauschen": False}


def load():
    try:
        with open(PATH) as f:
            return {**DEFAULT, **json.load(f)}
    except (OSError, ValueError):
        return dict(DEFAULT)


def toggle(key):
    conf = load()
    conf[key] = not conf[key]
    tmp = PATH + ".neu"
    with open(tmp, "w") as f:
        json.dump(conf, f, indent=2)
    os.replace(tmp, PATH)
    return conf[key]
