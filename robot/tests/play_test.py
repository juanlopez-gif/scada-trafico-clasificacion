"""Prueba pasiva de holgura: el robot NO recibe ordenes de movimiento.

Mientras corre, el usuario empuja suavemente el segmento de la articulacion indicada adelante y atras.
Se registran los angulos cada 0.2 s; el rango (max - min) de cada articulacion indica cuanto cede.
Uso: python3 play_test.py [segundos]
"""
import sys
import time
from pymycobot.mycobot import MyCobot

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 15
mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
rows = []
t0 = time.time()
while time.time() - t0 < secs:
    a = mc.get_angles()
    if a and len(a) == 6:
        rows.append(a)
    time.sleep(0.2)
print(f'muestras={len(rows)}')
for j in range(6):
    col = [r[j] for r in rows]
    print(f'J{j + 1}\tmin={min(col):.2f}\tmax={max(col):.2f}\trango={max(col) - min(col):.2f}')
