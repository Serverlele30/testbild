"""Zugriff auf die Linux-Framebuffer (Composite-Ausgang und SPI-TFT)."""
import fcntl
import glob
import os
import struct

import numpy as np
from PIL import Image

FBIOGET_VSCREENINFO = 0x4600
FBIOPUT_VSCREENINFO = 0x4601
FBIOPUT_CON2FBMAP = 0x4610
ACTIVATE_FORCE = 128  # FB_ACTIVATE_NOW | FB_ACTIVATE_FORCE

SIM = os.environ.get("TESTBILD_SIM")  # Verzeichnis: Dateien statt Hardware


class Framebuffer:
    def __init__(self, path, width, height, bpp, stride, offset=0, number=None):
        self.path, self.width, self.height = path, width, height
        self.bpp, self.stride, self.offset = bpp, stride, offset
        self.number = number
        if bpp not in (16, 32):
            raise RuntimeError(f"{path}: {bpp} Bit Farbtiefe wird nicht unterstützt")
        self.fd = os.open(path, os.O_RDWR)

    @classmethod
    def open_device(cls, number):
        path = f"/dev/fb{number}"
        fd = os.open(path, os.O_RDWR)
        try:
            var = fcntl.ioctl(fd, FBIOGET_VSCREENINFO, bytes(160))
        finally:
            os.close(fd)
        v = struct.unpack("40I", var)
        with open(f"/sys/class/graphics/fb{number}/stride") as f:
            stride = int(f.read())
        return cls(path, v[0], v[1], v[6], stride, v[5] * stride, number)

    def read_raw(self):
        size, chunks, pos = self.stride * self.height, [], 0
        while pos < size:
            data = os.pread(self.fd, size - pos, self.offset + pos)
            if not data:
                raise OSError(f"{self.path}: unvollständig gelesen")
            chunks.append(data)
            pos += len(data)
        return b"".join(chunks)

    def decode(self, raw):
        mode = "BGR;16" if self.bpp == 16 else "BGRX"
        return Image.frombytes("RGB", (self.width, self.height), raw, "raw", mode, self.stride)

    def write(self, image):
        a = np.asarray(image.convert("RGB"))
        if self.bpp == 16:
            r, g, b = (a[:, :, i].astype(np.uint16) for i in range(3))
            px = (((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)).astype("<u2")
            row = px.view(np.uint8).reshape(self.height, self.width * 2)
        else:
            px = np.zeros((self.height, self.width, 4), np.uint8)
            px[:, :, 0], px[:, :, 1], px[:, :, 2] = a[:, :, 2], a[:, :, 1], a[:, :, 0]
            row = px.reshape(self.height, self.width * 4)
        out = np.zeros((self.height, self.stride), np.uint8)
        out[:, : row.shape[1]] = row
        data, pos = memoryview(out.tobytes()), 0
        while pos < len(data):
            pos += os.pwrite(self.fd, data[pos:], self.offset + pos)

    def activate(self):
        """Bildmodus erneut setzen, damit der Ausgang diesen Puffer zeigt."""
        if SIM:
            return
        try:
            v = list(struct.unpack("40I", fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, bytes(160))))
            v[21] = ACTIVATE_FORCE
            fcntl.ioctl(self.fd, FBIOPUT_VSCREENINFO, struct.pack("40I", *v))
        except OSError:
            pass

    def map_console(self, vt):
        """Textkonsole vt auf diesen Framebuffer legen."""
        if SIM:
            return
        try:
            fcntl.ioctl(self.fd, FBIOPUT_CON2FBMAP, struct.pack("II", vt, self.number))
        except OSError:
            pass


def _simulated(name, w, h, bpp):
    path = os.path.join(SIM, name)
    stride = w * bpp // 8
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(bytes(stride * h))
    return Framebuffer(path, w, h, bpp, stride)


def _find(test):
    for path in sorted(glob.glob("/sys/class/graphics/fb[0-9]*")):
        with open(path + "/name") as f:
            if test(f.read().strip().lower()):
                return Framebuffer.open_device(int(os.path.basename(path)[2:]))
    return None


def composite():
    if SIM:
        return _simulated("composite", 720, 576, 16)
    return _find(lambda n: "vc4" in n)


def tft():
    if SIM:
        return _simulated("tft", 320, 240, 16)
    return _find(lambda n: "ili9341" in n)
