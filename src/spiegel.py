#!/usr/bin/env python3
"""Dienst: kopiert den Composite-Framebuffer laufend verkleinert auf das TFT."""
import sys
import time

from PIL import Image

import fb
import konfig

INTERVAL = 0.15


def scale(image, size, conf):
    small = image.resize(size, Image.BOX)
    if conf["tft_gedreht"]:
        small = small.transpose(Image.ROTATE_180)
    if conf["tft_rot_blau_tauschen"]:
        r, g, b = small.split()
        small = Image.merge("RGB", (b, g, r))
    return small


def main():
    source = target = None
    waited = 0
    while not (source and target):
        source, target = source or fb.composite(), target or fb.tft()
        if source and target:
            break
        if waited == 30:
            print("Warte auf", "Composite" if not source else "TFT", flush=True)
        waited += 1
        time.sleep(1)

    # Die Textkonsolen gehören auf den Fernseher, das TFT zeigt nur die Kopie.
    for vt in range(1, 9):
        source.map_console(vt)

    print(f"Spiegele {source.path} -> {target.path}", flush=True)
    last = None
    while True:
        state = (source.read_raw(), konfig.load())
        if state != last:
            target.write(scale(source.decode(state[0]), (target.width, target.height), state[1]))
            last = state
        if "--einmal" in sys.argv:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
