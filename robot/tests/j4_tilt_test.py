"""Error de J4 con el brazo inclinado, sin compensar (raw) y con la compensacion v4 (comp).

La compensacion v4 (mycobot_comp.py) solo se valido con el brazo vertical. Aqui se repite el
barrido de J4 en posturas inclinadas, donde la carga sobre J4 es distinta.

Uso (en la Pi, ~/scada):
    python3 -u j4_tilt_test.py <postura> <raw|comp>
Posturas:
    mid       J2=-45 (brazo a medio inclinar), J4 en 0, 30, -15, 15, -30, 0
    approach  pose pick_approach (J2=-75, la de la recogida), J4 en 0, 15, -10, 10, -15, 0 (amplitud menor:
              cerca de la mesa)
Va a la postura a velocidad 15, barre J4 a velocidad 20 y vuelve al cero.
"""
import json
import os
import sys
import time

sys.path.insert(0, '/home/pi/scada')
from pymycobot.mycobot import MyCobot
from mycobot_comp import send_angle_comp, wait_still, read_angles

HERE = '/home/pi/scada'
P = json.load(open(os.path.join(HERE, 'poses.json')))
POSTURES = {
    'mid': ([0, -45, 0, 0, 0, 0], [0, 30, -15, 15, -30, 0]),
    'approach': (P['pick_approach'][:3] + [0] + P['pick_approach'][4:], [0, 15, -10, 10, -15, 0]),
}
V_POSE, V_J4 = 15, 20

if len(sys.argv) != 3 or sys.argv[1] not in POSTURES or sys.argv[2] not in ('raw', 'comp'):
    print(__doc__)
    sys.exit(3)
posture, mode = sys.argv[1], sys.argv[2]
base, targets = POSTURES[posture]

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
print(f'postura={posture} modo={mode} base={base}', flush=True)
print('inicio', read_angles(mc), flush=True)
mc.send_angles(base, V_POSE)
a = wait_still(mc, timeout=20)
print('en postura', a, flush=True)
if not a:
    print('ABORTO: no se pueden leer los angulos', flush=True)
    sys.exit(2)

errs = []
for t in targets:
    t0 = time.time()
    if mode == 'comp':
        a = send_angle_comp(mc, 4, t, V_J4)
    else:
        mc.send_angle(4, t, V_J4)
        a = wait_still(mc)
    if not a:
        print(f'objetivo={t}\tsin lectura', flush=True)
        continue
    e = round(a[3] - t, 2)
    errs.append(e)
    others = max(abs(x - y) for i, (x, y) in enumerate(zip(a, base)) if i != 3)
    print(f'objetivo={t:>4}\tJ4={a[3]:>7}\terror={e:>6}\tmax_desvio_otras={others:.2f}\tt={time.time() - t0:.1f}s', flush=True)

if errs:
    print(f'RESUMEN {posture}/{mode}: error medio {sum(errs) / len(errs):.2f}  |medio| {sum(map(abs, errs)) / len(errs):.2f}  '
          f'max |error| {max(map(abs, errs)):.2f}  n={len(errs)}', flush=True)
mc.send_angles([0, 0, 0, 0, 0, 0], V_POSE)
print('final (cero)', wait_still(mc, timeout=20), flush=True)
