"""Servidor de la HMI (solo biblioteca estandar).

Sirve hmi/linea.html en http://localhost:<puerto>/ y manda en directo cada evento del orquestador por /events
(Server-Sent Events). Al conectarse, la pagina recibe primero un evento 'hello' y despues el historial de la sesion
(marcado con historico=true) para ponerse al dia aunque se abra con el recorrido ya empezado.
Con la camara activa (recorrido.py --camara) sirve tambien la imagen en directo con la ROI y el color leido:
/camera.mjpg (video MJPEG, ~5 imagenes/s) y /camera.jpg (una imagen).
Escucha solo en 127.0.0.1 (este PC).
"""
import json
import os
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hmi', 'linea.html')
# start {color: red|green|unknown}: nuevo ciclo con el color real declarado por el operador; finish: terminar en M1;
# gate {action: open|close} y vacuum {action: on|off}: mantenimiento, solo con el Alvik esperando en M1.
COMMANDS = {'start', 'finish', 'gate', 'vacuum'}


class HmiServer:
    def __init__(self, port=8080, info=None):
        self.history = []
        self.clients = []
        self.lock = threading.Lock()
        self.info = info or {}
        self.camera = None               # funcion sin argumentos que devuelve la imagen actual en JPEG (bytes) o None
        self.commands = queue.Queue()    # ordenes del operador desde la pagina (las lee el orquestador)
        hmi = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):        # sin ruido en la consola
                pass

            def do_GET(self):
                if self.path in ('/', '/index.html', '/linea.html'):
                    with open(HTML, 'rb') as f:
                        body = f.read()
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html; charset=utf-8')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == '/events':
                    hmi._stream(self)
                elif self.path.startswith('/camera.jpg') and hmi.camera:
                    img = hmi.camera()
                    if img is None:
                        self.send_error(503)
                        return
                    self.send_response(200)
                    self.send_header('Content-Type', 'image/jpeg')
                    self.send_header('Cache-Control', 'no-cache')
                    self.send_header('Content-Length', str(len(img)))
                    self.end_headers()
                    self.wfile.write(img)
                elif self.path.startswith('/camera.mjpg') and hmi.camera:
                    hmi._mjpeg(self)
                else:
                    self.send_error(404)

            def do_POST(self):
                # ordenes del operador: POST /command con JSON {"cmd": ...}. Se exige la cabecera X-SCADA y JSON: una web de
                # otro origen no puede mandarlas sin permiso CORS (que este servidor no da), asi que solo vale la propia HMI.
                if self.path != '/command' or self.headers.get('X-SCADA') != '1' \
                        or 'application/json' not in (self.headers.get('Content-Type') or ''):
                    self.send_error(403)
                    return
                try:
                    n = min(int(self.headers.get('Content-Length') or 0), 4096)
                    cmd = json.loads(self.rfile.read(n) or b'{}')
                    ok = isinstance(cmd, dict) and cmd.get('cmd') in COMMANDS
                except (ValueError, json.JSONDecodeError):
                    ok = False
                if ok:
                    hmi.commands.put(cmd)
                body = json.dumps({'ok': ok}).encode()
                self.send_response(200 if ok else 400)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
        self.httpd.daemon_threads = True
        self.url = f'http://localhost:{port}/'
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def _stream(self, h):
        q = queue.Queue()
        with self.lock:
            past = list(self.history)
            self.clients.append(q)
        try:
            h.send_response(200)
            h.send_header('Content-Type', 'text/event-stream')
            h.send_header('Cache-Control', 'no-cache')
            h.end_headers()
            h.wfile.write(f'event: hello\ndata: {json.dumps(self.info)}\n\n'.encode())
            for ev in past:
                h.wfile.write(f'data: {json.dumps(dict(ev, historico=True))}\n\n'.encode())
            h.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=10)
                    h.wfile.write(f'data: {json.dumps(ev)}\n\n'.encode())
                except queue.Empty:
                    h.wfile.write(b': latido\n\n')
                h.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with self.lock:
                if q in self.clients:
                    self.clients.remove(q)

    def _mjpeg(self, h, fps=5):
        try:
            h.send_response(200)
            h.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            h.send_header('Cache-Control', 'no-cache')
            h.end_headers()
            while True:
                img = self.camera()
                if img:
                    head = f'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(img)}\r\n\r\n'.encode()
                    h.wfile.write(head + img + b'\r\n')
                    h.wfile.flush()
                time.sleep(1 / fps)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def publish(self, ev):
        with self.lock:
            self.history.append(ev)
            if len(self.history) > 20000:
                self.history = self.history[-20000:]
            for q in self.clients:
                q.put(ev)

    def close(self):
        self.httpd.shutdown()
