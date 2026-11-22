import sys, time
sys.path.insert(0, '/home/pi/scada')
from pymycobot.mycobot import MyCobot
from mycobot_comp import send_angle_comp, read_angles

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
print('inicio', read_angles(mc))
# orden mezclado: obliga a llegar a cada objetivo desde ambos lados
for t in [0, 30, -15, 15, -30, 0]:
    t0 = time.time()
    a = send_angle_comp(mc, 4, t, 20)
    j4 = a[3] if a else None
    err = round(j4 - t, 2) if j4 is not None else None
    print(f'objetivo={t}\tJ4={j4}\terror={err}\tt={time.time() - t0:.1f}s')
print('final', read_angles(mc))
