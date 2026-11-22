import time
from pymycobot.mycobot import MyCobot

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)


def trace(label, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        a = mc.get_angles()
        print(f'{label}\tt={time.time() - t0:4.1f}\tJ4={a[3] if a and len(a) == 6 else a}')
        time.sleep(0.25)


print('inicio', mc.get_angles())
mc.send_angle(4, 45, 20)     # aproximacion (objetivo 30 + 15)
trace('sube45', 6)
mc.send_angle(4, 32.2, 20)   # final compensado (30 + 2.2)
trace('baja32.2', 6)
mc.send_angle(4, 2.2, 20)    # volver a 0 compensado (llega desde arriba)
trace('baja2.2', 6)
