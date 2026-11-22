"""Barrido de una articulacion sin compensar: mide el error de posicionado al subir y al bajar.

Uso en la Pi:  python3 joint_sweep.py <articulacion 1..6> [amplitud_grados] [velocidad]
Desde el PC:   Get-Content robot\\tests\\joint_sweep.py | ssh ... "python3 - 3 30 20"
El resto del brazo no se mueve. Al final la articulacion vuelve a 0.
"""
import sys
import time
from pymycobot.mycobot import MyCobot

joint = int(sys.argv[1]) if len(sys.argv) > 1 else 3
amp = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
speed = int(sys.argv[3]) if len(sys.argv) > 3 else 20
assert 1 <= joint <= 6 and 0 < amp <= 45 and 1 <= speed <= 30

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)


def read():
    for _ in range(5):
        a = mc.get_angles()
        if a and len(a) == 6:
            return a
        time.sleep(0.2)
    return None


steps = [-amp, -amp / 2, 0, amp / 2, amp]
print(f'J{joint} amplitud={amp} vel={speed} inicio={read()}')
mc.send_angle(joint, -amp, speed)
time.sleep(5)
for d, seq in (('sube', steps), ('baja', steps[::-1])):
    for t in seq:
        mc.send_angle(joint, t, speed)
        time.sleep(3)
        a = read()
        v = a[joint - 1] if a else None
        err = round(v - t, 2) if v is not None else None
        print(f'{d}\tobjetivo={t:+.1f}\tJ{joint}={v}\terror={err}\tangles={a}')
mc.send_angle(joint, 0, speed)
time.sleep(4)
print('final', read())
