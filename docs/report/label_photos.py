"""Etiqueta las marcas M1-M4 y la barrera en las fotos del testbed.

    python docs/report/label_photos.py

Lee img/testbed_*.jpg (fotos originales reducidas) y escribe img/testbed_*_labeled.jpg. Las posiciones son píxeles de
las fotos de 1200 x 1600 px, comprobadas a ojo sobre cada foto.
"""
import os
from PIL import Image, ImageDraw, ImageFont

IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'img')
FONT = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 40)
SMALL = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 30)
BLUE = (30, 90, 200)
GATE = (200, 120, 0)

# foto: [(texto, (x, y) de la marca, (dx, dy) de la etiqueta respecto a la marca, color, fuente)]
LABELS = {
    'testbed_overview': [
        ('M4', (588, 756), (110, -20), BLUE, FONT), ('M3', (614, 890), (110, -10), BLUE, FONT),
        ('M2', (656, 1044), (110, 0), BLUE, FONT), ('M1', (720, 1408), (130, -120), BLUE, FONT),
        ('gate', (560, 932), (-190, 120), GATE, SMALL),
    ],
    'testbed_gate_wiring': [
        ('M4', (880, 616), (-150, -60), BLUE, FONT), ('M3', (976, 976), (-150, 60), BLUE, FONT),
        ('M2', (1064, 1280), (-170, 90), BLUE, FONT),
    ],
    'testbed_camera_view': [
        ('M4', (408, 704), (-40, 110), BLUE, FONT), ('M3', (544, 536), (-150, 40), BLUE, FONT),
        ('M2', (608, 416), (-150, -10), BLUE, FONT), ('M1', (760, 264), (-150, -60), BLUE, FONT),
    ],
}


def label(name, items):
    im = Image.open(os.path.join(IMG, name + '.jpg')).convert('RGB')
    d = ImageDraw.Draw(im)
    for text, (x, y), (dx, dy), col, font in items:
        r = 22
        d.ellipse((x - r, y - r, x + r, y + r), outline='white', width=7)
        d.ellipse((x - r, y - r, x + r, y + r), outline=col, width=4)
        lx, ly = x + dx, y + dy
        w = d.textlength(text, font=font)
        h = font.size
        box = (lx - w / 2 - 12, ly - h / 2 - 8, lx + w / 2 + 12, ly + h / 2 + 10)
        # línea de la etiqueta a la marca
        d.line((x, y, lx, ly), fill='white', width=6)
        d.line((x, y, lx, ly), fill=col, width=3)
        d.rounded_rectangle(box, radius=10, fill=col, outline='white', width=3)
        d.text((lx, ly + 1), text, font=font, fill='white', anchor='mm')
    out = os.path.join(IMG, name + '_labeled.jpg')
    im.save(out, quality=88)
    print(out)


for n, items in LABELS.items():
    label(n, items)
