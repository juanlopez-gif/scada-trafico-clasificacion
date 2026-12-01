# Subtítulos ASS a partir de las horas reales de la base de datos (sesión 5).
import datetime as dt
OFF_PHONE = float(open('offsets.txt').read().split()[1])           # video_t(móvil) = db_t - T0 + OFF_PHONE
T0 = dt.datetime(2026, 11, 30, 23, 57, 11, tzinfo=dt.timezone.utc)
END = 267.4
def tl(hms, day=30):
    h, m, s = hms.split(':'); s = float(s)
    t = dt.datetime(2026, 11, day, int(h), int(m), int(s), int(round((s % 1) * 1e6)), tzinfo=dt.timezone.utc)
    return (t - T0).total_seconds() + OFF_PHONE
D1 = lambda x: tl(x, 30); D2 = lambda x: tl(x, 1) if False else None
def t_(x):  # horas después de medianoche UTC son del día 1 de diciembre
    if x.startswith('00:'):
        h, m, s = x.split(':'); s = float(s)
        t = dt.datetime(2026, 12, 1, 0, int(m), int(s), int(round((s % 1) * 1e6)), tzinfo=dt.timezone.utc)
        return (t - T0).total_seconds() + OFF_PHONE
    return tl(x)
# (hora UTC del evento en la base de datos, cabecera, texto)
C2 = 'Cycle 2 · red part · declared RED'
C3 = 'Cycle 3 · green part · declared GREEN'
C4 = 'Cycle 4 · TEST: no part on the AGV'
C5 = 'Cycle 5 · TEST: green part declared RED'
EV = [
 ('23:57:12.84', 'Session 5 · cycle 1 already done', 'The AGV waits at M1 with a red part. The operator declares the real color (ground truth) with "Start cycle · RED part" in the HMI.'),
 ('23:57:19.57', C2, 'Start. The Alvik follows the black line from M1 to M2.'),
 ('23:57:24.76', C2, 'IR-A detects the AGV: the gate opens at once (light yellow while it moves, green when open).'),
 ('23:57:27.81', C2, '3 s after the detection the PC orders the AGV to move. It crosses the gate and M3 without stopping.'),
 ('23:57:33.89', C2, 'IR-B saw the AGV pass: 1 s later the gate closes (yellow, then red).'),
 ('23:57:38.94', C2, 'The AGV stops at M4. The camera reads the color inside the ROI: RED in 0.35 s. It matches the declared color.'),
 ('23:57:45.96', C2, 'The myCobot reaches the part and the vacuum pump turns on: the suction cup holds the part for 1.5 s.'),
 ('23:57:50.04', C2, 'The part is lifted: the AGV turns 180° and starts the return trip while the arm places the part in the BLUE bin.'),
 ('23:57:55.23', C2, 'Return trip: IR-B opens the gate. The AGV waits 3 s at M3, then crosses.'),
 ('23:58:02.56', C2, 'IR-A sees the AGV pass and the gate closes 1 s later.'),
 ('23:58:11.14', C2, 'Back at M1. Cycle time 53.7 s. The cycle and the KPIs are stored in SQLite and shown in the HMI.'),
 ('23:58:22.89', 'Maintenance test from the HMI', 'While the AGV waits at M1 the operator opens and closes the gate from the HMI.'),
 ('23:58:29.78', C3, 'The operator declares GREEN and starts the cycle. Same route: M1 → M2 → gate → M4.'),
 ('23:58:49.11', C3, 'At M4 the camera reads GREEN (67 % of the ROI) in 0.8 s: correct.'),
 ('23:58:56.73', C3, 'The arm reaches the green part and the vacuum turns on.'),
 ('23:59:01.23', C3, 'The AGV leaves as soon as the part is lifted; the arm places it in the YELLOW bin.'),
 ('23:59:22.20', C3, 'Back at M1. Cycle time 54.6 s. 3 good cycles out of 3.'),
 ('23:59:27.85', C4, 'The operator starts a cycle with NO part and color not declared.'),
 ('23:59:47.13', C4, 'At M4 the camera looks for a red or green part inside the ROI for up to 8 s…'),
 ('23:59:55.24', C4, 'NO PART: alarm in the HMI, no pick. The three traffic-light LEDs start to blink and the AGV goes back to M1.'),
 ('00:00:16.44', C4, 'Back at M1. The cycle is recorded as "no part". The LEDs keep blinking until the next cycle starts.'),
 ('00:00:34.75', C5, 'A GREEN part is loaded but the operator declares RED on purpose. Starting the cycle stops the blinking.'),
 ('00:00:54.66', C5, 'The camera reads GREEN. The PC records a classification ERROR: declared red, camera green.'),
 ('00:01:01.29', C5, 'The arm follows the camera, so the part still goes to the correct bin for its real color (yellow).'),
 ('00:01:05.79', C5, 'The AGV returns while the arm places the green part in the YELLOW bin.'),
 ('00:01:26.83', C5, 'Back at M1. The two test cycles lower the quality and the OEE shown in the HMI. The session went on to 24 cycles.'),
]
def ts(x):
    x = max(0.0, x); h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f'{h}:{m:02d}:{s:05.2f}'
hdr = r"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Head,Arial,38,&H0000D7FF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,640,30,690,1
Style: Text,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,640,40,750,1
Style: Label,Arial,24,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,3,6,0,7,14,0,14,1
Style: Clock,Arial,26,&H00B0B0B0,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,3,0,30,24,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
out = [hdr]
times = [t_(e[0]) for e in EV] + [END]
for i, (h, head, text) in enumerate(EV):
    a, b = times[i], times[i + 1]
    out.append(f'Dialogue: 0,{ts(a)},{ts(b)},Head,,0,0,0,,{head}\n')
    out.append(f'Dialogue: 0,{ts(a)},{ts(b)},Text,,0,0,0,,{text}\n')
out.append(f'Dialogue: 0,{ts(0)},{ts(END)},Label,,14,0,14,,Phone camera\n')
out.append(f'Dialogue: 0,{ts(0)},{ts(END)},Label,,622,0,14,,HMI on the PC (screen capture)\n')
# reloj de la línea (hora local del PC, UTC-5) cada segundo
base = T0 - dt.timedelta(hours=5)
for k in range(int(END)):
    t = base + dt.timedelta(seconds=k - OFF_PHONE)
    out.append(f'Dialogue: 0,{ts(k)},{ts(k+1)},Clock,,0,0,0,,Line time {t:%H:%M:%S} · synchronized with the historian\n')
open('captions.ass', 'w', encoding='utf-8').write(''.join(out))
for i, e in enumerate(EV): print(round(times[i], 1), e[1][:10], e[2][:50])
