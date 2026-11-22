import time
from pymycobot.mycobot import MyCobot

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)


def read_j4():
    for _ in range(5):
        a = mc.get_angles()
        if a and len(a) == 6:
            return a
        time.sleep(0.2)
    return None


print('inicio', read_j4())
targets = [-30, -15, 0, 15, 30, 30, 15, 0, -15, -30]
dirs = ['sube'] * 5 + ['baja'] * 5
# empezar en -30 viniendo desde arriba para que la primera lectura de "sube" sea limpia
mc.send_angle(4, -30, 20)
time.sleep(5)
for t, d in zip(targets, dirs):
    mc.send_angle(4, t, 20)
    time.sleep(3)
    a = read_j4()
    j4 = a[3] if a else None
    err = round(j4 - t, 2) if j4 is not None else None
    print(f'{d}\tobjetivo={t}\tJ4={j4}\terror={err}\tangles={a}')
mc.send_angle(4, 0, 20)
time.sleep(4)
print('final', read_j4())
