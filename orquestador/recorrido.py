"""Prueba del recorrido completo: Alvik + barrera (Arduino de la linea), SIN el pick and place del myCobot.

Coordina el Alvik (WiFi, firmware alvik/alvik_wifi_agv) y el Arduino de la linea (USB, arduino/line_controller).
Solo biblioteca estandar de Python (el puerto serie se abre con la API de Windows mediante ctypes).

Recorrido de una vuelta (el Alvik empieza parado en M1 mirando hacia M2):
  1. M1: esperar "hay pieza" (pulsador del Arduino -> BUTTON PIECE, o ENTER en el teclado).
  2. M1 -> M2 y parar.
  3. Barrera: el Arduino la abre en cuanto IR-A detecta el Alvik. El PC manda avanzar cuando la barrera esta ABIERTA
     (BARRIER OPEN, angulo ordenado) y han pasado --espera-ir segundos (3 por defecto) desde que el IR lo detecto.
  4. M2 -> M4 cruzando M3 sin parar (FOLLOW 3 1). La barrera la cierra el Arduino cuando IR-B ve pasar el Alvik.
  5. M4: con --pick, el myCobot recoge la pieza y la deja en el contenedor de su color (--colores, uno por vuelta, a falta
     de camara); sin --pick, pausa --pausa-m4 s. Despues, giro de 180 grados. Con --pick el Alvik gira y vuelve en cuanto
     el brazo ha subido con la pieza a pick_approach_hi (fuera del Alvik); el brazo deja la pieza y vuelve a home mientras.
  6. M4 -> M3 y parar. Barrera: igual que en 3, con IR-B.
  7. M3 -> M1 cruzando M2 sin parar. Giro de 180 grados en M1. Fin de vuelta.
Si algo falla (el Alvik para por su cuenta, el IR no detecta en --timeout-ir s, la barrera no abre...) se manda STOP y se acaba.
Ctrl-C: STOP al Alvik.

Uso (PC en la misma WiFi que el Alvik y el Arduino por USB):
    python orquestador/recorrido.py                  # 1 vuelta
    python orquestador/recorrido.py --vueltas 5
    python orquestador/recorrido.py --pick --colores red          # con el pick and place del myCobot en M4
    python orquestador/recorrido.py --llevar-m4                    # solo llevar el Alvik de M1 a M4 (para ensenar)
Opciones: --host alvik.local --port 5000 --com COM8 --espera-ir 3 --pausa-m4 3 --timeout-ir 20
Registro: orquestador/logs/recorrido_<fecha_hora>.csv (un evento por fila) y el del Alvik en alvik/logs/agv_<fecha>.csv.
"""
import argparse
import csv
import json
import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'alvik'))
from supervisor import Alvik  # noqa: E402  (misma clase que usa alvik/supervisor.py)
from hmi_server import HmiServer  # noqa: E402
import kpi  # noqa: E402
from historian import Historian  # noqa: E402


def stamp():
    return datetime.now().strftime('%H:%M:%S.%f')[:-3]


# ---------------------------------------------------------------- puerto serie (Windows, ctypes)
class WinSerial:
    """Puerto serie minimo con la API de Windows (sin pyserial). 9600 8N1, DTR activo."""

    def __init__(self, port, baud=9600):
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        self.k = k
        k.CreateFileW.restype = wintypes.HANDLE
        h = k.CreateFileW('\\\\.\\' + port, 0xC0000000, 0, None, 3, 0, None)   # GENERIC_READ|WRITE, OPEN_EXISTING
        if h in (None, wintypes.HANDLE(-1).value):
            raise OSError(f'no se pudo abrir {port} (error {ctypes.get_last_error()}): esta conectado? lo usa otro programa?')
        self.h = h
        dcb = (ctypes.c_byte * 80)()                       # DCB (28 bytes; buffer holgado)
        ctypes.cast(dcb, ctypes.POINTER(wintypes.DWORD))[0] = 28
        if not k.BuildCommDCBW(f'baud={baud} parity=N data=8 stop=1 dtr=on rts=on', dcb) or not k.SetCommState(h, dcb):
            raise OSError(f'no se pudo configurar {port}')
        timeouts = (wintypes.DWORD * 5)(0xFFFFFFFF, 0xFFFFFFFF, 100, 0, 500)   # lectura: vuelve con lo que haya o a los 100 ms
        k.SetCommTimeouts(h, timeouts)
        k.PurgeComm(h, 0x0008 | 0x0004)                   # vaciar buffers

    def read(self):
        buf = ctypes.create_string_buffer(256)
        n = wintypes.DWORD(0)
        if not self.k.ReadFile(self.h, buf, 256, ctypes.byref(n), None):
            raise OSError('error leyendo el puerto serie')
        return buf.raw[:n.value]

    def write(self, data):
        n = wintypes.DWORD(0)
        self.k.WriteFile(self.h, data, len(data), ctypes.byref(n), None)

    def close(self):
        self.k.CloseHandle(self.h)


class TcpLink:
    """Para probar sin hardware: un Arduino simulado escuchando en TCP (--com tcp:127.0.0.1:5058)."""

    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=5)
        self.s.settimeout(0.1)

    def read(self):
        try:
            d = self.s.recv(256)
            if not d:
                raise OSError('conexion cerrada')
            return d
        except socket.timeout:
            return b''

    def write(self, data):
        self.s.sendall(data)

    def close(self):
        self.s.close()


# ---------------------------------------------------------------- Arduino de la linea
class Line:
    """Lee los eventos del Arduino en segundo plano y los guarda con la hora del PC (time.time())."""

    def __init__(self, link, log):
        self.link, self.log = link, log
        self.events = []                  # (t, linea)
        self.cv = threading.Condition()
        self.alive = True
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        buf = b''
        while self.alive:
            try:
                buf += self.link.read()
            except OSError as e:
                if self.alive:
                    print(f'{stamp()}  ARDUINO desconectado: {e}', flush=True)
                break
            while b'\n' in buf:
                line, buf = buf.split(b'\n', 1)
                msg = line.decode(errors='replace').strip()
                if not msg:
                    continue
                t = time.time()
                with self.cv:
                    self.events.append((t, msg))
                    self.cv.notify_all()
                self.log('ARDUINO', msg)

    def send(self, cmd):
        self.link.write((cmd + '\n').encode())
        self.log('PC->ARDUINO', cmd)

    def vacuum(self, c, expected, timeout=1.5):
        """p / r / o (letra suelta, como vacuum_controller) y espera la respuesta PICK / RELEASE / OFF."""
        t = time.time()
        self.link.write(c.encode())
        self.log('PC->ARDUINO', c)
        if not self.wait(expected, t, timeout):
            raise Abort(f'el Arduino no respondio {expected} a {c}')

    def last(self, prefix, since):
        """Ultimo evento que empieza por prefix recibido despues de since: (t, linea) o None."""
        with self.cv:
            for t, m in reversed(self.events):
                if t < since:
                    return None
                if m.startswith(prefix):
                    return t, m
        return None

    def wait(self, prefix, since, timeout):
        end = time.time() + timeout
        with self.cv:
            while True:
                for t, m in self.events:
                    if t >= since and m.startswith(prefix):
                        return t, m
                left = end - time.time()
                if left <= 0:
                    return None
                self.cv.wait(min(left, 0.2))

    def close(self):
        self.alive = False
        self.link.close()


ALVIK_IP = '192.168.0.240'          # IP del Alvik en la red ISECapstone (la da el robot por USB al arrancar)


# ---------------------------------------------------------------- brazo (myCobot) por una sesion SSH
ARM_SSH = ['ssh', '-T', '-o', 'BatchMode=yes', '-i', os.path.join(os.path.expanduser('~'), '.ssh', 'mycobot_ed25519'),
           'pi@fe80::dd9d:a398:6441:a5f8%7', 'cd ~/scada && python3 -u arm_server.py']


class Arm:
    """robot/arm_server.py en la Pi: una orden por linea (move pose:vel[:c] ...), responde STEP... y OK o ERR."""

    def __init__(self, cmd, log):
        self.log = log
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding='ascii', errors='replace', bufsize=1)
        self.lines = []
        self.cv = threading.Condition()
        threading.Thread(target=self._reader, daemon=True).start()
        first = self._next(20)
        if first is None or not first.startswith('READY'):
            raise OSError(f'el brazo no arranca (arm_server): {first}')

    def _reader(self):
        for line in self.p.stdout:
            line = line.strip()
            if line:
                self.log('BRAZO', line)
                with self.cv:
                    self.lines.append(line)
                    self.cv.notify_all()
        with self.cv:
            self.lines.append(None)
            self.cv.notify_all()

    def _next(self, timeout):
        end = time.time() + timeout
        with self.cv:
            while not self.lines:
                left = end - time.time()
                if left <= 0:
                    return 'TIMEOUT'
                self.cv.wait(left)
            return self.lines.pop(0)

    def move(self, steps, timeout=90):
        self.log('PC->BRAZO', 'move ' + steps)
        self.p.stdin.write('move ' + steps + '\n')
        self.p.stdin.flush()
        while True:
            line = self._next(timeout)
            if line == 'OK':
                return
            if line is None or line == 'TIMEOUT' or line.startswith('ERR'):
                raise Abort(f'brazo: {line or "sesion SSH cerrada"} (en: {steps})')

    def rtt(self):
        """Ida y vuelta de una orden sin movimiento (angles) en ms."""
        t = time.time()
        self.p.stdin.write('angles\n')
        self.p.stdin.flush()
        while True:
            line = self._next(10)
            if line == 'OK':
                return (time.time() - t) * 1000
            if line is None or line == 'TIMEOUT' or line.startswith('ERR'):
                return None

    def close(self):
        try:
            self.p.stdin.write('quit\n')
            self.p.stdin.flush()
            self.p.wait(3)
        except Exception:
            self.p.kill()


# ---------------------------------------------------------------- registro del recorrido
class Journal:
    FIELDS = ['hora', 'vuelta', 'fuente', 'evento', 'detalle', 'duracion_s']

    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.f = open(path, 'w', newline='', encoding='utf-8')
        self.w = csv.DictWriter(self.f, fieldnames=self.FIELDS)
        self.w.writeheader()
        self.lap = 0
        self.lock = threading.Lock()
        self.rows = []
        self.pub = None                  # HMI: recibe cada fila en directo
        self.hist = None                 # historian SQLite: guarda cada fila

    def add(self, fuente, evento, detalle='', duracion=None, show=True):
        row = {'hora': datetime.now().isoformat(timespec='milliseconds'), 'vuelta': self.lap, 'fuente': fuente,
               'evento': evento, 'detalle': detalle, 'duracion_s': '' if duracion is None else f'{duracion:.2f}'}
        with self.lock:
            self.w.writerow(row)
            self.f.flush()
            self.rows.append(row)
        if self.hist:
            self.hist.event(row)
        if self.pub:
            self.pub(row)
        if show:
            d = '' if duracion is None else f'  ({duracion:.1f} s)'
            print(f'{stamp()}  [{fuente}] {evento} {detalle}{d}', flush=True)

    def close(self):
        self.f.close()


class Abort(Exception):
    pass


# ---------------------------------------------------------------- recorrido
class Route:
    def __init__(self, robot, line, journal, args, arm=None, cam=None, cmds=None):
        self.robot, self.line, self.j, self.a, self.arm, self.cam = robot, line, journal, args, arm, cam
        self.cmds = cmds                 # ordenes de la HMI (queue) o None

    def follow(self, desde, hasta, cruzar=0):
        cmd = 'FOLLOW' if cruzar == 0 else f'FOLLOW 3 {cruzar}'
        txt = f'{desde} -> {hasta}' + (' (cruza sin parar)' if cruzar else '')
        self.j.add('ALVIK', 'AVANZA', f'{txt}: {cmd}')
        t0 = time.time()
        ok, why = self.robot.command(cmd)
        dt = time.time() - t0
        cruces = [m for m in self.robot.trace if m.startswith('PASSED BLUE')]
        if cruzar and len(cruces) != cruzar and ok:
            why = f'paro en {hasta} pero cruzo {len(cruces)} marcas en vez de {cruzar}'
            ok = False
        if not ok:
            self.j.add('ALVIK', 'FALLO', f'{txt}: {why}', dt)
            raise Abort(f'el Alvik no llego a {hasta}: {why}')
        self.j.add('ALVIK', 'LLEGA', hasta, dt)
        self.mark_telemetry(desde, hasta, dt)

    def mark_telemetry(self, desde, hasta, dt):
        """Telemetría del Alvik en cada marca del tramo: las cruzadas sin parar (PASSED BLUE ...) y la de llegada
        (INFO parada ... al detectar el azul, más un STATUS ya parado con la batería). Un evento ALVIK MARCA por marca."""
        order = ['M1', 'M2', 'M3', 'M4']
        i0, i1 = order.index(desde), order.index(hasta)
        step = 1 if i1 > i0 else -1
        sentido = 'ida' if step > 0 else 'vuelta'
        trace = list(self.robot.trace)

        def kv(msg):
            return dict(t.split('=', 1) for t in (msg or '').split() if '=' in t)

        def num(x, i=None):
            try:
                return float(x.split(',')[i]) if i is not None else float(x)
            except (AttributeError, IndexError, ValueError, TypeError):    # dato ausente (None) o mal formado
                return None

        def record(mark, kind, d, extra):
            rec = {'mark': mark, 'kind': kind, 'dir': sentido, 'from': desde, 'to': hasta,
                   'h': num(d.get('hsv'), 0), 's': num(d.get('hsv'), 1), 'v': num(d.get('hsv'), 2),
                   'line_l': num(d.get('line'), 0), 'line_c': num(d.get('line'), 1), 'line_r': num(d.get('line'), 2),
                   'dist_cm': num(d.get('dist'))}
            rec.update(extra)
            self.j.add('ALVIK', 'MARCA', json.dumps(rec), show=False)
            return rec

        for mark, msg in zip(order[i0 + step:i1:step], [m for m in trace if m.startswith('PASSED BLUE')]):
            record(mark, 'cruce', kv(msg), {})
        coast = next((m.split()[4] for m in trace if m.startswith('INFO marca cruzada recto')), None)
        st = self.robot.get_status()
        batt = num((st.get('batt') or '').rstrip('%'))
        rec = record(hasta, 'parada', kv(next((m for m in trace if m.startswith('INFO parada')), '')),
                     {'leg_s': round(dt, 2), 'coast_cm': num(coast), 'battery': batt,
                      'rest_h': num(st.get('hsv'), 0), 'rest_blue': num(st.get('blue'))})
        print(f'{stamp()}  [ALVIK] marca {hasta} ({sentido}): H {rec["h"] if rec["h"] is not None else "?"}'
              f'  dist {rec["dist_cm"] if rec["dist_cm"] is not None else "?"} cm  bateria {batt if batt is not None else "?"}%',
              flush=True)

    def rotate(self, donde):
        t0 = time.time()
        ok, why = self.robot.command('ROTATE_180')
        if not ok:
            self.j.add('ALVIK', 'FALLO', f'giro en {donde}: {why}', time.time() - t0)
            raise Abort(f'fallo el giro en {donde}: {why}')
        self.j.add('ALVIK', 'GIRO 180', donde, time.time() - t0)

    def barrier(self, ir, since, donde):
        """El Alvik esta parado delante de la barrera. Espera: IR detecta (abre el Arduino), BARRIER OPEN y espera-ir s."""
        a = self.a
        ev = self.line.last(f'BARRIER OPENING by={ir}', since)
        if ev is None:
            self.j.add('PC', 'ESPERA IR', f'IR-{ir} (max {a.timeout_ir:.0f} s)')
            ev = self.line.wait(f'BARRIER OPENING by={ir}', since, a.timeout_ir)
            if ev is None:
                st = self.line.last('STATUS', since)
                raise Abort(f'IR-{ir} no detecto el Alvik en {donde} en {a.timeout_ir:.0f} s (o la barrera no estaba cerrada). '
                            f'Mira el IR y STATUS del Arduino{": " + st[1] if st else ""}')
        t_ir = ev[0]
        self.j.add('PC', 'IR DETECTA', f'IR-{ir} hace {time.time() - t_ir:.1f} s, barrera abriendose')
        op = self.line.wait('BARRIER OPEN ', t_ir, 10)
        if op is None:
            raise Abort('la barrera no llego a abrir en 10 s (BARRIER OPEN no llego)')
        self.j.add('PC', 'BARRERA ABIERTA', f'{op[1]} ({op[0] - t_ir:.1f} s tras el IR)')
        go = t_ir + a.espera_ir
        while time.time() < go:                       # si se cierra en la espera (no deberia), no avanzar
            if self.line.last('BARRIER CLOSING', op[0]) or self.line.last('BARRIER CLOSED', op[0]):
                raise Abort('la barrera empezo a cerrarse antes de que pasara el Alvik')
            time.sleep(0.05)
        self.j.add('PC', 'ORDEN AVANZAR', f'{time.time() - t_ir:.1f} s tras detectar IR-{ir}', time.time() - t_ir)

    def check_closed(self, since, donde):
        ev = self.line.wait('BARRIER CLOSED', since, 5.0)    # cierre: 300 ms sin ver el Alvik + ~1.2 s de movimiento
        if ev:
            self.j.add('PC', 'BARRERA CERRADA', f'tras el paso ({donde})')
        else:
            self.j.add('PC', 'AVISO', f'la barrera no se ha cerrado despues del paso ({donde}): revisar el IR de cierre')

    def wait_start(self):
        """El Alvik espera en M1. Devuelve ('start', color_real) o ('finish', None).

        Inicio: boton "hay pieza" (color real desconocido), HMI "Start" con el color que declara el operador, o teclado
        (r = roja, v = verde, ENTER = sin declarar). Fin: HMI "Finish" o tecla q. Mientras espera, la HMI puede abrir/cerrar
        la barrera y encender/apagar el vacio (mantenimiento)."""
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getwch()
        if self.cmds:
            while not self.cmds.empty():               # ordenes pulsadas antes de llegar a M1: no valen
                self.cmds.get_nowait()
        since = time.time()
        self.j.add('PC', 'ESPERA PIEZA', 'M1: boton / HMI Start (con color real) / teclas r v ENTER; fin: HMI Finish o q')
        action = declared = None
        while action is None:
            if self.line.last('BUTTON PIECE', since):
                action, declared, src = 'start', 'unknown', 'pulsador'
            while action is None and msvcrt.kbhit():
                k = msvcrt.getwch().lower()
                if k in '\r\n':
                    action, declared, src = 'start', 'unknown', 'ENTER'
                elif k in ('r', 'v'):
                    action, declared, src = 'start', 'red' if k == 'r' else 'green', f'tecla {k}'
                elif k == 'q':
                    action, src = 'finish', 'tecla q'
            while action is None and self.cmds and not self.cmds.empty():
                c = self.cmds.get_nowait()
                if c['cmd'] == 'start':
                    action, src = 'start', 'HMI'
                    declared = c.get('color') if c.get('color') in ('red', 'green') else 'unknown'
                elif c['cmd'] == 'finish':
                    action, src = 'finish', 'HMI'
                elif c['cmd'] == 'gate' and c.get('action') in ('open', 'close'):
                    self.j.add('HMI', 'MANTENIMIENTO', f'barrera {c["action"]}')
                    self.line.send('BOPEN' if c['action'] == 'open' else 'BCLOSE')
                elif c['cmd'] == 'vacuum' and c.get('action') in ('on', 'off'):
                    self.j.add('HMI', 'MANTENIMIENTO', f'vacio {c["action"]}')
                    try:
                        self.line.vacuum('p', 'PICK') if c['action'] == 'on' else self.line.vacuum('o', 'OFF')
                    except Abort as e:
                        self.j.add('PC', 'AVISO', str(e))
            time.sleep(0.05)
        self.line.send('BLINK OFF')                    # fin de la alarma "sin pieza" (si estaba): nuevo ciclo o fin
        if action == 'finish':
            self.j.add('PC', 'FIN', f'pedido desde {src}')
            return 'finish', None
        self.ready_to_go()
        self.start_src = src
        return 'start', declared

    def log_start(self, declared):
        """Ya con el número del ciclo nuevo: quién lo inició y el color real declarado (verdad de terreno)."""
        self.j.add('PC', 'PIEZA', getattr(self, 'start_src', '?'))
        self.j.add('OPERADOR', 'COLOR REAL', declared)

    def ready_to_go(self):
        """Antes de salir de M1: vacio apagado y barrera cerrada (por si se usaron los botones de mantenimiento)."""
        self.line.vacuum('o', 'OFF')
        t = time.time()
        self.line.send('STATUS')
        st = self.line.wait('STATUS', t, 2)
        if st and 'barrier=CLOSED' not in st[1]:
            t = time.time()
            self.line.send('BCLOSE')
            if not self.line.wait('BARRIER CLOSED', t, 10):
                raise Abort('la barrera no se cierra antes de salir de M1')

    def grade(self, declared, detected):
        """Verdad de terreno: color declarado por el operador al iniciar frente al color de la camara."""
        if declared in (None, 'unknown'):
            self.j.add('PC', 'CLASIFICACION', f'SIN VERDAD (camara: {detected or "sin pieza"})')
        elif detected is None:
            self.j.add('PC', 'CLASIFICACION', f'NO DETECTADA (real {declared})')
        elif detected == declared:
            self.j.add('PC', 'CLASIFICACION', f'OK ({detected})')
        else:
            self.j.add('PC', 'CLASIFICACION', f'ERROR (real {declared}, camara {detected})')

    def detect_color(self):
        """Con el Alvik parado en M4: la camara mira la ROI hasta tener un color claro (rojo o verde)."""
        cfg = self.cam.cfg
        self.j.add('CAMARA', 'DETECTANDO', f'ROI de 4 puntos, max {cfg["timeout_s"]:g} s, {cfg["frames"]} fotogramas iguales')
        res = self.cam.detect()
        if res is None:
            self.j.add('CAMARA', 'SIN PIEZA', f'ni roja ni verde en la ROI en {cfg["timeout_s"]:g} s (imagen en camara/capturas/)',
                       cfg['timeout_s'])
            self.j.add('PC', 'AVISO', 'no hay pieza en M4: el Alvik vuelve a M1 sin pick (si la habia, revisa la ROI)')
            self.line.send('BLINK ON')                 # alarma: parpadeo hasta nuevo ciclo o fin del sistema
            return None
        fr = res['fractions']
        self.j.add('CAMARA', 'COLOR', f"{res['color']} ({res['fraction'] * 100:.0f}% de la ROI; rojo {fr.get('red', 0) * 100:.0f}%,"
                   f" verde {fr.get('green', 0) * 100:.0f}%; {os.path.basename(res['image'] or '')})", res['seconds'])
        return res['color']

    def pick_place(self, color, fuente='--colores'):
        """En M4 con el Alvik parado: recoger la pieza y subir a pick_approach_hi (fuera del Alvik). Vuelve en ese momento
        para que el Alvik salga; el resto (dejar la pieza en su contenedor y volver a home) sigue en otro hilo."""
        arm, a = self.arm, self.a
        t0 = time.time()
        self.j.add('PC', 'PICK', f'pieza {color} (color: {fuente})')
        arm.move('home:15 pick_approach_hi:15 pick:10')   # sin pick_approach ni compensacion de J4 (2026-11-29, usuario)
        self.line.vacuum('p', 'PICK')
        time.sleep(a.succion)
        arm.move('pick_approach_hi:10')
        self.j.add('PC', 'BRAZO FUERA', 'pieza cogida y brazo en pick_approach_hi: el Alvik puede volver', time.time() - t0)
        self.arm_error = None
        self.arm_thread = threading.Thread(target=self._place, args=(color, t0), daemon=True)
        self.arm_thread.start()

    def _place(self, color, t0):
        arm, a = self.arm, self.a
        try:
            arm.move(f'place_{color}_approach:15 place_{color}:10')
            self.line.vacuum('r', 'RELEASE')
            time.sleep(a.espera_suelta)                # el Arduino rompe el vacio en ~0.8 s tras RELEASE
            arm.move(f'place_{color}_approach:10 home:15')
            self.j.add('PC', 'PICK COMPLETO', f'{color}, brazo en home', time.time() - t0)
        except Exception as e:                         # se informa al terminar la vuelta
            self.arm_error = e
            self.j.add('BRAZO', 'FALLO', str(e))

    def wait_arm(self, timeout=120):
        """Espera a que el brazo termine de dejar la pieza (hilo de _place)."""
        th = getattr(self, 'arm_thread', None)
        if th is None:
            return
        th.join(timeout)
        if th.is_alive():
            raise Abort(f'el brazo no ha terminado de dejar la pieza en {timeout} s')
        self.arm_thread = None
        if self.arm_error:
            raise Abort(f'fallo del brazo dejando la pieza: {self.arm_error}')

    def to_m4(self):
        """Lleva el Alvik de M1 a M4 sin paradas y lo deja alli parado (para enseñar el pick al myCobot).
        Abre la barrera a mano (BOPEN) antes de salir y la cierra (BCLOSE) cuando el Alvik ya esta en M4."""
        t = time.time()
        self.line.send('STATUS')
        st = self.line.wait('STATUS', t, 2)
        if st and 'barrier=OPEN ' in st[1]:
            self.j.add('PC', 'BARRERA ABIERTA', 'ya estaba abierta')
        else:
            t = time.time()
            self.line.send('BOPEN')
            if not self.line.wait('BARRIER OPEN ', t, 10):
                raise Abort('la barrera no abrio con BOPEN en 10 s')
            self.j.add('PC', 'BARRERA ABIERTA', 'BOPEN (a mano)')
        t_go = time.time()
        self.follow('M1', 'M4', cruzar=2)
        if not self.line.last('BARRIER CLOSED', t_go):      # si no la ha cerrado ya el IR de cierre
            t = time.time()
            self.line.send('BCLOSE')
            if self.line.wait('BARRIER CLOSED', t, 10):
                self.j.add('PC', 'BARRERA CERRADA', 'BCLOSE')
        else:
            self.j.add('PC', 'BARRERA CERRADA', 'por el IR de cierre')
        self.j.add('PC', 'ALVIK EN M4', 'parado; se queda asi al salir del programa')

    def lap(self, declared='unknown'):
        t_lap = time.time()
        t = time.time()
        self.follow('M1', 'M2')
        self.barrier('A', t, 'M2')
        t = time.time()
        self.follow('M2', 'M4', cruzar=1)
        self.check_closed(t, 'ida')
        color = self.detect_color() if self.cam else None
        if self.cam:
            self.grade(declared, color)
        if self.cam and color is None:
            self.j.add('PC', 'SIN PICK', 'sin pieza detectada: el Alvik vuelve a M1')
        elif self.arm:
            cols = self.a.colores
            self.pick_place(color or cols[(self.j.lap - 1) % len(cols)], 'camara' if color else '--colores')
        elif color:
            self.j.add('PC', 'PAUSA M4', f'{self.a.pausa_m4:g} s (sin pick: solo deteccion de color)')
            time.sleep(self.a.pausa_m4)
        else:
            self.j.add('PC', 'PAUSA M4', f'{self.a.pausa_m4:g} s (sin pick and place en esta prueba)')
            time.sleep(self.a.pausa_m4)
        self.rotate('M4')
        t = time.time()
        self.follow('M4', 'M3')
        self.barrier('B', t, 'M3')
        t = time.time()
        self.follow('M3', 'M1', cruzar=1)
        self.check_closed(t, 'vuelta')
        self.rotate('M1')
        self.wait_arm()
        self.j.add('PC', 'VUELTA COMPLETA', '', time.time() - t_lap)


def measure_system(phase, line, robot, arm, cam, j, hist, n=10):
    """Medidas sin movimiento para la documentación: latencia de cada enlace, ritmo de bucle de los firmwares y fps de
    la cámara. Se guardan en la tabla measurements y como evento PC MEDIDAS."""
    res = {}

    def put(name, vals, unit):
        vals = [v for v in vals if v is not None]
        if not vals:
            return
        res[name] = {'value': round(sum(vals) / len(vals), 2), 'unit': unit, 'n': len(vals),
                     'min': round(min(vals), 2), 'max': round(max(vals), 2)}
        if hist:
            hist.measurement(phase, name, res[name]['value'], unit, len(vals), res[name]['min'], res[name]['max'])

    # Arduino de la línea: STATUS -> respuesta (USB serie)
    rtts, st = [], None
    for _ in range(n):
        t = time.time()
        line.send('STATUS')
        ev = line.wait('STATUS', t, 2)
        if ev:
            rtts.append((ev[0] - t) * 1000)
            st = ev[1]
    put('arduino_rtt', rtts, 'ms')
    if st:
        kv = dict(x.split('=', 1) for x in st.split() if '=' in x)
        put('arduino_loop_hz', [float(kv['loop_hz'])] if 'loop_hz' in kv else [], 'Hz')
        put('arduino_loop_max', [float(kv['loop_max_us'])] if 'loop_max_us' in kv else [], 'us')
    # Alvik: PING -> PONG (WiFi TCP)
    rtts = []
    for _ in range(n):
        t = time.time()
        robot.send('PING')
        ok, _ = robot.wait_for('PONG', 2)
        rtts.append((time.time() - t) * 1000 if ok else None)
    put('alvik_rtt', rtts, 'ms')
    st = robot.get_status()
    put('alvik_loop_hz', [float(st['loop_hz'])] if 'loop_hz' in st else [], 'Hz')
    put('alvik_loop_max', [float(st['loop_max_ms'])] if 'loop_max_ms' in st else [], 'ms')
    put('alvik_battery', [float(st['batt'].rstrip('%'))] if 'batt' in st else [], '%')
    # Brazo: orden angles (SSH)
    if arm:
        put('arm_rtt', [arm.rtt() for _ in range(5)], 'ms')
    # Cámara
    if cam:
        put('camera_fps', [cam.measure_fps(2.0)], 'fps')
    j.add('PC', 'MEDIDAS', json.dumps(res), show=False)
    print(f'{stamp()}  [MEDIDAS {phase}] ' + '  '.join(f'{k} {v["value"]:g} {v["unit"]}' for k, v in res.items()), flush=True)
    return res


def summary(j):
    rows = j.rows
    print(f'\nRESUMEN ({j.path})')
    laps = [r for r in rows if r['evento'] == 'VUELTA COMPLETA']
    print(f'  vueltas completas: {len(laps)}')
    for name, key in (('tramo', 'LLEGA'), ('giro', 'GIRO 180')):
        seg = {}
        for r in rows:
            if r['evento'] == key and r['duracion_s']:
                seg.setdefault(r['detalle'], []).append(float(r['duracion_s']))
        for k, v in seg.items():
            print(f'  {name} -> {k}: n={len(v)} media {sum(v) / len(v):.2f} s  min {min(v):.2f}  max {max(v):.2f}')
    bf = [float(r['duracion_s']) for r in rows if r['evento'] == 'BRAZO FUERA']
    if bf:
        print(f'  Alvik parado en M4 por el pick (hasta brazo en pick_approach_hi): n={len(bf)} media {sum(bf) / len(bf):.1f} s')
    det = [r for r in rows if r['fuente'] == 'CAMARA' and r['evento'] == 'COLOR']
    if det:
        cols = [r['detalle'].split()[0] for r in det]
        ts = [float(r['duracion_s']) for r in det]
        print(f'  camara: {len(det)} detecciones ({", ".join(f"{c} {cols.count(c)}" for c in sorted(set(cols)))}),'
              f' media {sum(ts) / len(ts):.1f} s')
    cl = [r['detalle'].split()[0] for r in rows if r['evento'] == 'CLASIFICACION']
    if cl:
        graded = [c for c in cl if c in ('OK', 'ERROR', 'NO')]
        ok = cl.count('OK')
        acc = f'{ok}/{len(graded)} = {100 * ok / len(graded):.0f}%' if graded else 'sin color real declarado'
        print(f'  clasificacion (color real declarado vs camara): {acc}; errores {cl.count("ERROR")}, no detectadas'
              f' {cl.count("NO")}, sin verdad {cl.count("SIN")}')
    pk = [float(r['duracion_s']) for r in rows if r['evento'] == 'PICK COMPLETO']
    if pk:
        print(f'  pick and place en M4: n={len(pk)} media {sum(pk) / len(pk):.1f} s  min {min(pk):.1f}  max {max(pk):.1f}')
    go = [float(r['duracion_s']) for r in rows if r['evento'] == 'ORDEN AVANZAR']
    if go:
        print(f'  orden de avanzar tras el IR: n={len(go)} media {sum(go) / len(go):.2f} s  min {min(go):.2f}  max {max(go):.2f}')
    if laps:
        v = [float(r['duracion_s']) for r in laps]
        print(f'  vuelta (desde la pieza): media {sum(v) / len(v):.1f} s (incluye la espera de la pieza)')
    for r in rows:
        if r['evento'] in ('FALLO', 'AVISO', 'ABORTADO'):
            print(f"  {r['evento']}: {r['detalle']}")


def main():
    ap = argparse.ArgumentParser(description='Recorrido completo Alvik + barrera, sin pick and place.')
    ap.add_argument('--vueltas', type=int, default=0,
                    help='parar despues de N vueltas (0, por defecto: hasta pulsar Finish en la HMI o q en M1)')
    ap.add_argument('--host', default='alvik.local')
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--com', default='COM8', help='puerto del Arduino de la linea (o tcp:host:puerto para el simulador)')
    ap.add_argument('--espera-ir', dest='espera_ir', type=float, default=3.0,
                    help='segundos desde que el IR detecta hasta la orden de avanzar')
    ap.add_argument('--pausa-m4', dest='pausa_m4', type=float, default=3.0, help='pausa en M4 (sitio del pick and place)')
    ap.add_argument('--timeout-ir', dest='timeout_ir', type=float, default=20.0)
    ap.add_argument('--pick', action='store_true', help='hacer el pick and place del myCobot en M4')
    ap.add_argument('--camara', action='store_true',
                    help='en M4 la camara decide el color (ROI de camara/camara.json); sin --pick, solo detecta')
    ap.add_argument('--camara-cfg', dest='camara_cfg', help=argparse.SUPPRESS)   # pruebas: otro camara.json
    ap.add_argument('--colores', default='red,green', help='color de la pieza en cada vuelta, en ciclo (sin camara)')
    ap.add_argument('--succion', type=float, default=1.5, help='segundos de succion antes de levantar la pieza')
    ap.add_argument('--espera-suelta', dest='espera_suelta', type=float, default=1.0)
    ap.add_argument('--arm-cmd', dest='arm_cmd', help=argparse.SUPPRESS)       # pruebas: brazo simulado
    ap.add_argument('--ciclo-ideal', dest='ciclo_ideal', type=float, default=kpi.IDEAL_CYCLE_S,
                    help='tiempo de ciclo ideal para el rendimiento del OEE (s)')
    ap.add_argument('--sin-historian', dest='sin_historian', action='store_true', help='no guardar en data/scada.db')
    ap.add_argument('--historian-db', dest='historian_db', help=argparse.SUPPRESS)   # pruebas: otra base de datos
    ap.add_argument('--hmi-puerto', dest='hmi_puerto', type=int, default=8080, help='puerto de la HMI web (localhost)')
    ap.add_argument('--sin-hmi', dest='sin_hmi', action='store_true', help='no arrancar la HMI web')
    ap.add_argument('--llevar-m4', dest='llevar_m4', action='store_true',
                    help='solo llevar el Alvik de M1 a M4 (barrera abierta a mano) y dejarlo parado, para enseñar el pick')
    a = ap.parse_args()
    a.colores = [c.strip().lower() for c in a.colores.split(',') if c.strip()]
    if a.pick and (not a.colores or any(c not in ('red', 'green') for c in a.colores)):
        ap.error('--colores solo admite red y green')

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    j = Journal(os.path.join(HERE, 'logs', f'recorrido_{ts}.csv'))
    hist = None
    if not a.sin_historian:
        hist = Historian({k: v for k, v in vars(a).items() if k != 'arm_cmd'}, os.path.basename(j.path),
                         **({'path': a.historian_db} if a.historian_db else {}))
        j.hist = hist
        print(f'Historian: {hist.path} (sesion {hist.session})', flush=True)
    hmi = None
    if not a.sin_hmi:
        try:
            hmi = HmiServer(a.hmi_puerto, {'vueltas': a.vueltas, 'pick': a.pick, 'colores': a.colores, 'camara': a.camara,
                                          'espera_ir': a.espera_ir, 'registro': os.path.basename(j.path)})
            j.pub = hmi.publish
            print(f'HMI en directo: {hmi.url}  (abrela en el navegador)', flush=True)
        except OSError as e:
            print(f'No se pudo arrancar la HMI en el puerto {a.hmi_puerto} ({e}); sigo sin ella.', flush=True)

    if a.com.startswith('tcp:'):
        _, h, p = a.com.split(':')
        link = TcpLink(h, int(p))
    else:
        link = WinSerial(a.com)
    line = Line(link, lambda src, msg: j.add(src, msg))
    time.sleep(2.0)                                       # el R4 manda READY al abrir el puerto
    line.send('STATUS')
    st = line.wait('STATUS', time.time() - 3, 2)
    if not st:
        print('El Arduino no responde a STATUS: esta cargado line_controller?')
        line.close(); j.close(); hist and hist.close(); return 1
    if 'barrier=CLOSED' not in st[1] and not a.llevar_m4:
        if 'ira=1' in st[1] or 'irb=1' in st[1]:
            print(f'La barrera no esta cerrada y hay algo delante de un IR ({st[1]}). Quitalo y vuelve a lanzar.')
            line.close(); j.close(); hist and hist.close(); return 1
        print('La barrera estaba abierta: la cierro (BCLOSE) antes de empezar.')
        t = time.time()
        line.send('BCLOSE')
        if not line.wait('BARRIER CLOSED', t, 10):
            print('La barrera no se ha cerrado en 10 s. Revisa el servo.')
            line.close(); j.close(); hist and hist.close(); return 1

    cam = None
    if a.camara:
        try:
            sys.path.insert(0, os.path.join(HERE, '..', 'camara'))
            import vision
            cam = vision.Detector(vision.load_config(a.camara_cfg) if a.camara_cfg else None)
            print(f'CAMARA {cam.cfg["camera_index"]} lista, ROI {cam.cfg["roi"]}', flush=True)
            if hmi:
                hmi.camera = cam.jpeg                     # imagen en directo en la HMI (/camera.mjpg)
        except (OSError, ImportError) as e:
            print(f'No se puede usar la camara: {e}')
            line.close(); j.close(); hist and hist.close(); return 1
    arm = None
    if a.pick:
        try:
            arm = Arm(a.arm_cmd.split() if a.arm_cmd else ARM_SSH, lambda src, msg: j.add(src, msg))
            line.vacuum('o', 'OFF')
        except (OSError, Abort) as e:
            print(f'No se puede usar el brazo: {e}')
            if arm:
                arm.close()
            if cam:
                cam.close()
            line.close(); j.close(); hist and hist.close(); return 1
    agv_log = os.path.join(HERE, '..', 'alvik', 'logs', f'agv_{datetime.now():%Y%m%d}.csv')
    robot = None
    for host in dict.fromkeys([a.host, ALVIK_IP]):    # alvik.local (mDNS) a veces no resuelve en Windows: probar la IP
        try:
            robot = Alvik(host, a.port, agv_log)
            break
        except OSError as e:
            print(f'No conecta con el Alvik en {host}:{a.port} ({e}).', flush=True)
    if robot is None:
        print('Sin conexion con el Alvik. Revisa: 1) que el PC este en la WiFi ISECapstone, 2) que el Alvik este encendido'
              ' (tarda unos segundos en conectarse a la WiFi), 3) que no haya otro programa conectado a el (supervisor.py).')
        if arm:
            arm.close()
        if cam:
            cam.close()
        line.close(); j.close(); hist and hist.close(); return 1
    route = Route(robot, line, j, a, arm, cam, hmi.commands if hmi else None)
    try:
        measure_system('inicio', line, robot, arm, cam, j, hist)
    except Exception as e:                            # las medidas nunca deben impedir el recorrido
        print(f'No se pudieron tomar las medidas iniciales: {e}', flush=True)
    st0 = robot.get_status()
    if st0:
        j.add('ALVIK', 'ESTADO', f"bateria {st0.get('batt', '?')} linea {st0.get('line', '?')} estado {st0.get('state', '?')}")
    if arm:
        src = 'los decide la camara' if cam else f'{",".join(a.colores)} (uno por vuelta)'
        print(f'PICK AND PLACE en M4: colores {src}. Brazo a velocidad 10-15.')
    print(f'RECORRIDO: {a.vueltas or "sin limite de"} vuelta(s): en M1 se elige otra vuelta o terminar (HMI o teclado). Alvik parado en M1 mirando a M2. Avanza {a.espera_ir:.0f} s despues de que el IR'
          f' detecte (y con la barrera abierta). Ctrl-C = STOP.')
    rc = 0
    cycles, lap_t0 = [], None

    def close_cycle(n, t0, result):
        """Fila del ciclo y KPI acumulados de la sesión: a la base de datos, al registro y a la HMI."""
        rec = kpi.cycle_from_rows(j.rows, n, t0, time.time(), result)
        cycles.append(rec)
        k = kpi.compute(cycles, a.ciclo_ideal)
        if hist:
            hist.cycle(rec)
            hist.kpi(n, k)
        j.add('KPI', 'OEE', json.dumps(k), show=False)
        pct = lambda v: '-' if v is None else f'{v * 100:.0f}%'  # noqa: E731
        print(f'{stamp()}  [KPI] OEE {pct(k["oee"])} = disponibilidad {pct(k["availability"])} x rendimiento '
              f'{pct(k["performance"])} x calidad {pct(k["quality"])} | exactitud {pct(k["accuracy"])} | '
              f'{k["good"]}/{k["completed"]} buenas', flush=True)

    try:
        if a.llevar_m4:
            print('LLEVAR A M4: el Alvik tiene que estar en M1 mirando a M2.', flush=True)
            route.to_m4()
            return 0
        i = 0
        while True:
            action, declared = route.wait_start()
            if action == 'finish':
                break
            i += 1
            j.lap = i
            print(f'--- vuelta {i}' + (f'/{a.vueltas}' if a.vueltas else '') + f' (color real declarado: {declared})', flush=True)
            lap_t0 = time.time()
            route.log_start(declared)
            route.lap(declared)
            close_cycle(i, lap_t0, 'OK')
            lap_t0 = None
            if a.vueltas and i >= a.vueltas:
                break
    except Abort as e:
        robot.send('STOP')
        j.add('PC', 'ABORTADO', str(e))
        if lap_t0:
            close_cycle(i, lap_t0, 'ABORTADO')
        rc = 1
    except KeyboardInterrupt:
        robot.send('STOP')
        robot.wait_for('IDLE', 2)
        j.add('PC', 'ABORTADO', 'Ctrl-C')
        if lap_t0:
            close_cycle(i, lap_t0, 'ABORTADO')
        rc = 1
    except Exception as e:                            # fallo del programa: parar el Alvik y dejar constancia
        import traceback
        traceback.print_exc()
        robot.send('STOP')
        j.add('PC', 'ABORTADO', f'error del programa: {type(e).__name__}: {e}')
        if lap_t0:
            close_cycle(i, lap_t0, 'ABORTADO')
        rc = 1
    finally:
        line.send('BLINK OFF')
        try:
            if rc == 0:
                measure_system('fin', line, robot, arm, cam, j, hist)
        except Exception as e:
            print(f'No se pudieron tomar las medidas finales: {e}', flush=True)
        if arm:
            try:
                route.wait_arm(60)                 # no apagar el vacio con la pieza en el aire
            except Abort as e:
                j.add('PC', 'AVISO', str(e))
            try:
                line.vacuum('o', 'OFF')
            except Abort:
                pass
            arm.close()
        if cam:
            cam.close()
        summary(j)
        if cycles:
            k = kpi.compute(cycles, a.ciclo_ideal)
            pct = lambda v: '-' if v is None else f'{v * 100:.1f}%'  # noqa: E731
            print(f'  OEE {pct(k["oee"])} (disponibilidad {pct(k["availability"])}, rendimiento {pct(k["performance"])},'
                  f' calidad {pct(k["quality"])}); ciclo ideal {a.ciclo_ideal:g} s; {k["good"]} buenas de'
                  f' {k["completed"]} completadas, {k["aborted"]} abortadas')
        if hist:
            hist.close()
            print(f'  historian: {hist.path} (sesion {hist.session})')
        robot.close()
        line.close()
        j.close()
    return rc


if __name__ == '__main__':
    sys.exit(main())
