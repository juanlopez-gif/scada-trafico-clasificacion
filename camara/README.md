# Cámara de la estación M4

Cámara USB conectada al PC (en este PC es la **1**; la 0 es la webcam del portátil). Mira la estación M4 y decide si la pieza
encima del Alvik es **roja** (contenedor azul) o **verde** (contenedor amarillo). Necesita OpenCV y numpy (ya instalados).

## 1. Definir la ROI (cada vez que se mueva la cámara)

Con el Alvik parado en M4 y una pieza encima:

```powershell
python camara/roi_tool.py
```

- Clic izquierdo: 4 puntos alrededor de la pieza (polígono). Clic derecho o `u`: borrar el último. `r`: borrar todos.
- En pantalla se ve la detección en directo (`color: red/green/none` y el % de la ROI de cada color). `d` la activa/desactiva.
- `s` guarda en `camara/camara.json` (y una foto de referencia en `camara/capturas/`). `q` sale.
- Que la ROI no incluya la madera de la mesa ni los contenedores.

## 2. Usarla en el recorrido

```powershell
python orquestador/recorrido.py --pick --camara
```

Al llegar el Alvik a M4, la cámara mira la ROI hasta que 5 fotogramas seguidos dan el mismo color (máximo 8 s) y solo
entonces se manda el pick con ese color. Si no ve ni rojo ni verde, avisa ("no part"), no hace pick, los tres LEDs parpadean hasta el siguiente ciclo o el fin y el Alvik vuelve a M1; la
última imagen queda en `camara/capturas/`. Si el operador declaró el color al iniciar (HMI), se compara con el de la
cámara para el KPI de exactitud. Sin `--pick`, solo detecta y hace la pausa en M4.

## Ajustes (`camara/camara.json`)

`camera_index`, `roi`, rangos HSV de cada color (`colors`), `min_fraction` (fracción mínima de la ROI, 0.06), `frames` (5) y
`timeout_s` (8). La imagen de cada detección queda en `camara/capturas/` (ignorada por git).

Con `--camara`, la HMI (http://localhost:8080) muestra la imagen en directo con la ROI y el color leído en cada fotograma.
