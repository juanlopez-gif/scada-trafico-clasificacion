"""Mueve el brazo por una lista de poses de poses.json y termina. Se ejecuta en la Pi (~/scada).

Lo llama el PC (arduino/tools/pick_pc.ps1), que coordina el brazo con el vacio del Arduino:
el PC lanza un tramo de movimiento, espera a que acabe y luego manda la orden al Arduino.

Uso:
    python3 arm_move.py home:15 pick_approach:15 pick:10     # pose:velocidad
    python3 arm_move.py --dry-run home pick                   # solo lee angulos, no mueve

Codigos de salida: 0 = todo bien; 2 = fallo de lectura o error > MAX_ERR_DEG (se para ahi,
sin seguir con las demas poses); 3 = argumentos o pose desconocida.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, 'poses.json')))
DEFAULT_SPEED = 10
MAX_SPEED = 30
MAX_ERR_DEG = 5.0


def parse(args):
    steps = []
    for a in args:
        name, _, sp = a.partition(':')
        if name not in P or name.startswith('_'):
            print(f'ERROR pose desconocida: {name}', flush=True)
            sys.exit(3)
        speed = int(sp) if sp else DEFAULT_SPEED
        if not 1 <= speed <= MAX_SPEED:
            print(f'ERROR velocidad fuera de 1..{MAX_SPEED}: {speed}', flush=True)
            sys.exit(3)
        steps.append((name, speed))
    return steps


def main():
    args = sys.argv[1:]
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    steps = parse(args)
    if not steps:
        print(__doc__)
        sys.exit(3)

    from pymycobot.mycobot import MyCobot
    from mycobot_comp import wait_still, read_angles
    mc = MyCobot('/dev/ttyAMA0', 1000000)
    time.sleep(0.5)
    print('inicio', read_angles(mc), flush=True)

    for name, speed in steps:
        target = P[name]
        if dry:
            print(f'(dry-run) {name:<14} v={speed} -> {target}', flush=True)
            continue
        t0 = time.time()
        mc.send_angles(target, speed)
        a = wait_still(mc, timeout=20)
        if not a:
            print(f'ABORTO {name}: no se pueden leer los angulos', flush=True)
            sys.exit(2)
        err = [round(x - y, 2) for x, y in zip(a, target)]
        print(f'{name:<14} t={time.time() - t0:4.1f}s  angles={a}  error={err}', flush=True)
        if max(abs(e) for e in err) > MAX_ERR_DEG:
            print(f'ABORTO {name}: error > {MAX_ERR_DEG} grados', flush=True)
            sys.exit(2)


if __name__ == '__main__':
    main()
