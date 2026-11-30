"""Simulador: Alvik (TCP 5057) + Arduino de la linea (TCP 5058) con estado compartido, para probar recorrido.py sin hardware."""
import random, socket, threading, time, sys
mode = sys.argv[1] if len(sys.argv) > 1 else 'ok'     # ok | sin_ir | hmi (no pulsa el boton: se inicia desde la HMI)
ard = {'c': None}; pos = {'m': 1, 'd': 1}
def asend(msg, delay=0):
    def f():
        time.sleep(delay)
        if ard['c']: ard['c'].sendall((msg + '\n').encode())
    threading.Thread(target=f, daemon=True).start()
def arduino():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', 5058)); s.listen(1)
    c, _ = s.accept(); ard['c'] = c
    asend('READY line_controller'); asend('LIGHT R')
    buf = b''
    while True:
        d = c.recv(256)
        if not d: return
        for ch in d:
            if not buf and ch in b'pro':
                asend({ord('p'): 'PICK', ord('r'): 'RELEASE', ord('o'): 'OFF'}[ch]); continue
            buf += bytes([ch])
        while b'\n' in buf:
            l, buf = buf.split(b'\n', 1)
            if l.strip() == b'STATUS': asend('STATUS barrier=CLOSED angle=0 ira=0 irb=0 light=R pump=0 valve=0 closer=- glitch_a=0 glitch_b=0 blink=0 loop_hz=48211 loop_max_us=410')
            if l.strip() == b'STATUS' and pos.get('first', True) and mode != 'hmi': pos['first'] = False; asend('BUTTON PIECE', 2.0)
def barrier_cycle(opener, closer, t0):
    if mode == 'sin_ir' and opener == 'B': return
    asend(f'IR {opener} 1', t0); asend(f'BARRIER OPENING by={opener}', t0); asend('LIGHT Y', t0)
    asend('BARRIER OPEN angle=90', t0 + 1.15); asend('LIGHT G', t0 + 1.15)
def closing(opener, closer, t0):
    asend(f'IR {opener} 0', t0); asend(f'IR {closer} 1', t0 + 0.2); asend(f'IR {closer} 0', t0 + 0.4)
    asend(f'BARRIER CLOSING by={closer}', t0 + 0.7); asend('LIGHT Y', t0 + 0.7); asend('BARRIER CLOSED angle=0', t0 + 1.85); asend('LIGHT R', t0 + 1.85)
def alvik():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', 5057)); s.listen(1)
    c, _ = s.accept(); c.sendall(b'READY ip=127.0.0.1 state=IDLE\n'); buf = b''
    while True:
        d = c.recv(256)
        if not d: return
        buf += d
        while b'\n' in buf:
            l, buf = buf.split(b'\n', 1); up = l.decode().strip().upper()
            if up == 'PING': c.sendall(b'PONG\n')
            elif up == 'STOP': c.sendall(b'STOPPED CMD\nIDLE\n')
            elif up == 'STATUS':
                pos['batt'] = pos.get('batt', 95.0) - 0.4
                c.sendall(f'STATUS state=IDLE line=210,70,200 hsv=229.0,0.95,0.08 blue=1 batt={pos["batt"]:.0f}% loop_hz=46 loop_max_ms=31\n'.encode())
            elif up.startswith('FOLLOW'):
                parts = up.split(); n = int(parts[2]) if len(parts) > 2 else 0
                c.sendall(b'ACK FOLLOW\n'); start = pos['m']
                if start == 2 and pos['d'] == 1: closing('A', 'B', 0.3)
                if start == 3 and pos['d'] == -1: closing('B', 'A', 0.3)
                rd = lambda d: f'hsv={random.gauss(228, 6):.1f},{random.uniform(0.85, 1):.2f},{random.gauss(0.08, 0.02):.2f} line={random.randint(150, 260)},{random.randint(50, 90)},{random.randint(150, 260)} dist={d + random.gauss(0, 0.8):.1f}'
                for k in range(n): time.sleep(0.4); c.sendall(f'PASSED BLUE {k+1} {rd(25.0 * (k + 1))}\n'.encode())
                pos['m'] += pos['d'] * (n + 1)
                if pos['m'] == 2 and pos['d'] == 1: barrier_cycle('A', 'B', 0.1)   # IR-A ve al Alvik al llegar
                if pos['m'] == 3 and pos['d'] == -1: barrier_cycle('B', 'A', 0.1)
                time.sleep(0.5); c.sendall(f'INFO marca cruzada recto {random.uniform(0.4, 1.5):.1f} cm hasta ver azul\nINFO parada {rd(25.0 * (n + 1))}\nDETECTED BLUE\nIDLE\n'.encode())
            elif up == 'ROTATE_180':
                c.sendall(b'ACK ROTATE_180\n'); time.sleep(0.3); pos['d'] = -pos['d']; c.sendall(b'ROTATE_180 COMPLETE\nIDLE\n')
                if pos['m'] == 1 and mode != 'hmi': asend('BUTTON PIECE', 1.0)
threading.Thread(target=arduino, daemon=True).start(); alvik()
