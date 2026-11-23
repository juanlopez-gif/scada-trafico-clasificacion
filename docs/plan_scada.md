# Plan del SCADA (borrador, 2026-11-22)

Plan de trabajo para pasar de las pruebas sueltas del brazo a un SCADA completo de tráfico y clasificación.
Solo es el plan: no hay nada implementado de lo que se propone aquí salvo lo marcado como **hecho**.
Lo que depende de hardware o decisiones que aún no conocemos va en [Preguntas abiertas](#9-preguntas-abiertas); no se ha supuesto nada.

## 1. Objetivo

Un PC coordina la línea completa:

1. El **Alvik** lleva la pieza por la ruta y pasa por el **cruce** (semáforo LED + barrera con servo, sensores de entrada/salida).
2. En la **estación**, la **cámara** detecta el color y la posición de la pieza.
3. El **myCobot Pi 280** recoge la pieza con el **vacío (Arduino)** y la deja en el contenedor de su color.
4. El PC registra eventos y telemetría, calcula los **KPI** y los muestra en una **HMI**.

KPI del proyecto:

| KPI | Definición propuesta | Datos que necesita |
|---|---|---|
| Tasa de clasificación correcta | piezas en el contenedor correcto / piezas clasificadas | color real de cada pieza (ver pregunta abierta 4) y contenedor elegido |
| Espera media en el cruce | media de (salida del cruce − llegada al cruce) | marcas de los sensores de entrada/salida del cruce |
| Tiempo medio de ciclo del brazo | media de (fin de RELEASE − inicio del movimiento) | ya lo mide `pick_pc.ps1` (15.0–15.6 s hoy) |

## 2. Arquitectura propuesta

```
                         ┌──────────────── PC (Windows) ─────────────────┐
  Alvik (Nano ESP32) ◄──►│ conector Alvik      ┐                          │
  Cruce (semáforo,   ◄──►│ conector cruce      │                          │
   barrera, sensores)    │ conector cámara     ├─► orquestador ─► historian (SQLite)
  Cámara ───────────────►│ conector brazo ─────┤   (máquina de     │      ─► KPI
  myCobot Pi 280 ◄─SSH──►│ conector vacío ─────┘    estados)       └────► HMI (navegador)
  Arduino vacío ◄─USB───►│                                               │
                         └───────────────────────────────────────────────┘
```

- **Todo pasa por el PC.** Los dispositivos no hablan entre sí: el orquestador decide y cada conector traduce a su dispositivo.
  Así el registro de eventos es completo y las marcas de tiempo salen de un solo reloj (decisión ya tomada: la Pi pierde la hora al reiniciar).
- **Lenguaje:** Python en el PC (un entorno virtual del proyecto), sustituyendo poco a poco a los `.ps1`. Motivo: el lado de la Pi ya es
  Python y así se comparte el protocolo. Nota: el Python del PC tiene instalado el paquete `serial` equivocado (no `pyserial`); el
  entorno virtual lo evita sin tocar la instalación global.
- **Conectores con la misma forma:** `connect()`, `command(...)`, `status()`, `close()`, y cada uno publica eventos al orquestador.
  Se pueden probar uno a uno y simular los que aún no existen.

## 3. Robot (myCobot Pi 280): lo que hace falta

### 3.1 Ya hecho

- Acceso SSH por IPv6 link-local con clave dedicada; reloj y red documentados en `robot_setup.md`.
- `robot/arm_server.py` en la Pi: una sesión SSH por ciclo, órdenes `move pose:vel[:c]`, `angles`, `quit`; aborta si no lee ángulos o
  si el error supera 5° (7° en J4 sin compensar).
- Compensación de J4 v4 validada con el brazo vertical e inclinado (≤ 0.34°); aplicada en la bajada al pick.
- Poses enseñadas: `home`, `pick_approach`, `pick_approach_hi`, `pick`. Modo enseñanza (`teach.py`).
- Recogida coordinada con el vacío del Arduino: ciclo de ~15 s, pieza cogida en 3/3 ciclos.

### 3.2 Pendiente

| # | Tarea | Detalle | Criterio de aceptación |
|---|---|---|---|
| R1 | Poses de dejada | Enseñar con `teach.py` una pose (y su aproximación) por contenedor | N contenedores enseñados; 10 ciclos sin abortar por contenedor |
| R2 | Orden `place <contenedor>` | Secuencia completa pick → contenedor → home en `arm_server.py`, con la compensación de J4 donde haga falta | Un ciclo por contenedor desde el PC con un solo mensaje |
| R3 | Telemetría | Orden `telemetry` (ángulos, coordenadas y, si el firmware lo da, temperatura/tensión de servos: a comprobar en pymycobot 2.5.3); el PC la pide cada 0.5–1 s y la guarda con su hora | Serie temporal en el historian durante un ciclo, sin retrasar el movimiento |
| R4 | Estados y errores | `status` devuelve IDLE / MOVING / ERROR + último error; códigos de error fijos (lectura, error de posición, orden desconocida) | El orquestador distingue y registra cada tipo |
| R5 | Parada | Orden `stop` que detiene el movimiento en curso, y en el PC un botón de parada en la HMI que la manda y apaga el vacío | Parada en < 1 s durante un movimiento a velocidad 15 |
| R6 | Vigilancia de la sesión | Latido cada N s; si se corta el SSH, el PC lo detecta, apaga el vacío y marca el brazo en ERROR | Tirar del cable Ethernet → ERROR en la HMI y bomba apagada |
| R7 | Pick guiado por cámara | Fase 1: posición de pick fija (la pieza llega siempre al mismo sitio). Fase 2 (opcional): corregir el pick con la posición de la cámara (coordenadas o pequeño desplazamiento de J1) | Fase 1: 20 picks seguidos sin fallo |
| R8 | Recuperación tras reinicio de la Pi | Al arrancar: reloj desde el PC, `~/scada` presente, ganancia de J4 = 16 comprobada, bomba antigua apagada | Script de arranque que lo verifica y lo deja en el historian |

Notas del robot que condicionan el plan:

- **J4** depende de la ganancia 16 (dirección 21) y de la compensación; si alguien cambia de brazo o de firmware hay que re-medir (`j4_tilt_all.ps1`).
- **`get_angles()` falla a veces** (hasta 22 s seguidos una vez): por eso R4/R6 deben tratarlo como error recuperable, no colgar el ciclo.
- **Reinicio sin explicar** de la Pi (19:09 UTC del 2026-11-22): R6 y R8 lo cubren; anotar cada vez que pase.
- **Seguridad:** velocidades ≤ 15 en tramos libres y 10 cerca de la pieza mientras no haya una zona de trabajo protegida.

## 4. Vacío (Arduino UNO R4 WiFi)

- **Hecho:** firmware `vacuum_controller.ino` cargado (pin 9 bomba, pin 10 válvula, `p`/`r`/`o`), prueba y uso en la recogida.
- **Pendiente:** conector Python (puerto, respuesta exacta, reintentos y reconexión, `o` al cerrar), siguiendo el driver del proyecto
  robot1 que pasó el usuario. Buscar el puerto por número de serie USB en vez de `COM8` fijo.
- Opcional: sensor de vacío o de presencia en la ventosa para saber si la pieza está cogida (hoy solo lo ve el usuario). Sin él,
  la tasa de clasificación no detecta las piezas que se caen.

## 5. Alvik, cruce y cámara

Pendiente de conocer el hardware real (ver preguntas abiertas). Lo mínimo que necesita el SCADA de cada uno:

| Equipo | Del equipo al PC | Del PC al equipo |
|---|---|---|
| Alvik | posición/estado (en ruta, esperando en cruce, en estación), batería | arrancar, parar, continuar |
| Cruce | sensor de entrada y de salida (con hora), estado de semáforo y barrera | cambiar semáforo, subir/bajar barrera |
| Cámara | color y posición de la pieza en la estación, confianza | iniciar detección |

## 6. Historian y KPI

- **SQLite** en el PC (un archivo por sesión de pruebas o uno con columna de sesión). Tablas propuestas:
  - `events(ts, source, type, payload)`: todo lo que pasa (órdenes, respuestas, sensores, errores).
  - `arm_telemetry(ts, j1..j6, x, y, z, rx, ry, rz, ...)`.
  - `cycles(id, ts_start, ts_end, color_detected, container, ok, error)`.
  - `crossings(id, ts_in, ts_out, light_state)`.
- Los KPI se calculan con consultas sobre esas tablas (y se pueden exportar a CSV para la memoria del máster).
- Marcas de tiempo: siempre del PC, en UTC.

## 7. HMI

- Página web servida por el propio PC (en el navegador, sin instalar nada en otro equipo). Propuesta: Python (FastAPI + WebSocket)
  para compartir el código del orquestador; alternativa: Node-RED si el máster lo pide o lo prefiere (pregunta abierta 6).
- Pantallas mínimas:
  1. **Vista general:** estado de cada equipo (conectado / IDLE / ERROR), pieza actual, botón de parada.
  2. **Brazo:** ángulos en directo, último ciclo con tiempos por tramo, errores de posición.
  3. **Cruce:** semáforo, barrera, cola de espera.
  4. **KPI:** los tres indicadores, con su evolución en la sesión.
  5. **Eventos y alarmas:** lista filtrable del historian.

## 8. Fases

| Fase | Contenido | Termina cuando |
|---|---|---|
| F1 Estación del brazo | R1, R2, R4, conector de vacío en Python, orquestador mínimo (ciclo pick → contenedor elegido a mano) e historian de eventos y ciclos | Ciclos a cada contenedor desde Python, registrados en SQLite |
| F2 Telemetría y robustez | R3, R5, R6, R8 | Pruebas de parada, corte de cable y reinicio superadas |
| F3 Cámara | conector de cámara, color → contenedor, R7 fase 1 | 20 piezas clasificadas solas; tasa de clasificación calculada |
| F4 Alvik y cruce | conectores de Alvik y cruce, lógica del cruce, espera media | Recorrido completo Alvik → cruce → estación |
| F5 HMI y KPI | HMI con las 5 pantallas, KPI en directo, exportación | Demo completa de la línea con la HMI |
| F6 Validación | sesiones largas, documentación y datos para la memoria | Resultados y bitácora cerrados |

F1 y F2 solo dependen del brazo y el vacío, que ya funcionan: se pueden empezar ya. F3–F4 esperan al hardware.

## 9. Preguntas abiertas

1. **Contenedores:** ¿cuántos, de qué colores y dónde están? (necesario para R1).
2. **Cámara:** ¿qué modelo y dónde se conecta (PC, Pi o propia)? ¿la detección ya existe o hay que hacerla?
3. **Alvik y cruce:** ¿cómo se comunican (WiFi del Nano ESP32, USB, MQTT…)? ¿quién controla el semáforo y la barrera: el propio Alvik, otra placa o el PC? ¿qué sensores son?
4. **Color real de cada pieza** para la tasa de clasificación: ¿se etiqueta a mano, lo sabe el Alvik, o se toma la cámara como verdad?
5. **Llegada de la pieza a la estación:** ¿queda siempre en el mismo sitio (pick fijo) o varía (pick guiado por cámara)?
6. **HMI:** ¿hay alguna herramienta exigida por el máster (Node-RED, Ignition, WinCC…) o vale una web propia?
7. **Bomba antigua de la Pi** (GPIO20/21): ¿se retira? Hoy queda apagada al arrancar por `/boot/config.txt`.

## 10. Riesgos

| Riesgo | Efecto | Mitigación |
|---|---|---|
| Error de J4 si cambia la ganancia o el firmware | picks imprecisos | comprobación en R8; re-medir con `j4_tilt_all.ps1` |
| Lecturas vacías de `get_angles()` | ciclo colgado | timeouts y estado ERROR recuperable (R4, R6) |
| Reinicios de la Pi | se pierde la sesión y la hora | R6 + R8; reloj desde el PC |
| IPv6 link-local con índice de interfaz fijo (`%7`) | deja de conectar si cambia el adaptador | configurar en un solo sitio; opción: IP fija en la Pi |
| Pieza caída sin detectar | KPI erróneos | sensor de vacío o comprobación con la cámara tras el pick |
| Cambio de puerto del Arduino (`COM8`) | sin vacío | buscar por número de serie USB |
