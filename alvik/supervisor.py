"""Supervisor del Alvik por WiFi (se ejecuta en el PC). Solo usa la biblioteca estandar de Python.

Manda UNA orden cada vez al robot (firmware alvik/alvik_wifi_agv) y espera a que confirme que la ha terminado
antes de mandar la siguiente, igual que el supervisor del proyecto agv_alvik_microros pero sobre TCP:
    FOLLOW      -> espera DETECTED BLUE
    MOVE <cm>   -> espera MOVE COMPLETE
    TURN <deg>  -> espera TURN COMPLETE
    ROTATE_180  -> espera ROTATE_180 COMPLETE
Cualquier STOPPED <motivo> o ERROR <texto> detiene la secuencia. Manda PING cada segundo: si el PC deja de
hablar, el robot se para solo (NO_LINK). Con Ctrl-C manda STOP.

Uso (el PC tiene que estar en la misma WiFi que el robot):
    python alvik/supervisor.py follow                 # avanza siguiendo la linea hasta el azul
    python alvik/supervisor.py stop | status
    python alvik/supervisor.py run "FOLLOW" "MOVE 5" "TURN 90"     # secuencia de ordenes
    python alvik/supervisor.py run --file ruta.json   # lista JSON de ordenes
    python alvik/supervisor.py console                # escribir ordenes a mano
    python alvik/supervisor.py ruta                   # ida y vuelta entre 4 marcas azules, ENTER para avanzar
    python alvik/supervisor.py ruta --auto 10         # 10 vueltas automaticas (pausa --pause 2 s en cada marca)
Opciones: --host alvik.local (o la IP que da el robot por USB), --port 5000.
Todo lo enviado y recibido se guarda con la hora del PC (UTC) en alvik/logs/agv_<fecha>.csv.
"""
import argparse
import csv
import json
import os
import queue
import socket
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
COMPLETION = {
    'FOLLOW': 'DETECTED BLUE',
    'MOVE': 'MOVE COMPLETE',
    'TURN': 'TURN COMPLETE',
    'ROTATE_180': 'ROTATE_180 COMPLETE',
}
TIMEOUTS = {'FOLLOW': 70, 'MOVE': 20, 'TURN': 20, 'ROTATE_180': 20}


def now():
    return datetime.now(timezone.utc)


class Alvik:
    def __init__(self, host, port, log_path, verbose_hb=False):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.settimeout(0.2)
        self.rx = queue.Queue()
        self.trace = []
        self.alive = True
        self.verbose_hb = verbose_hb
        self.lock = threading.Lock()
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        self.log_f = open(log_path, 'a', newline='', encoding='utf-8')
        self.log = csv.writer(self.log_f)
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._pinger, daemon=True).start()

    def _record(self, direction, msg):
        t = now()
        with self.lock:
            self.log.writerow([t.isoformat(timespec='milliseconds'), direction, msg])
            self.log_f.flush()
        if direction == 'RX' and (msg.startswith('HB') or msg == 'PONG') and not self.verbose_hb:
            return
        if direction == 'TX' and msg == 'PING':
            return
        print(f'{t.astimezone():%H:%M:%S.%f}'[:-3] + f'  {"<<" if direction == "RX" else ">>"} {msg}', flush=True)

    def _reader(self):
        buf = b''
        while self.alive:
            try:
                data = self.sock.recv(1024)
                if not data:
                    self.rx.put(None)
                    break
                buf += data
                while b'\n' in buf:
                    line, buf = buf.split(b'\n', 1)
                    msg = line.decode(errors='replace').strip()
                    if msg:
                        self._record('RX', msg)
                        self.rx.put(msg)
            except socket.timeout:
                continue
            except OSError:
                self.rx.put(None)
                break

    def _pinger(self):
        while self.alive:
            time.sleep(1.0)
            try:
                self.send('PING')
            except OSError:
                break

    def send(self, msg):
        self.sock.sendall((msg + '\n').encode())
        self._record('TX', msg)

    def wait_for(self, done, timeout):
        """Espera la linea 'done'. Devuelve (True, linea) o (False, motivo). Guarda lo recibido en self.trace."""
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = self.rx.get(timeout=0.2)
            except queue.Empty:
                continue
            if msg is None:
                return False, 'conexion cerrada por el robot'
            self.trace.append(msg)
            if msg == done:
                return True, msg
            if msg.startswith('STOPPED') or msg.startswith('ERROR'):
                return False, msg
        return False, f'sin respuesta en {timeout} s'

    def get_status(self, timeout=1.5):
        """Pide STATUS y devuelve sus campos como diccionario (vacio si no llega)."""
        self.send('STATUS')
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = self.rx.get(timeout=0.2)
            except queue.Empty:
                continue
            if msg is None:
                break
            self.trace.append(msg)
            if msg.startswith('STATUS '):
                return dict(t.split('=', 1) for t in msg.split()[1:] if '=' in t)
        return {}

    def command(self, cmd):
        """Manda una orden de movimiento y espera a que termine (y a que el robot quede IDLE)."""
        name = cmd.split()[0].upper()
        self.trace = []
        if name not in COMPLETION:
            raise ValueError(f'orden desconocida: {cmd}')
        self.send(cmd)
        ok, why = self.wait_for('ACK ' + name, 3)
        if not ok:
            return False, why
        ok, why = self.wait_for(COMPLETION[name], TIMEOUTS[name])
        if ok:
            self.wait_for('IDLE', 2)
        return ok, why

    def close(self):
        self.alive = False
        try:
            self.sock.close()
        finally:
            self.log_f.close()


def run_sequence(robot, steps):
    t0 = time.time()
    for i, step in enumerate(steps, 1):
        print(f'--- paso {i}/{len(steps)}: {step}', flush=True)
        ts = time.time()
        ok, why = robot.command(step)
        print(f'    {"OK" if ok else "FALLO"} ({why}) en {time.time() - ts:.1f} s', flush=True)
        if not ok:
            print('Secuencia detenida.', flush=True)
            return False
    print(f'Secuencia completa en {time.time() - t0:.1f} s', flush=True)
    return True


ROUTE_FIELDS = ['evento', 'n', 'utc_inicio', 'utc_fin', 'duracion_s', 'desde', 'hasta', 'sentido', 'resultado', 'motivo',
                'cruce_cm', 'h', 's', 'v', 'azul', 'linea_l', 'linea_c', 'linea_r', 'bateria']


class RouteLog:
    """Un registro por tramo (FOLLOW entre marcas) y por giro, en alvik/logs/ruta_<fecha_hora>.csv."""

    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.f = open(path, 'w', newline='', encoding='utf-8')
        self.w = csv.DictWriter(self.f, fieldnames=ROUTE_FIELDS)
        self.w.writeheader()
        self.rows = []

    def add(self, **row):
        full = {k: row.get(k, '') for k in ROUTE_FIELDS}
        self.w.writerow(full)
        self.f.flush()
        self.rows.append(full)

    def summary(self):
        legs = [r for r in self.rows if r['evento'] == 'TRAMO']
        turns = [r for r in self.rows if r['evento'] == 'GIRO']
        if not legs and not turns:
            return
        print(f'\nRESUMEN ({self.path})')
        ok = [r for r in legs if r['resultado'] == 'OK']
        print(f'  tramos: {len(legs)}  llegadas a marca: {len(ok)}  fallos: {len(legs) - len(ok)}')
        seg = {}
        for r in ok:
            seg.setdefault(f"{r['desde']}->{r['hasta']}", []).append(float(r['duracion_s']))
        for k in sorted(seg):
            v = seg[k]
            print(f'  {k}: n={len(v)}  media {sum(v) / len(v):.2f} s  min {min(v):.2f}  max {max(v):.2f}')
        cr = [float(r['cruce_cm']) for r in ok if r['cruce_cm'] != '']
        if cr:
            print(f'  cruce recto sobre la marca hasta ver azul: n={len(cr)}  media {sum(cr) / len(cr):.1f} cm  max {max(cr):.1f} cm')
        hs = [float(r['h']) for r in ok if r['h'] != '']
        if hs:
            az = sum(1 for r in ok if r['azul'] == '1')
            print(f'  color parado en la marca: H {min(hs):.0f}-{max(hs):.0f}  azul confirmado {az}/{len(ok)}')
        for r in legs:
            if r['resultado'] != 'OK':
                print(f"  fallo tramo {r['n']} ({r['desde']}->{r['hasta']}): {r['motivo']}")
        okt = [float(r['duracion_s']) for r in turns if r['resultado'] == 'OK']
        if turns:
            print(f'  giros 180: {len(turns)}  OK {len(okt)}' + (f'  media {sum(okt) / len(okt):.2f} s' if okt else ''))

    def close(self):
        self.f.close()


def route(robot, marks, start_mark, auto_laps=0, pause_s=2.0):
    """Ruta de ida y vuelta entre marcas azules.

    El robot empieza parado en la marca start_mark (1 = inicial) mirando hacia la marca 2. Cada avance (FOLLOW,
    ignorando el azul de la marca de salida en los primeros cm) termina en la siguiente marca. En la ultima marca
    y al volver a la 1 gira 180 grados solo.
    Manual (por defecto):  ENTER = avanzar   s = parar   e = estado   p N = fijar marca actual   q = salir
    Automatico (auto_laps > 0): hace auto_laps vueltas completas (1 -> marks -> 1) con pause_s segundos en cada
    marca; se detiene al primer fallo. Ctrl-C: STOP.
    Cada tramo y cada giro se guardan en alvik/logs/ruta_<fecha_hora>.csv (tiempos con la hora del PC y lectura de
    color y de linea parado sobre la marca de llegada).
    """
    pos, d = start_mark, 1 if start_mark < marks else -1
    log = RouteLog(os.path.join(HERE, 'logs', f'ruta_{now():%Y%m%d_%H%M%S}.csv'))
    counter = {'tramo': 0, 'giro': 0}

    def where():
        return f'marca {pos} de {marks}, sentido {"ida (hacia la " + str(marks) + ")" if d > 0 else "vuelta (hacia la 1)"}'

    def stamp(t):
        return t.isoformat(timespec='milliseconds')

    def turn():
        nonlocal d
        print('   extremo de la ruta: giro 180 grados')
        counter['giro'] += 1
        t0 = now()
        ok, why = robot.command('ROTATE_180')
        t1 = now()
        log.add(evento='GIRO', n=counter['giro'], utc_inicio=stamp(t0), utc_fin=stamp(t1),
                duracion_s=f'{(t1 - t0).total_seconds():.2f}', desde=pos, hasta=pos,
                sentido='ida' if d > 0 else 'vuelta', resultado='OK' if ok else 'FALLO', motivo='' if ok else why)
        if not ok:
            print(f'   FALLO en el giro: {why}. El siguiente avance reintenta el giro.')
            return False
        d = -d
        return True

    def advance():
        """Un tramo hasta la siguiente marca (con el giro si toca). Devuelve True si llego."""
        nonlocal pos
        if (pos == marks and d > 0) or (pos == 1 and d < 0):
            if not turn():
                return False
            print('   ' + where())
        target = pos + d
        counter['tramo'] += 1
        t0 = now()
        try:
            ok, why = robot.command('FOLLOW')
        except KeyboardInterrupt:
            robot.send('STOP')
            robot.wait_for('IDLE', 2)
            ok, why = False, 'Ctrl-C'
        t1 = now()
        coast = ''
        for m in robot.trace:
            if m.startswith('INFO marca cruzada recto'):
                coast = m.split()[4]
        st = robot.get_status() if ok else {}
        hsv = st.get('hsv', ',,').split(',')
        line = st.get('line', ',,').split(',')
        log.add(evento='TRAMO', n=counter['tramo'], utc_inicio=stamp(t0), utc_fin=stamp(t1),
                duracion_s=f'{(t1 - t0).total_seconds():.2f}', desde=pos, hasta=target,
                sentido='ida' if d > 0 else 'vuelta', resultado='OK' if ok else 'FALLO', motivo='' if ok else why,
                cruce_cm=coast, h=hsv[0], s=hsv[1], v=hsv[2], azul=st.get('blue', ''),
                linea_l=line[0], linea_c=line[1], linea_r=line[2], bateria=st.get('batt', '').rstrip('%'))
        if not ok:
            print(f'   FALLO: {why}. El robot no llego a la marca {target}.')
            return False
        pos = target
        print(f'   llegada a la marca {pos} en {(t1 - t0).total_seconds():.1f} s'
              + (f' (cruzo {coast} cm recto)' if coast else '') + f'  color H={hsv[0]} azul={st.get("blue", "?")}')
        if pos == marks or pos == 1:
            turn()
        print('   ' + where())
        return True

    print(f'RUTA de {marks} marcas. Ahora en {where()}. Registro: {log.path}')
    try:
        if auto_laps > 0:
            legs = auto_laps * 2 * (marks - 1)
            print(f'AUTOMATICO: {auto_laps} vueltas = {legs} tramos, pausa {pause_s} s en cada marca. Ctrl-C para parar.')
            for i in range(legs):
                print(f'--- tramo {i + 1}/{legs}')
                if not advance():
                    print('Ruta automatica detenida por el fallo.')
                    break
                time.sleep(pause_s)
            return
        print('ENTER = avanzar a la siguiente marca | s = parar | e = estado | p N = estoy en la marca N | q = salir')
        while True:
            try:
                line = input('> ').strip().lower()
            except EOFError:
                break
            if line in ('q', 'quit', 'salir'):
                break
            if line == 's':
                robot.send('STOP')
                robot.wait_for('IDLE', 2)
                continue
            if line == 'e':
                print('   ' + where())
                robot.send('STATUS')
                robot.wait_for('__nunca__', 0.6)
                continue
            if line.startswith('p'):
                try:
                    n = int(line[1:].strip())
                    assert 1 <= n <= marks
                except (ValueError, AssertionError):
                    print(f'   uso: p N  (N de 1 a {marks})')
                    continue
                pos = n
                d = 1 if pos < marks else -1 if pos == marks else d
                print('   ' + where())
                continue
            if line != '':
                print('   tecla no valida')
                continue
            advance()
    finally:
        log.summary()
        log.close()


def console(robot):
    print('Consola: escribe ordenes (FOLLOW, MOVE 5, TURN 90, ROTATE_180, STOP, STATUS, SPEED 15). Vacio o "q" para salir.')
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip().lower() in ('', 'q', 'quit', 'exit'):
            break
        robot.send(line.strip())


def main():
    ap = argparse.ArgumentParser(description='Supervisor del Alvik por WiFi')
    ap.add_argument('action', choices=['follow', 'stop', 'status', 'run', 'console', 'ruta'])
    ap.add_argument('steps', nargs='*', help='ordenes para "run"')
    ap.add_argument('--file', help='JSON con la lista de ordenes para "run"')
    ap.add_argument('--host', default='alvik.local')
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--hb', action='store_true', help='mostrar tambien los HB del robot')
    ap.add_argument('--marks', type=int, default=4, help='marcas azules de la ruta (ruta)')
    ap.add_argument('--start', type=int, default=1, help='marca en la que empieza el robot (ruta)')
    ap.add_argument('--auto', type=int, default=0, help='ruta automatica: numero de vueltas completas (ida y vuelta)')
    ap.add_argument('--pause', type=float, default=2.0, help='ruta automatica: segundos parado en cada marca')
    a = ap.parse_args()

    log_path = os.path.join(HERE, 'logs', f'agv_{now():%Y%m%d}.csv')
    try:
        robot = Alvik(a.host, a.port, log_path, a.hb)
    except OSError as e:
        print(f'No puedo conectar con {a.host}:{a.port} ({e}). Esta el PC en la misma WiFi? Prueba --host <IP>.')
        sys.exit(2)
    ok = True
    try:
        robot.wait_for('__nunca__', 0.5)          # deja llegar el READY
        if a.action == 'follow':
            ok = run_sequence(robot, ['FOLLOW'])
        elif a.action == 'run':
            steps = json.load(open(a.file, encoding='utf-8')) if a.file else a.steps
            ok = run_sequence(robot, steps)
        elif a.action == 'stop':
            robot.send('STOP'); robot.wait_for('IDLE', 2)
        elif a.action == 'status':
            robot.send('STATUS'); robot.wait_for('__nunca__', 1.0)
        elif a.action == 'console':
            console(robot)
        elif a.action == 'ruta':
            route(robot, a.marks, a.start, a.auto, a.pause)
    except KeyboardInterrupt:
        print('\nCtrl-C: mando STOP', flush=True)
        ok = False
    finally:
        try:
            if a.action in ('follow', 'run', 'console', 'ruta'):
                robot.send('STOP')
                time.sleep(0.3)
        except OSError:
            pass
        robot.close()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
