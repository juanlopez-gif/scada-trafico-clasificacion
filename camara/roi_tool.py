"""Definir a mano la ROI de la cámara (4 puntos) y probar la detección de color en directo.

Uso:
    python camara/roi_tool.py              # cámara de camara.json (por defecto la 1, la del testbed)
    python camara/roi_tool.py --cam 0      # otra cámara
Teclas en la ventana (textos en inglés, como la HMI):
    clic izquierdo   añadir punto (hasta 4; con 4 puntos, un clic nuevo vuelve a empezar)
    clic derecho / u borrar el último punto
    r                borrar todos
    s                guardar en camara/camara.json (y una foto de referencia en camara/capturas/)
    d                activar / desactivar la detección en directo
    q / ESC          salir (pregunta en la consola si hay cambios sin guardar)
Marca el polígono sobre la zona donde queda la pieza encima del Alvik parado en M4. Que no entre la madera de la mesa
(su naranja se parece al rojo) ni los contenedores.
"""
import argparse
import os
import sys
from datetime import datetime

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vision  # noqa: E402

WIN = 'ROI - station M4 (left click: point | right click/u: undo | r: reset | s: save | d: detect | q: quit)'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cam', type=int, help='índice de la cámara (por defecto el de camara.json)')
    a = ap.parse_args()
    cfg = vision.load_config()
    if a.cam is not None:
        cfg['camera_index'] = a.cam
    cam = vision.Camera(cfg['camera_index'], cfg['width'], cfg['height'])
    frame, _ = cam.read()
    h, w = frame.shape[:2]
    cfg['width'], cfg['height'] = w, h             # la ROI se guarda en píxeles de esta resolución
    pts = [list(p) for p in (cfg.get('roi') or [])]
    state = {'dirty': False, 'detect': True, 'msg': f'camera {cfg["camera_index"]}  {w}x{h}'}

    def on_mouse(ev, x, y, flags, _):
        if ev == cv2.EVENT_LBUTTONDOWN:
            if len(pts) == 4:
                pts.clear()
            pts.append([int(x), int(y)])
            state['dirty'] = True
        elif ev == cv2.EVENT_RBUTTONDOWN and pts:
            pts.pop()
            state['dirty'] = True

    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, min(w, 1280), min(h, 720))
    cv2.setMouseCallback(WIN, on_mouse)
    last_t = 0.0
    try:
        while True:
            frame, last_t = cam.read(newer_than=last_t)
            color = frac = None
            if state['detect'] and len(pts) == 4:
                color, frac = vision.classify(frame, pts, cfg)
            info = f'{len(pts)}/4 points' + ('  (unsaved)' if state['dirty'] else '  (saved)' if pts else '')
            cv2.imshow(WIN, vision.draw(frame, pts, color, frac, text=f'{info}\n{state["msg"]}'))
            k = cv2.waitKey(30) & 0xFF
            if k in (ord('q'), 27) or cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:
                break
            if k == ord('u') and pts:
                pts.pop(); state['dirty'] = True
            elif k == ord('r'):
                pts.clear(); state['dirty'] = True
            elif k == ord('d'):
                state['detect'] = not state['detect']
            elif k == ord('s'):
                if len(pts) != 4:
                    state['msg'] = 'need 4 points to save'
                    continue
                cfg['roi'] = pts
                vision.save_config(cfg)
                os.makedirs(vision.CAPTURES, exist_ok=True)
                ref = os.path.join(vision.CAPTURES, f'roi_{datetime.now():%Y%m%d_%H%M%S}.jpg')
                cv2.imwrite(ref, vision.draw(frame, pts))
                state['dirty'] = False
                state['msg'] = 'saved to camara/camara.json'
                print(f'ROI guardada en {vision.CONFIG}: {pts}\nFoto de referencia: {ref}', flush=True)
    finally:
        cam.close()
        cv2.destroyAllWindows()
    if state['dirty'] and len(pts) == 4:
        if input('Hay una ROI sin guardar. ¿Guardarla? [s/N] ').strip().lower() == 's':
            cfg['roi'] = pts
            vision.save_config(cfg)
            print(f'ROI guardada en {vision.CONFIG}')


if __name__ == '__main__':
    main()
