"""Modo enseñanza: suelta todos los servos para mover el brazo a mano y muestra los ángulos en directo.

Uso en la Pi:  python3 -u teach.py [segundos]   (por defecto 60 s)
Al terminar (o con Ctrl-C) vuelve a dar fuerza a los servos en la posición donde esté el brazo.
SUJETA EL BRAZO antes de lanzarlo: al soltar los servos cae por su peso.
"""
import sys
import time
from pymycobot.mycobot import MyCobot

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 60
mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)


def read():
    for _ in range(3):
        a = mc.get_angles()
        if a and len(a) == 6:
            return a
        time.sleep(0.1)
    return None


print(f'Soltando todos los servos durante {secs:.0f} s. Mueve el brazo a mano.', flush=True)
mc.release_all_servos()
t0 = time.time()
last = None
try:
    while time.time() - t0 < secs:
        a = read()
        if a:
            last = a
            print(f't={time.time() - t0:5.1f}s  angles={a}', flush=True)
        time.sleep(0.5)
except KeyboardInterrupt:
    pass
finally:
    print('\nVolviendo a dar fuerza a los servos en la posición actual...', flush=True)
    mc.power_on()
    time.sleep(1)
    print('Última posición:', read() or last, flush=True)
