# Vídeo que recorre la vista HTML de la base de datos (captura alta) con subtítulos por sección.
import subprocess, numpy as np, imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
FPS, W, H, BAND = 30, 1920, 1080, 170
page = Image.open('dbview_tall.png').convert('RGB')
END = 8382 + 60
page = page.crop((0, 0, W, END + H))          # margen inferior para poder ver el final por encima de la banda
SEC = [  # (inicio en px, título, texto)
    (0,    'SQLite historian · data/scada.db', 'One file, six tables. Every run of the orchestrator writes here: sessions, every event, one row per cycle, Alvik telemetry at each mark, system measurements and the KPIs.'),
    (760,  'sessions', 'One row per run of the orchestrator, with its start and end time, its options and the CSV log. Session 5 is the long run: 24 cycles in 25 minutes.'),
    (1120, 'cycles · session 5', 'One row per cycle: cycle time, declared color (ground truth), camera color, bin, grade and step times. Cycles 4–6 are the planned tests: no part (SIN), wrong declaration (ERROR), no part declared red (NO).'),
    (2320, 'kpi · session 5', 'A KPI row is written after every cycle. The OEE starts at 99.6 %, drops to 37 % after the three tests and climbs back to 77.5 %. Performance stays at 100 %: every cycle is under the 55 s ideal cycle.'),
    (3520, 'marks · Alvik telemetry', 'Every blue mark the Alvik confirms is stored with hue, line sensors, distance and battery. Grouped by mark: M4 is always found at 42.5 cm, the M2 stop varies more.'),
    (3920, 'measurements', 'Taken at the start and end of the session: round-trip times to the Arduino, the Alvik and the arm, loop rates, camera frame rate and battery.'),
    (4860, 'events · cycle 4 (no part)', 'Every message of the cycle with its UTC time and source: gate, IR sensors, AGV marks, camera search for 8 s, "no part" alarm, blinking traffic light and the return to M1.'),
]
# fotogramas clave (y de la vista, segundos de pausa)
KEYS = [(0, 8), (760, 6), (1120, 8), (1520, 6), (2320, 7), (2720, 5), (3520, 7), (3920, 7), (4860, 7), (END - (H - BAND) + 40, 0)]
MOVE = 1.6      # s entre fotogramas clave; el último tramo (eventos) va lento
font_h = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 36)
font_t = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 31)

def wrap(text, font, width, d):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) > width and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + [cur]

def ease(x): return x * x * (3 - 2 * x)

ys = []
for i, (y, hold) in enumerate(KEYS):
    ys += [y] * int(hold * FPS)
    if i + 1 < len(KEYS):
        y2 = KEYS[i + 1][0]
        dur = 16 if i + 1 == len(KEYS) - 1 else MOVE
        n = int(dur * FPS)
        f = (lambda x: x) if dur > 5 else ease
        ys += [y + (y2 - y) * f(k / n) for k in range(1, n + 1)]
ys += [KEYS[-1][0]] * int(4 * FPS)

FF = imageio_ffmpeg.get_ffmpeg_exe()
p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                      '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                      'scada_database_tour.mp4'], stdin=subprocess.PIPE)
cache = {}
for k, y in enumerate(ys):
    y = int(round(y))
    fr = page.crop((0, y, W, y + H))
    d = ImageDraw.Draw(fr, 'RGBA')
    cur = max(i for i, s in enumerate(SEC) if s[0] <= y + 260)
    d.rectangle((0, H - BAND, W, H), fill=(20, 24, 28, 235))
    d.rectangle((0, H - BAND, W, H - BAND + 4), fill=(0, 215, 255, 255))
    title, text = SEC[cur][1], SEC[cur][2]
    d.text((40, H - BAND + 18), title, font=font_h, fill=(255, 215, 0))
    for j, ln in enumerate(wrap(text, font_t, W - 80, d)[:3]):
        d.text((40, H - BAND + 64 + j * 36), ln, font=font_t, fill=(255, 255, 255))
    p.stdin.write(fr.tobytes())
p.stdin.close(); p.wait()
print('frames', len(ys), 'seconds', round(len(ys) / FPS, 1))
