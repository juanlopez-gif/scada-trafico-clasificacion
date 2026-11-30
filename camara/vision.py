"""Visión de la estación M4: cámara USB del PC, ROI de 4 puntos y color de la pieza (rojo / verde).

Configuración en camara/camara.json (la crea y la actualiza roi_tool.py):
    camera_index   cámara de OpenCV (en este PC: 0 = webcam del portátil, 1 = cámara del testbed)
    width, height  resolución pedida a la cámara
    roi            4 puntos [x, y] en píxeles de esa resolución (polígono sobre la pieza encima del Alvik en M4)
    colors         rangos HSV de OpenCV (H 0-180, S y V 0-255) de cada color
    min_fraction   fracción mínima de la ROI que tiene que ser de un color para aceptarlo
    frames         fotogramas seguidos con el mismo resultado para darlo por bueno
    timeout_s      tiempo máximo de detección

Decisión por fotograma: se cuentan los píxeles de la ROI dentro del rango de cada color. Gana un color si su fracción
llega a min_fraction y es al menos el doble que la del otro; si no, "ninguno". El resultado final es el primer color que
gana `frames` fotogramas seguidos.
"""
import json
import os
import threading
import time
from datetime import datetime

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'camara.json')
CAPTURES = os.path.join(HERE, 'capturas')

DEFAULT = {
    'camera_index': 1,
    'width': 1280,
    'height': 720,
    'roi': None,
    'colors': {
        # piezas del testbed: rojo anaranjado y verde. La madera de la mesa es naranja poco saturado (H ~10-20):
        # por eso el rojo pide saturación alta y la ROI debe quedar sobre el Alvik, no sobre la mesa.
        'red': {'h': [[0, 9], [165, 180]], 's_min': 130, 'v_min': 70},
        'green': {'h': [[38, 90]], 's_min': 90, 'v_min': 50},
    },
    'min_fraction': 0.06,
    'frames': 5,
    'timeout_s': 8.0,
}
BGR = {'red': (40, 40, 230), 'green': (60, 190, 60), None: (200, 200, 200)}
WARMUP_S = 1.5          # espera al abrir la cámara (exposición automática)


def load_config(path=CONFIG):
    cfg = json.loads(json.dumps(DEFAULT))
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if k != 'colors'})
        for c, rng in user.get('colors', {}).items():
            cfg['colors'][c] = rng
    return cfg


def save_config(cfg, path=CONFIG):
    cfg = dict(cfg, saved_at=datetime.now().isoformat(timespec='seconds'))
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


class Camera:
    """Lee la cámara en un hilo para tener siempre el último fotograma (las USB guardan fotogramas viejos)."""

    def __init__(self, index, width=1280, height=720):
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            raise OSError(f'no se puede abrir la cámara {index}')
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.frame, self.t = None, 0.0
        self.lock = threading.Lock()
        self.alive = True
        threading.Thread(target=self._loop, daemon=True).start()
        end = time.time() + 5
        while self.frame is None and time.time() < end:
            time.sleep(0.05)
        if self.frame is None:
            raise OSError(f'la cámara {index} no da imagen')
        # los primeros fotogramas salen quemados mientras la cámara ajusta la exposición automática
        time.sleep(WARMUP_S)

    def _loop(self):
        while self.alive:
            ok, f = self.cap.read()
            if ok:
                with self.lock:
                    self.frame, self.t = f, time.time()
            else:
                time.sleep(0.02)

    def read(self, newer_than=0.0, timeout=2.0):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if self.frame is not None and self.t > newer_than:
                    return self.frame.copy(), self.t
            time.sleep(0.01)
        raise OSError('la cámara no da fotogramas nuevos')

    def close(self):
        self.alive = False
        time.sleep(0.1)
        self.cap.release()


def roi_mask(shape, roi):
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.array(roi, np.int32)], 255)
    return mask


def scale_roi(roi, cfg, frame):
    """La ROI está en píxeles de cfg width x height; si la cámara da otra resolución, se escala."""
    h, w = frame.shape[:2]
    sx, sy = w / cfg['width'], h / cfg['height']
    return [[x * sx, y * sy] for x, y in roi]


def classify(frame, roi, cfg):
    """Un fotograma -> (color o None, {color: fracción de la ROI})."""
    mask = roi_mask(frame.shape, roi)
    area = max(1, int(cv2.countNonZero(mask)))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    frac = {}
    for name, c in cfg['colors'].items():
        m = np.zeros(frame.shape[:2], np.uint8)
        for h0, h1 in c['h']:
            m |= cv2.inRange(hsv, (h0, c['s_min'], c['v_min']), (h1, 255, 255))
        frac[name] = cv2.countNonZero(m & mask) / area
    best = max(frac, key=frac.get)
    others = [v for k, v in frac.items() if k != best]
    ok = frac[best] >= cfg['min_fraction'] and all(frac[best] >= 2 * v for v in others)
    return (best if ok else None), frac


def draw(frame, roi, color=None, frac=None, text=None):
    out = frame.copy()
    if roi:
        pts = np.array(roi, np.int32)
        cv2.polylines(out, [pts], len(roi) == 4, BGR.get(color, BGR[None]), 2)
        for i, (x, y) in enumerate(roi):
            cv2.circle(out, (int(x), int(y)), 5, (0, 220, 255), -1)
            cv2.putText(out, str(i + 1), (int(x) + 6, int(y) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)
    lines = []
    if frac is not None:
        lines.append(f'color: {color or "none"}   ' + '   '.join(f'{k} {v * 100:.0f}%' for k, v in frac.items()))
    if text:
        lines += text.split('\n')
    for i, ln in enumerate(lines):
        cv2.putText(out, ln, (10, 28 + 26 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(out, ln, (10, 28 + 26 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return out


class Detector:
    """Cámara + configuración. detect() espera `frames` resultados iguales seguidos (o timeout)."""

    def __init__(self, cfg=None):
        self.cfg = cfg or load_config()
        if not self.cfg.get('roi') or len(self.cfg['roi']) != 4:
            raise OSError('no hay ROI definida: lanza  python camara/roi_tool.py  y marca los 4 puntos')
        self.cam = Camera(self.cfg['camera_index'], self.cfg['width'], self.cfg['height'])

    def detect(self, timeout=None, save=True):
        """Devuelve dict(color, fraction, fractions, frames, seconds, image) o None si no hay decisión en el tiempo."""
        cfg = self.cfg
        timeout = cfg['timeout_s'] if timeout is None else timeout
        t0 = time.time()
        last_t, run_color, run_n, n = 0.0, None, 0, 0
        frame = roi = color = frac = None
        while time.time() - t0 < timeout:
            frame, last_t = self.cam.read(newer_than=last_t)
            roi = scale_roi(cfg['roi'], cfg, frame)
            color, frac = classify(frame, roi, cfg)
            n += 1
            if color is not None and color == run_color:
                run_n += 1
            else:
                run_color, run_n = color, (1 if color else 0)
            if run_color and run_n >= cfg['frames']:
                res = {'color': run_color, 'fraction': frac[run_color], 'fractions': frac, 'frames': n,
                       'seconds': time.time() - t0, 'image': None}
                if save:
                    res['image'] = self._save(frame, roi, run_color, frac)
                return res
        if save and frame is not None:
            self._save(frame, roi, None, frac, prefix='sin_color')
        return None

    def measure_fps(self, seconds=2.0):
        """Fotogramas nuevos por segundo que entrega la cámara (medido durante `seconds`)."""
        t0 = time.time()
        last, n = 0.0, 0
        while time.time() - t0 < seconds:
            _, last = self.cam.read(newer_than=last)
            n += 1
        return n / (time.time() - t0)

    def jpeg(self, width=640, quality=70):
        """Imagen actual para la HMI: ROI dibujada y color leído en este fotograma (no decide nada). JPEG o None."""
        try:
            frame, _ = self.cam.read(timeout=0.5)
        except OSError:
            return None
        roi = scale_roi(self.cfg['roi'], self.cfg, frame)
        color, frac = classify(frame, roi, self.cfg)
        img = draw(frame, roi, color, frac)
        h, w = img.shape[:2]
        if w > width:
            img = cv2.resize(img, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, quality])
        return buf.tobytes() if ok else None

    def _save(self, frame, roi, color, frac, prefix='det'):
        os.makedirs(CAPTURES, exist_ok=True)
        path = os.path.join(CAPTURES, f'{prefix}_{datetime.now():%Y%m%d_%H%M%S}.jpg')
        cv2.imwrite(path, draw(frame, roi, color, frac))
        return path

    def close(self):
        self.cam.close()
