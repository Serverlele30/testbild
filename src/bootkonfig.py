#!/usr/bin/env python3
"""Passt config.txt und cmdline.txt an (mehrfach ausführbar) oder nimmt es zurück.

  bootkonfig.py setzen <bootverzeichnis> [--ohne-tft]
  bootkonfig.py entfernen <bootverzeichnis>

Exitcode 0 = geändert, 3 = war schon richtig.
"""
import os
import re
import shutil
import sys

START, END = "# >>> testbild >>>", "# <<< testbild <<<"
ORIG, OFF = "#testbild-original# ", "#testbild-aus# "
KMS = re.compile(r"^\s*dtoverlay=vc4-f?kms-v3d(?:-pi3)?((?:,[^#\s]*)?)\s*$")
OTHER_TFT = re.compile(r"^\s*dtoverlay=(fbtft|ads7846|waveshare32b|joy-IT)", re.I)
OURS = re.compile(r"^(video=Composite-1:|vc4\.tv_norm=|fbcon=map:)")
CMDLINE = ["video=Composite-1:720x576@50ie", "vc4.tv_norm=PAL"]
TFT = ["dtparam=spi=on",
       "dtoverlay=fbtft,spi0-0,ili9341,reset_pin=27,dc_pin=22,rotate=270,bgr,speed=16000000"]


def clean_config(text):
    """Entfernt alles, was dieses Programm eingetragen hat."""
    out, block, skip = [], False, False
    for line in text.splitlines():
        if line == START:
            block = True
        elif line == END:
            block = False
        elif block:
            continue
        elif skip:
            skip = False
        elif line.startswith(ORIG):
            out.append(line[len(ORIG):])
            skip = True
        elif line.startswith(OFF):
            out.append(line[len(OFF):])
        else:
            out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n"


def set_config(text, tft):
    out, found = [], False
    for line in clean_config(text).splitlines():
        match = KMS.match(line)
        if match:
            found = True
            params = [p for p in match.group(1).split(",") if p]
            if "composite" in params and "fkms" not in line:
                out.append(line)
            else:
                params = [p for p in params if p != "composite"] + ["composite"]
                out += [ORIG + line, "dtoverlay=vc4-kms-v3d," + ",".join(params)]
        elif OTHER_TFT.match(line):
            out.append(OFF + line)
        else:
            out.append(line)
    block = ["[all]", "dtparam=audio=on"]
    if not found:
        block.append("dtoverlay=vc4-kms-v3d,composite")
    if tft:
        block += TFT
    return "\n".join(out + ["", START, *block, END]) + "\n"


def clean_cmdline(text):
    return " ".join(t for t in text.split() if not OURS.match(t)) + "\n"


def set_cmdline(text):
    return " ".join(clean_cmdline(text).split() + CMDLINE) + "\n"


def update(path, change):
    with open(path) as f:
        old = f.read()
    new = change(old)
    if new == old:
        return False
    if not os.path.exists(path + ".vor-testbild"):
        shutil.copyfile(path, path + ".vor-testbild")
    with open(path + ".neu", "w") as f:
        f.write(new)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".neu", path)
    return True


def main():
    action, boot = sys.argv[1], sys.argv[2]
    config, cmdline = os.path.join(boot, "config.txt"), os.path.join(boot, "cmdline.txt")
    if action == "setzen":
        tft = "--ohne-tft" not in sys.argv
        changed = [update(config, lambda t: set_config(t, tft)), update(cmdline, set_cmdline)]
    elif action == "entfernen":
        changed = [update(config, clean_config), update(cmdline, clean_cmdline)]
    else:
        sys.exit(__doc__)
    sys.exit(0 if any(changed) else 3)


if __name__ == "__main__":
    main()
