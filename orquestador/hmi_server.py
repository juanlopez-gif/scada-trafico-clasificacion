"""Servidor de la HMI (solo biblioteca estandar).

Sirve hmi/linea.html en http://localhost:<puerto>/ y manda en directo cada evento del orquestador por /events
(Server-Sent Events). Al conectarse, la pagina recibe primero un evento 'hello' y despues el historial de la sesion
(marcado con historico=true) para ponerse al dia aunque se abra con el recorrido ya empezado.
Escucha solo en 127.0.0.1 (este PC).
"""
import json
import os
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hmi', 'linea.html')


class HmiServer:
    def __init__(self, port=8080, info=None):
        self.history = []
        self.clients = []
        self.lock = threading.Lock()
        self.info = info or {}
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
                else:
                    self.send_error(404)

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

    def publish(self, ev):
        with self.lock:
            self.history.append(ev)
            if len(self.history) > 20000:
                self.history = self.history[-20000:]
            for q in self.clients:
                q.put(ev)

    def close(self):
        self.httpd.shutdown()
