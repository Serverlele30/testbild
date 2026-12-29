"""Die Testbilder. Gezeichnet wird in 720x576-Koordinaten, skaliert auf die echte Größe."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
BARS = [(1, 1, 1), (1, 1, 0), (0, 1, 1), (0, 1, 0), (1, 0, 1), (1, 0, 0), (0, 0, 1), (0, 0, 0)]


class Canvas:
    def __init__(self, w, h, color=BLACK):
        self.image = Image.new("RGB", (w, h), color)
        self.draw = ImageDraw.Draw(self.image)
        self.sx, self.sy = w / 720, h / 576

    def rect(self, x, y, w, h, color):
        x0, y0 = round(x * self.sx), round(y * self.sy)
        x1, y1 = round((x + w) * self.sx) - 1, round((y + h) * self.sy) - 1
        if x1 >= x0 and y1 >= y0:
            self.draw.rectangle((x0, y0, x1, y1), fill=color)

    def frame(self, x, y, w, h, color, t=2):
        self.rect(x, y, w, t, color)
        self.rect(x, y + h - t, w, t, color)
        self.rect(x, y, t, h, color)
        self.rect(x + w - t, y, t, h, color)

    def grid(self, color):
        for x in range(0, 721, 60):
            self.rect(min(x, 718), 0, 2, 576, color)
        for y in range(0, 577, 48):
            self.rect(0, min(y, 574), 720, 2, color)

    def circle(self, x, y, r, color, t=3):
        # 720x576 wird auf 4:3 gezeigt, daher muss der Kreis im Bild schmaler sein.
        rx = r * 15 / 16
        box = ((x - rx) * self.sx, (y - r) * self.sy, (x + rx) * self.sx, (y + r) * self.sy)
        self.draw.ellipse(box, outline=color, width=t)

    def text(self, x, y, text, size, color=WHITE):
        try:
            font = ImageFont.truetype(FONT, round(size * self.sy))
        except OSError:
            font = ImageFont.load_default()
        self.draw.text((x * self.sx, y * self.sy), text, fill=color, font=font, anchor="mm"
                       if isinstance(font, ImageFont.FreeTypeFont) else None)


def grey(percent):
    return (round(percent * 2.55),) * 3


def overview(c):
    c.rect(0, 0, 720, 576, grey(40))
    c.grid(grey(75))
    for i, bar in enumerate(BARS):
        c.rect(120 + i * 60, 144, 60, 96, tuple(191 * v for v in bar))
    c.rect(120, 240, 480, 48, BLACK)
    c.text(360, 264, "TESTBILD", 34)
    for i in range(8):
        c.rect(120 + i * 60, 288, 60, 72, grey(i * 100 / 7))
    x = 120
    for width in (12, 8, 6, 4, 3):
        for i in range(int(96 / width)):
            c.rect(x + i * width, 360, width, 72, WHITE if i % 2 else BLACK)
        x += 96
    c.circle(360, 288, 262, WHITE)


def brightness(c):
    for i, p in enumerate((2, 4, 6, 8, 10, 15)):
        c.rect(90 + i * 94, 130, 70, 316, grey(p))


def contrast(c):
    for i in range(11):
        c.rect(63 + i * 54, 70, 54, 250, grey(i * 10))
    c.rect(63, 340, 594, 170, WHITE)
    for i, p in enumerate((85, 90, 95, 97)):
        c.rect(105 + i * 140, 380, 90, 90, grey(p))


def color_bars(c):
    for i, bar in enumerate(BARS):
        c.rect(i * 90, 0, 90, 576, tuple((255 if i == 0 else 191) * v for v in bar))


def geometry(c):
    c.grid(WHITE)
    c.circle(360, 288, 230, WHITE)
    c.frame(36, 29, 648, 518, (255, 255, 0))


def sharpness(c):
    y = 60
    for width in (12, 8, 6, 4, 3, 2):
        for i in range(int(600 / width)):
            c.rect(60 + i * width, y, width, 62, WHITE if i % 2 else BLACK)
        y += 78


def checker(c):
    for y in range(6):
        for x in range(8):
            c.rect(x * 90, y * 96, 90, 96, WHITE if (x + y) % 2 else BLACK)


def solid(color):
    return lambda c: c.rect(0, 0, 720, 576, color)


# (Name, Zeichenfunktion, Hinweis für die SSH-Anzeige)
IMAGES = [
    ("Gesamtbild", overview,
     "Schneller Überblick: Kreis rund, Balken bunt, Graustufen alle sichtbar?"),
    ("Helligkeit", brightness,
     "HELLIGKEIT senken, bis der Grund schwarz ist und der linke Balken gerade "
     "verschwindet. Die anderen sollen knapp sichtbar bleiben."),
    ("Kontrast", contrast,
     "KONTRAST so hoch, dass alle Graustufen und die Felder im weißen Balken "
     "unterscheidbar bleiben. Danach die Helligkeit nochmal prüfen."),
    ("Farbe", color_bars,
     "FARBE kräftig einstellen, ohne dass Rot ausläuft. Reihenfolge: Weiß, Gelb, "
     "Cyan, Grün, Magenta, Rot, Blau, Schwarz."),
    ("Geometrie", geometry,
     "Der Kreis soll rund sein, Linien gerade und ohne Farbsäume. Dass der gelbe "
     "Rahmen etwas abgeschnitten wird, ist normal."),
    ("Schärfe", sharpness,
     "Nach unten werden die Linien feiner. Über Composite verschwimmen die feinsten "
     "Streifen oder schillern bunt, das ist normal."),
    ("Schachbrett", checker,
     "Die Kanten sollen gerade bleiben. Verzieht sich das Bild, ist die "
     "Hochspannung unter Last nicht stabil."),
    ("Rot", solid((255, 0, 0)),
     "Gleichmäßig rot? Flecken heißen: Maske magnetisiert. TV aus, 30 Minuten warten, wieder an."),
    ("Grün", solid((0, 255, 0)), "Die Fläche soll gleichmäßig grün sein."),
    ("Blau", solid((0, 0, 255)), "Die Fläche soll gleichmäßig blau sein."),
    ("Weiß", solid(WHITE), "Die Fläche soll gleichmäßig weiß sein, ohne Farbstich."),
    ("Schwarz", solid(BLACK), "Soll dunkel sein, ohne helle Zeilen oder Streifen."),
]


@lru_cache(maxsize=None)
def render(index, w, h):
    canvas = Canvas(w, h)
    IMAGES[index][1](canvas)
    return canvas.image
