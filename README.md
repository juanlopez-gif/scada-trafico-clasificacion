# SCADA de tráfico y clasificación

Proyecto académico (máster). Un Arduino Alvik (AKX00066, Nano ESP32) transporta una pieza por una ruta con un cruce
(semáforo LED + barrera con servo, sensores de entrada/salida). En la estación, una cámara detecta color y posición y un
myCobot Pi 280 (6 GDL) hace pick-and-place al contenedor correcto. Un PC coordina, registra eventos y telemetría
articular del brazo y calcula KPI (tasa de clasificación correcta, espera media en el cruce, tiempo medio de ciclo del
brazo) que muestra en una HMI.

## Estado

| Componente | Estado |
|---|---|
| myCobot Pi 280 | Conectado por Ethernet, lectura de telemetría y movimiento verificados (2026-11-22). Ver [docs/robot_setup.md](docs/robot_setup.md). |
| Bomba de vacío | Sin conectar. |
| Alvik / cruce / cámara / HMI | Pendiente. Campos de telemetría y sensores del cruce por confirmar con el equipo real. |

## Estructura

```
robot/
  mycobot_comp.py      # compensación de posicionado de J4 (experimental, se ejecuta en la Pi: ~/scada/)
  tests/               # scripts de prueba que se ejecutan en la Pi (barridos de J4)
docs/
  robot_setup.md       # red, acceso SSH, reloj, calibración y mediciones del brazo
  BITACORA.md          # registro de cambios y decisiones
```

## Ejecutar un script en la Pi desde el PC

```powershell
Get-Content robot\tests\j4_trace.py | ssh -i $env:USERPROFILE\.ssh\mycobot_ed25519 pi@fe80::dd9d:a398:6441:a5f8%7 "python3 -"
```

Cualquier script que mueva el brazo se lanza solo con el espacio de trabajo despejado y velocidad baja (≤ 20–30).

## Prueba del recorrido (Alvik + barrera, sin pick and place)

```powershell
python orquestador/recorrido.py --pick --camara
```

Sin número fijo de vueltas: en M1 se elige desde la HMI (http://localhost:8080) iniciar un ciclo
declarando el color real de la pieza, o terminar. También vale el botón físico (sin color declarado) y las teclas r / v / ENTER / q.

Necesita el Arduino de la línea por USB (`--com COM8`, firmware `arduino/line_controller`) y el Alvik en la WiFi (`--host alvik.local`,
firmware `alvik/alvik_wifi_agv`). El Alvik empieza parado en M1 mirando a M2. Espera el pulsador "hay pieza" (o ENTER), va a M2,
espera a que IR-A abra la barrera y avanza `--espera-ir` s (3) después de la detección; cruza M3 sin parar hasta M4, pausa
`--pausa-m4` s, gira, para en M3 (IR-B, misma espera), cruza M2 sin parar hasta M1 y gira. Si algo falla manda STOP al Alvik.
Registro en `orquestador/logs/recorrido_<fecha_hora>.csv` y resumen de tiempos al final.

## HMI (simulación y directo)

`hmi/linea.html` dibuja la línea animada (Alvik, marcas, barrera, semáforo, IR, brazo, vacío, contenedores), el estado de cada
equipo, los KPI de la sesión y la lista de eventos.

- **En directo:** `recorrido.py` arranca la HMI solo; abre http://localhost:8080 mientras corre. Recibe los eventos reales
  (los mismos que el CSV del recorrido) y se pone al día si la abres a mitad. Opciones: `--hmi-puerto`, `--sin-hmi`.
- **Simulación:** abre `hmi/linea.html` con doble clic (o la dirección anterior sin orquestador). Reproduce el ciclo con los
  tiempos medidos el 2026-11-29 (`orquestador/logs/recorrido_20261129_022608.csv`): Iniciar, pausa, velocidad, pieza manual o
  automática y colores.
- Simulador de pruebas sin hardware: `orquestador/sim/` (ver su README).

## Cámara (color de la pieza en M4)

`camara/roi_tool.py` para marcar a mano la ROI (4 puntos, se guarda en `camara/camara.json`) y `--camara` en `recorrido.py`
para que en M4 la cámara decida el color antes del pick. Detalles en `camara/README.md`.

## Historian (SQLite) y OEE

Cada ejecución de `recorrido.py` guarda en `data/scada.db` (SQLite, ignorado por git) la sesión, **todos los eventos** con hora
UTC, una fila por **ciclo** (tiempos, color declarado / detectado / recogido, resultado) y los **KPI** acumulados tras cada ciclo.
El OEE (disponibilidad × rendimiento × calidad) se calcula en el PC (`orquestador/kpi.py`) y se ve en directo en la HMI.

```powershell
python orquestador/kpi_report.py                 # sesiones con su OEE
python orquestador/kpi_report.py --sesion 1      # ciclos y evolución de los KPI
python orquestador/kpi_report.py --exportar      # CSV en data/export/ para la memoria
```

Opciones del recorrido: `--ciclo-ideal 55` (s, para el rendimiento) y `--sin-historian`.
`python orquestador/kpi_report.py --marcas` resume la telemetría del Alvik en cada marca (parada o cruce, ida o vuelta): color,
sensores de línea, distancia, batería; media, desviación y rango.
