"""Demo de recogida: cero -> aproximacion -> recogida (bomba) -> aproximacion -> cero -> soltar.

Se ejecuta en la Pi desde ~/scada (necesita mycobot_comp.py, pump.py y poses.json).
Velocidades bajas. Se registra el tiempo y los angulos de cada paso (datos para el KPI de tiempo de ciclo).
"""
import json
import sys
import os
import time
from pymycobot.mycobot import MyCobot
from mycobot_comp import wait_still, read_angles
import pump

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, 'poses.json')))
V_FAST, V_SLOW = 15, 10
SUCTION_S = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5  # segundos de succion antes de subir

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
pump.setup()
t_start = time.time()


def move(name, angles, speed):
    t0 = time.time()
    mc.send_angles(angles, speed)
    a = wait_still(mc, timeout=20)
    err = [round(x - y, 2) for x, y in zip(a, angles)] if a else None
    print(f'{name:<14} t={time.time() - t0:4.1f}s  angles={a}  error={err}', flush=True)
    return a


print('inicio', read_angles(mc), flush=True)
move('home', P['home'], V_FAST)
move('aproximacion', P['pick_approach'], V_FAST)
move('pick', P['pick'], V_SLOW)
pump.pump_on()
print('BOMBA ON', pump.state(), flush=True)
time.sleep(SUCTION_S)
move('subir', P['pick_approach'], V_SLOW)
move('home', P['home'], V_FAST)
pump.release()
print('SOLTAR (valvula 1 s)', pump.state(), flush=True)
print(f'ciclo total {time.time() - t_start:.1f}s', flush=True)
