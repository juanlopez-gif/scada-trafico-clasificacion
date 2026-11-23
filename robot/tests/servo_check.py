"""Diagnostico del bus de servos (no mueve el brazo).

Cuando get_angles() devuelve [] de forma continua, dice que articulacion no responde:
lee el encoder de cada servo N veces y un registro de datos (direccion 21) de cada uno.
Uso (en la Pi, ~/scada):  python3 servo_check.py [N]
"""
import sys
import time
from pymycobot.mycobot import MyCobot

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
print('get_angles:', mc.get_angles())
ok = {j: 0 for j in range(1, 7)}
last = {}
for _ in range(N):
    for j in range(1, 7):
        e = mc.get_encoder(j)
        if e:
            ok[j] += 1
            last[j] = e
        time.sleep(0.05)
for j in range(1, 7):
    print(f'J{j}: encoder bueno {ok[j]}/{N}  ultimo={last.get(j)}  dir21={mc.get_servo_data(j, 21)}')
bad = [j for j in ok if ok[j] < N]
print('FALLAN:', bad if bad else 'ninguna')
