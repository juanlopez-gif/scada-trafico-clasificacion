"""Servidor del brazo por stdin/stdout. Se ejecuta en la Pi (~/scada) dentro de UNA sola sesion SSH.

Motivo: con arm_move.py cada tramo abria una sesion SSH nueva e inicializaba MyCobot (~2.3 s por tramo).
Aqui el PC abre una sesion al principio del ciclo y manda ordenes linea a linea.

Protocolo (una orden por linea; cada orden termina con una linea OK o ERR):
    move pose:vel[:c] [...]        -> una linea STEP por pose, luego OK  (o ERR <motivo> y se para)
                                      ':c' = esa pose con la compensacion de J4 (send_angles_comp, v4)
    angles                         -> ANGLES [..] y OK
    quit                           -> BYE (sale)
Al arrancar imprime READY. Si se cierra stdin (se corta el SSH), sale.
Las poses vienen de poses.json. Velocidad 1..MAX_SPEED. Aborta el movimiento si no puede leer
los angulos o si el error de alguna articulacion pasa de MAX_ERR_DEG (J4 sin compensar: MAX_ERR_J4_RAW_DEG).
"""
import json
import os
import sys
import time

from pymycobot.mycobot import MyCobot
import mycobot_comp
from mycobot_comp import read_angles, send_angles_comp

# esperas mas cortas tambien dentro de la compensacion de J4 (por defecto 0.6 / 0.4 s)
mycobot_comp.WAIT_START_S = 0.4
mycobot_comp.WAIT_PERIOD_S = 0.25

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, 'poses.json')))
MAX_SPEED = 30
MAX_ERR_DEG = 5.0
# J4 sin compensar tiene un error sistematico medido de hasta -4.6 deg (servo sin termino integral):
# en los pasos sin ':c' su limite es mayor para no abortar la subida con la pieza sujeta.
MAX_ERR_J4_RAW_DEG = 7.0


def check_error(err, comp):
    """Devuelve el motivo de aborto o None. err = lista de 6 errores (grados)."""
    for i, e in enumerate(err):
        lim = MAX_ERR_J4_RAW_DEG if (i == 3 and not comp) else MAX_ERR_DEG
        if abs(e) > lim:
            return f'J{i + 1} error {e} > {lim} grados'
    return None


def say(msg):
    print(msg, flush=True)


def settle(mc, timeout=20.0, tol=0.3, period=0.25):
    """Como wait_still, pero sondeando cada 0.25 s (antes 0.4 s) para cerrar antes cada tramo."""
    time.sleep(0.4)  # dar tiempo a que el movimiento arranque
    t0 = time.time()
    prev = read_angles(mc)
    while time.time() - t0 < timeout:
        time.sleep(period)
        cur = read_angles(mc)
        if prev and cur and max(abs(p - c) for p, c in zip(prev, cur)) < tol:
            return cur
        prev = cur
    return None


def parse(tokens):
    steps = []
    for tok in tokens:
        fields = tok.split(':')
        name = fields[0]
        sp = fields[1] if len(fields) > 1 else ''
        comp = len(fields) > 2 and fields[2] == 'c'
        if len(fields) > 3 or (len(fields) == 3 and not comp):
            raise ValueError(f'paso mal formado: {tok}')
        if name not in P or name.startswith('_'):
            raise ValueError(f'pose desconocida: {name}')
        speed = int(sp) if sp else 10
        if not 1 <= speed <= MAX_SPEED:
            raise ValueError(f'velocidad fuera de 1..{MAX_SPEED}: {speed}')
        steps.append((name, speed, comp))
    if not steps:
        raise ValueError('move sin poses')
    return steps


def do_move(mc, tokens):
    for name, speed, comp in parse(tokens):
        target = P[name]
        t0 = time.time()
        if comp:
            a = send_angles_comp(mc, target, speed, timeout=20.0)
        else:
            mc.send_angles(target, speed)
            a = settle(mc)
        if not a:
            raise RuntimeError(f'{name}: no se pueden leer los angulos')
        err = [round(x - y, 2) for x, y in zip(a, target)]
        tag = name + ('(comp)' if comp else '')
        say(f'STEP {tag:<14} t={time.time() - t0:4.1f}s  angles={a}  error={err}')
        why = check_error(err, comp)
        if why:
            raise RuntimeError(f'{name}: {why}')


def main():
    mc = MyCobot('/dev/ttyAMA0', 1000000)
    time.sleep(0.5)
    say(f'READY {read_angles(mc)}')
    for line in sys.stdin:
        # PowerShell 5.1 antepone un BOM UTF-8 a la primera linea (llega como ﻿ o como bytes sueltos
        # segun la codificacion de stdin): las ordenes son ASCII, asi que se descarta todo lo demas.
        parts = ''.join(ch for ch in line if ord(ch) < 128).split()
        if not parts:
            continue
        cmd, args = parts[0], parts[1:]
        try:
            if cmd == 'move':
                do_move(mc, args)
            elif cmd == 'angles':
                say(f'ANGLES {read_angles(mc)}')
            elif cmd == 'quit':
                say('BYE')
                return
            else:
                raise ValueError(f'orden desconocida: {cmd}')
            say('OK')
        except Exception as e:  # se informa al PC y se sigue escuchando
            say(f'ERR {e}')


if __name__ == '__main__':
    main()
