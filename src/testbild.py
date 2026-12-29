#!/usr/bin/env python3
"""testbild - Testbilder über Composite, gesteuert im Terminal (SSH).

Aufruf:  sudo testbild
"""
import curses
import fcntl
import locale
import math
import os
import select
import signal
import struct
import subprocess
import sys
import tempfile
import textwrap
import time

import bilder
import fb
import konfig

KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1
VT_GETSTATE, VT_ACTIVATE = 0x5603, 0x5606
SPARE_VT = 8
DESKTOPS = ("display-manager", "lightdm", "gdm", "sddm", "greetd")
DESKTOP_PROCS = {"labwc", "wayfire", "Xorg", "lxterminal", "lightdm"}
AUTO_SECONDS = 8


def systemctl(*args):
    return subprocess.run(["systemctl", *args], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def started_from_desktop():
    pid = os.getppid()
    while pid > 1:
        try:
            with open(f"/proc/{pid}/stat") as f:
                head, tail = f.read().rsplit(")", 1)
        except OSError:
            return False
        if head.split("(", 1)[1] in DESKTOP_PROCS:
            return True
        pid = int(tail.split()[1])
    return False


class Screen:
    """Gibt den Bildausgang frei und stellt danach alles wieder her."""

    def __init__(self):
        self.desktop = self.tty = self.old_vt = None

    def take(self):
        if fb.SIM:
            return
        self.desktop = next((d for d in DESKTOPS if systemctl("is-active", "--quiet", d)), None)
        if self.desktop:
            print("Beende den Desktop (kommt nachher automatisch wieder) ...")
            systemctl("stop", self.desktop)

        with open("/dev/tty0", "wb", buffering=0) as con:
            self.old_vt = self.active(con)
            # An der lokalen Tastatur gestartet: dort bleiben, sonst kommen keine Tasten an.
            own = os.ttyname(0)
            local = own.startswith("/dev/tty") and own[8:].isdigit()
            vt = int(own[8:]) if local else SPARE_VT
            self.tty = os.open(f"/dev/tty{vt}", os.O_RDWR | os.O_NOCTTY)
            self.switch(con, vt)
        fcntl.ioctl(self.tty, KDSETMODE, KD_GRAPHICS)
        out = fb.composite()
        if out:
            out.map_console(vt)
            out.activate()

    @staticmethod
    def active(con):
        return struct.unpack("3H", fcntl.ioctl(con, VT_GETSTATE, bytes(6)))[0]

    def switch(self, con, vt):
        fcntl.ioctl(con, VT_ACTIVATE, vt)
        for _ in range(30):
            if self.active(con) == vt:
                return
            time.sleep(0.1)

    def release(self):
        try:
            if self.tty is not None:
                fcntl.ioctl(self.tty, KDSETMODE, KD_TEXT)
                with open("/dev/tty0", "wb", buffering=0) as con:
                    self.switch(con, self.old_vt)
                os.close(self.tty)
        finally:
            if self.desktop:
                print("Starte den Desktop wieder ...")
                systemctl("start", self.desktop)


class Tone:
    MODES = ("aus", "links + rechts", "nur links", "nur rechts")

    def __init__(self):
        self.mode, self.proc, self.file = 0, None, None

    def next(self):
        self.stop()
        self.mode = (self.mode + 1) % len(self.MODES)
        if self.mode:
            left, right = self.mode in (1, 2), self.mode in (1, 3)
            wave = b"".join(
                struct.pack("<2h", s * left, s * right)
                for s in (int(9000 * math.sin(2 * math.pi * i / 48)) for i in range(48)))
            self.file = tempfile.NamedTemporaryFile(prefix="testbild-ton-")
            self.file.write(wave * 1000)  # genau 1 s bei 1 kHz, daher ohne Knacken wiederholbar
            self.file.flush()
            cmd = ('while cat "$1"; do :; done 2>/dev/null | '
                   'aplay -q -D plughw:CARD=Headphones -t raw -f S16_LE -r 48000 -c 2')
            self.proc = subprocess.Popen(["sh", "-c", cmd, "sh", self.file.name],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, start_new_session=True)

    def label(self):
        if self.proc and self.proc.poll() is not None:
            return "Fehler (Audioausgang nicht gefunden oder belegt)"
        return self.MODES[self.mode]

    def stop(self):
        if self.proc:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            self.proc.wait()
            self.proc = None
        if self.file:
            self.file.close()
            self.file = None


class Menu:
    def __init__(self, out, has_tft):
        self.out, self.has_tft = out, has_tft
        self.index, self.auto, self.tone = 0, False, Tone()

    def show(self):
        self.out.write(bilder.render(self.index, self.out.width, self.out.height))
        self.shown_at = time.monotonic()

    def draw(self, win):
        win.erase()
        rows, cols = win.getmaxyx()
        lines = [("  TESTBILD", curses.A_BOLD), ("", 0)]
        for i, (name, _, _) in enumerate(bilder.IMAGES):
            key = "1234567890"[i] if i < 10 else " "
            current = i == self.index
            lines.append((f" {'>' if current else ' '} {key}  {name:<14}",
                          curses.A_REVERSE if current else 0))
        lines.append(("", 0))
        lines += [("  " + t, curses.A_BOLD) for t in
                  textwrap.wrap(bilder.IMAGES[self.index][2], max(20, min(cols - 4, 72)))]
        lines += [("", 0),
                  ("  Pfeiltasten oder Zahl  Bild wählen", 0),
                  (f"  A  Automatik           {'AN' if self.auto else 'aus'}", 0),
                  (f"  T  Testton             {self.tone.label()}", 0)]
        if self.has_tft:
            lines += [("  D  TFT um 180° drehen", 0), ("  F  TFT Rot/Blau tauschen", 0)]
        else:
            lines.append(("     TFT nicht gefunden, nur Fernseher aktiv", 0))
        lines.append(("  Q  Beenden", 0))
        for y, (text, attr) in enumerate(lines[:rows]):
            try:
                win.addnstr(y, 0, text, cols - 1, attr)
            except curses.error:
                pass
        win.refresh()

    def run(self, win):
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        win.timeout(500)
        self.show()
        refreshed = time.monotonic()
        count = len(bilder.IMAGES)
        try:
            while True:
                self.draw(win)
                key = win.getch()
                if key == -1 and terminal_gone():
                    return
                old = self.index
                if key in (curses.KEY_DOWN, curses.KEY_RIGHT, ord(" "), 10, 13):
                    self.index = (self.index + 1) % count
                elif key in (curses.KEY_UP, curses.KEY_LEFT):
                    self.index = (self.index - 1) % count
                elif ord("0") <= key <= ord("9"):
                    self.index = (key - ord("1")) % 10
                elif key in (ord("a"), ord("A")):
                    self.auto = not self.auto
                    self.shown_at = time.monotonic()
                elif key in (ord("t"), ord("T")):
                    self.tone.next()
                elif self.has_tft and key in (ord("d"), ord("D")):
                    konfig.toggle("tft_gedreht")
                elif self.has_tft and key in (ord("f"), ord("F")):
                    konfig.toggle("tft_rot_blau_tauschen")
                elif key in (ord("q"), ord("Q"), 27):
                    return
                now = time.monotonic()
                if self.auto and self.index == old and now - self.shown_at > AUTO_SECONDS:
                    self.index = (self.index + 1) % count
                if self.index != old:
                    self.show()
                    refreshed = now
                elif now - refreshed > 3:  # falls etwas anderes ins Bild geschrieben hat
                    self.out.write(bilder.render(self.index, self.out.width, self.out.height))
                    refreshed = now
        finally:
            self.tone.stop()


def terminal_gone():
    """SSH getrennt oder Elternprozess beendet."""
    poll = select.poll()
    poll.register(0, 0)
    return bool(poll.poll(0)) or os.getppid() == 1


def ui():
    out = fb.composite()
    menu = Menu(out, fb.tft() is not None)
    curses.wrapper(menu.run)


def quit_child(*_):
    raise SystemExit(0)


def main():
    if len(sys.argv) > 1:
        print(__doc__.strip())
        return 0 if sys.argv[1] in ("-h", "--help") else 1
    locale.setlocale(locale.LC_ALL, "")
    if not fb.SIM and os.geteuid() != 0:
        return "Bitte so starten:  sudo testbild"
    if not sys.stdin.isatty():
        return "testbild braucht ein Terminal, zum Beispiel per SSH."
    if started_from_desktop():
        return ("Der Desktop wird beim Start beendet, dieses Fenster also auch.\n"
                "Bitte per SSH starten.")
    if fb.composite() is None:
        return ("Kein Composite-Ausgang gefunden. Nach der Installation neu gestartet?\n"
                "Prüfen mit:  cat /proc/fb")

    lock = open(os.path.join(fb.SIM or "/run", "testbild.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return "testbild läuft schon."

    # Der Elternprozess räumt immer auf, auch wenn SSH abbricht oder das Menü abstürzt.
    for sig in (signal.SIGINT, signal.SIGQUIT):
        signal.signal(sig, signal.SIG_IGN)
    child = 0

    def forward(*_):
        if child:
            os.kill(child, signal.SIGTERM)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGHUP, forward)
    screen = Screen()
    status = 1
    try:
        screen.take()
        sys.stdout.flush()
        child = os.fork()
        if child == 0:
            code = 1
            try:
                for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
                    signal.signal(sig, quit_child)
                ui()
                code = 0
            except SystemExit:
                code = 0
            except BaseException:
                import traceback
                traceback.print_exc()
            finally:
                os._exit(code)
        status = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    finally:
        try:
            screen.release()
        except OSError:  # Ausgabe weg, weil SSH getrennt wurde
            pass
    return status


if __name__ == "__main__":
    sys.exit(main())
