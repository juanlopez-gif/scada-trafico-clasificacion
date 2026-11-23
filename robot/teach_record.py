"""Enseñanza con grabación: suelta los servos y graba la posición del brazo cada vez que se pulsa ESPACIO.

Uso (en la Pi, desde el PC con una terminal remota para que lleguen las teclas):
    ssh -t ... "python3 -u ~/scada/teach_record.py nombre1 nombre2 ..."
Teclas:
    ESPACIO  graba la posición actual con el siguiente nombre de la lista (si se acaba la lista: p1, p2, ...)
    u        borra la última grabación
    q        termina (también Ctrl-C)
Cada grabación se guarda al momento en ~/scada/taught/teach_<fecha>.json (ángulos y coordenadas),
así que no se pierde nada si se corta la sesión. Al terminar vuelve a dar fuerza a los servos
en la posición donde esté el brazo.
SUJETA EL BRAZO al empezar: al soltar los servos cae por su peso (hay 5 s de aviso).
"""
import json
import os
import select
import sys
import termios
import time
import tty
from datetime import datetime

from pymycobot.mycobot import MyCobot

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, 'taught')
names = sys.argv[1:]
os.makedirs(OUT_DIR, exist_ok=True)
STAMP = f'{datetime.utcnow():%Y%m%d_%H%M%S}'
out_path = os.path.join(OUT_DIR, f'teach_{STAMP}.json')
records = []


def say(msg):
    # en modo raw el salto de linea necesita \r
    sys.stdout.write(msg.replace('\n', '\r\n') + '\r\n')
    sys.stdout.flush()


def read(mc, key='angles'):
    f = mc.get_angles if key == 'angles' else mc.get_coords
    for _ in range(5):
        a = f()
        if a and len(a) == 6:
            return a
        time.sleep(0.1)
    return None


def save():
    with open(out_path, 'w') as fh:
        json.dump({'utc_inicio': STAMP, 'poses': records}, fh, indent=2)


def next_name():
    i = len(records)
    return names[i] if i < len(names) else f'p{i + 1 - len(names)}'


mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
print('Nombres a grabar, en orden:', ', '.join(names) if names else '(automaticos p1, p2, ...)', flush=True)
print('SUJETA EL BRAZO: se sueltan los servos en 5 s...', flush=True)
for s in range(5, 0, -1):
    print(f'  {s}...', flush=True)
    time.sleep(1)
mc.release_all_servos()

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)
tty.setcbreak(fd)
try:
    say('Servos sueltos. ESPACIO = grabar, u = borrar la ultima, q = terminar.')
    say(f'Siguiente: {next_name()}')
    last_print = 0
    while True:
        r, _, _ = select.select([sys.stdin], [], [], 0.2)
        if r:
            k = sys.stdin.read(1)
            if k == ' ':
                a, c = read(mc), read(mc, 'coords')
                if not a:
                    say('  !! no se pudieron leer los angulos: no se graba, vuelve a pulsar')
                    continue
                rec = {'name': next_name(), 'angles': a, 'coords': c, 'utc': datetime.utcnow().isoformat(timespec='seconds')}
                records.append(rec)
                save()
                say(f'  GRABADO {rec["name"]}: angles={a}  coords={c}')
                say(f'Siguiente: {next_name()}')
            elif k == 'u' and records:
                gone = records.pop()
                save()
                say(f'  borrado {gone["name"]}. Siguiente: {next_name()}')
            elif k in ('q', 'Q'):
                break
        elif time.time() - last_print > 1.0:
            a = read(mc)
            if a:
                sys.stdout.write(f'\r  ahora: {a}        ')
                sys.stdout.flush()
            last_print = time.time()
except KeyboardInterrupt:
    pass
finally:
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    print('\nVolviendo a dar fuerza a los servos en la posicion actual...', flush=True)
    mc.power_on()
    time.sleep(1)
    print(f'{len(records)} posiciones guardadas en {out_path}', flush=True)
    for rec in records:
        print(f'  {rec["name"]}: {rec["angles"]}', flush=True)
