import os
import pty
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)
SIM = tempfile.mkdtemp()
os.environ["TESTBILD_SIM"] = SIM
os.environ["TESTBILD_CONF"] = os.path.join(SIM, "conf.json")

import bilder  # noqa: E402
import bootkonfig  # noqa: E402
import fb  # noqa: E402
import konfig  # noqa: E402

CONFIG = """dtparam=audio=on
camera_auto_detect=1
dtoverlay=vc4-kms-v3d
max_framebuffers=2
[cm5]
dtoverlay=dwc2,dr_mode=host
"""


class BootConfig(unittest.TestCase):
    def test_set_is_idempotent_and_reversible(self):
        once = bootkonfig.set_config(CONFIG, True)
        self.assertIn("\ndtoverlay=vc4-kms-v3d,composite\n", once)
        self.assertIn("ili9341", once)
        self.assertEqual(once, bootkonfig.set_config(once, True))
        self.assertEqual(CONFIG, bootkonfig.clean_config(once))

    def test_manual_edits(self):
        manual = CONFIG.replace("v3d\n", "v3d,composite\n") + "dtoverlay=fbtft,spi0-0,ili9341\n"
        new = bootkonfig.set_config(manual, False)
        active = [l for l in new.splitlines() if not l.startswith("#")]
        self.assertEqual(1, sum("vc4-kms-v3d" in l for l in active))
        self.assertFalse(any("fbtft" in l for l in active))
        self.assertEqual(manual, bootkonfig.clean_config(new))

    def test_other_params_kept(self):
        new = bootkonfig.set_config("dtoverlay=vc4-kms-v3d,cma-256\n", False)
        self.assertIn("\ndtoverlay=vc4-kms-v3d,cma-256,composite\n", new)

    def test_cmdline(self):
        old = "console=tty1 root=PARTUUID=1 rootwait fbcon=map:1 video=Composite-1:720x576@50ie\n"
        new = bootkonfig.set_cmdline(old)
        self.assertEqual(new, bootkonfig.set_cmdline(new))
        self.assertEqual(1, new.count("\n"))
        self.assertEqual(1, new.count("video="))
        self.assertNotIn("fbcon", new)


class Pictures(unittest.TestCase):
    def test_roundtrip_16_and_32_bit(self):
        img = bilder.render(3, 720, 576)
        for bpp, stride in ((16, 1472), (32, 2944)):
            path = os.path.join(SIM, f"rt{bpp}")
            with open(path, "wb") as f:
                f.write(bytes(stride * 576))
            buf = fb.Framebuffer(path, 720, 576, bpp, stride)
            buf.write(img)
            back = buf.decode(buf.read_raw())
            for x in range(45, 720, 90):
                for a, b in zip(img.getpixel((x, 300)), back.getpixel((x, 300))):
                    self.assertLessEqual(abs(a - b), 8)

    def test_all_render(self):
        for i in range(len(bilder.IMAGES)):
            self.assertEqual((720, 576), bilder.render(i, 720, 576).size)


class Program(unittest.TestCase):
    def start(self):
        pid, fd = pty.fork()
        if pid == 0:
            os.environ.update(TERM="xterm", LANG="C.UTF-8")
            os.execv(sys.executable, [sys.executable, os.path.join(SRC, "testbild.py")])
        self.read(fd, 2)
        return pid, fd

    def read(self, fd, seconds):
        data, end = b"", time.time() + seconds
        while time.time() < end:
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    data += os.read(fd, 65536)
                except OSError:
                    break
        return data.decode("utf-8", "replace")

    def pixel(self, buf):
        return buf.decode(buf.read_raw()).getpixel((buf.width // 2, buf.height // 2))

    def mirror(self):
        subprocess.run([sys.executable, os.path.join(SRC, "spiegel.py"), "--einmal"], check=True)

    def test_keys_and_mirror(self):
        pid, fd = self.start()
        os.write(fd, b"8")
        text = self.read(fd, 1)
        self.assertIn("Maske", text)
        self.assertEqual((255, 0, 0), self.pixel(fb.composite()))
        self.mirror()
        self.assertEqual((255, 0, 0), self.pixel(fb.tft()))
        os.write(fd, b"f")
        self.read(fd, 1)
        self.assertTrue(konfig.load()["tft_rot_blau_tauschen"])
        self.mirror()
        self.assertEqual((0, 0, 255), self.pixel(fb.tft()))
        os.write(fd, b"0")
        self.read(fd, 1)
        self.assertEqual((0, 0, 255), self.pixel(fb.composite()))
        os.write(fd, b"q")
        self.read(fd, 1)
        self.assertEqual(0, os.waitpid(pid, 0)[1])
        os.close(fd)

    def test_ends_when_ssh_drops(self):
        pid, fd = self.start()
        os.close(fd)
        for _ in range(50):
            done, _ = os.waitpid(pid, os.WNOHANG)
            if done:
                return
            time.sleep(0.1)
        os.kill(pid, signal.SIGKILL)
        self.fail("läuft nach Verbindungsabbruch weiter")


if __name__ == "__main__":
    unittest.main()
