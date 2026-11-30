# Plan del SCADA (borrador, 2026-11-22)

Plan de trabajo para pasar de las pruebas sueltas del brazo a un SCADA completo de tráfico y clasificación.
Solo es el plan: no hay nada implementado de lo que se propone aquí salvo lo marcado como **hecho**.
Lo que depende de hardware o decisiones que aún no conocemos va en [Preguntas abiertas](#9-preguntas-abiertas); no se ha supuesto nada.

## 0. Flujo de la línea (descrito por el usuario el 2026-11-28; sustituye a lo que contradiga más abajo)

Recorrido del Alvik sobre la cinta negra con 4 marcas azules. La barrera (servo) está entre M2 y M3, con un sensor IR de
proximidad a cada lado y un semáforo de LEDs. Todo lo del cruce (servo, IR, LEDs) y el pulsador de "hay pieza" van al mismo
Arduino UNO R4 WiFi del vacío. La cámara va por USB al PC.

```
   M1 ─────────── M2 ──[IR-A]──║ barrera ║──[IR-B]── M3 ─────────── M4
 carga manual   espera      servo + semáforo R/A/V     espera a la   estación del
 + pulsador     barrera     (se lee el ángulo)         vuelta        myCobot + cámara
```

| Paso | Dónde | Qué pasa | Sensores / datos |
|---|---|---|---|
| 1 | M1 | El operador pone la pieza encima del Alvik y pulsa el botón "hay pieza" (mando de operador, no cuenta como sensor) | pulsador |
| 2 | M1 → M2 | El Alvik sigue la cinta y para en M2 (marca azul) | color y línea del Alvik |
| 3 | M2 | IR-A detecta el Alvik → semáforo amarillo, la barrera se abre **en el acto**; cuando el ángulo confirma que está abierta → verde. La orden de avanzar llega **5 s después de la detección del IR** (y con la barrera abierta) | IR-A, ángulo del servo |
| 4 | M2 → M4 | Cruza; IR-B lo detecta ya cruzado → amarillo, la barrera se cierra → rojo. **Pasa M3 sin parar** y para en M4 | IR-B, ángulo, color/línea |
| 5 | M4 | La cámara detecta el color de la pieza; el myCobot la recoge y la deja en el contenedor rojo o verde | cámara, ángulos del brazo, respuestas del vacío |
| 6 | M4 | Con el pick terminado, el Alvik gira 180° y vuelve | — |
| 7 | M4 → M3 | Para en M3; IR-B lo detecta → se abre la barrera en el acto; avanza 5 s después de la detección, con el ángulo confirmado | IR-B, ángulo del servo |
| 8 | M3 → M1 | Cruza (IR-A lo detecta ya cruzado → se cierra), **pasa M2 sin parar** y para en M1; gira 180° y espera el pulsador | IR-A, color/línea |

Semáforo: **rojo** = barrera cerrada, **amarillo** = moviéndose (abriendo o cerrando), **verde** = abierta.
Paradas del Alvik: ida M2 y M4; vuelta M3 y M1 (M3 a la ida y M2 a la vuelta se pasan sin parar).

Hecho a fecha de hoy: la ruta de 4 marcas con paradas, giros y registro de tiempos y color (120/120 tramos en dos pruebas de
10 vueltas), la recogida y clasificación por color del myCobot con el vacío del Arduino (cada pieza en su contenedor).
Falta: barrera, IR, semáforo y pulsador en el Arduino; cámara; paradas selectivas; volver a enseñar el pick sobre el Alvik;
el orquestador que lo encadena.

**Estado a 2026-11-29 (noche):** recorrido completo con pick and place probado (2/2 ciclos reales); cámara USB (índice 1) con ROI
de 4 puntos (`camara/roi_tool.py`, `camara/camara.json`) que decide el color en M4 (`recorrido.py --camara`, probado con la cámara
real y el resto simulado); HMI web en inglés (`hmi/linea.html`, directo en http://localhost:8080 y simulación). Pendiente:
historian SQLite, exportar KPI, robustez (parada del brazo, corte de SSH), sesiones largas y la prueba real con la cámara.

**Primera prueba del recorrido (2026-11-29), sin pick and place:** `orquestador/recorrido.py` encadena el Alvik y el Arduino de la
línea (pasos 1–4 y 6–8; en M4 solo una pausa). Las paradas selectivas van en el firmware del Alvik (`FOLLOW 3 1` cruza una marca sin
parar). Sin LEDs ni condensadores en esta prueba. Probado solo con simuladores; falta subir los dos firmwares y probarlo en la mesa.

### Arduino del vacío + cruce: conexiones propuestas (a confirmar con el hardware real)

| Elemento | Pin del UNO R4 | Notas |
|---|---|---|
| Bomba (ya conectada) | D9 | a la etapa de potencia; sin cambios |
| Válvula (ya conectada) | D10 | a la etapa de potencia; sin cambios |
| Servo de la barrera **SG90** (marrón GND, rojo +5 V, amarillo señal) | D3 (amarillo) | rojo a una **fuente de 5 V aparte** (pico de ~0.7 A al bloquearse); marrón a GND común con el Arduino |
| IR-A / IR-B **E18-D80NK** (marrón +5 V, azul GND, negro salida) | D4 / D5 (negro) | salida NPN de colector abierto: `INPUT_PULLUP`, **LOW = detecta**. Alcance 3–80 cm ajustable con el tornillo de detrás: ajustarlo para que solo vea el Alvik en su carril |
| Semáforo rojo / amarillo / verde | D6 / D7 / D8 | cada LED con su resistencia (220–330 Ω) |
| Pulsador "hay pieza" | D2 | a GND, con `INPUT_PULLUP` |

Sobran pines: el UNO R4 tiene 14 digitales y 6 analógicos.

Puntos a resolver antes de montarlo:
- **Ángulo:** el SG90 no devuelve su ángulo real; se usa el ángulo ordenado (`servo.read()`) más el tiempo de movimiento (decisión del usuario).
- **Alimentación:** los picos de corriente del servo pueden reiniciar el Arduino y dejar la bomba en un estado raro. Fuente de 5 V
  propia para el servo, GND común y un condensador de 470–1000 µF en la alimentación del servo.
- **Firmware:** el del vacío usa esperas bloqueantes (`delay` de 100 + 700 ms al soltar). Con la barrera en la misma placa hay que
  reescribirlo sin bloqueos (máquinas de estado con `millis`), manteniendo las órdenes `p`/`r`/`o` y sus respuestas.
- **Lógica local:** la apertura y el cierre por los IR se deciden en el propio Arduino (no depende de la WiFi ni del PC) y se informan
  al PC con eventos (`IR_A`, `BARRIER OPEN angle=..`, `BARRIER CLOSED`…). El PC solo reenvía la confirmación al Alvik para que siga.
- **Un solo programa abre el puerto USB:** el orquestador del PC tendrá que hablar con el Arduino a la vez para el vacío y para el cruce
  (hoy `pick_pc.ps1` abre COM8 en exclusiva).

Preguntas abiertas de este flujo:
1. ~~Placa de la barrera~~ **Respondida:** el mismo Arduino UNO R4 WiFi del vacío (USB al PC).
2. ~~Cierre~~ **Respondida:** lo cierra el IR del otro lado (ida: abre IR-A, cierra IR-B; vuelta al revés).
3. ~~Parada en M2 a la vuelta~~ **Respondida:** no para en M2 a la vuelta (igual que M3 a la ida); para en M1, gira y espera el pulsador.
4. ~~Salida tras abrirse~~ **Respondida:** el Alvik sigue solo en cuanto el ángulo confirma que está abierta.
5. ~~Semáforo~~ **Respondida:** LEDs rojo (cerrada), amarillo (abriendo), verde (abierta).
6. ~~Cámara~~ **Respondida en parte:** USB al PC. Falta el modelo.
7. ~~Modelos~~ **Respondida:** IR = E18-D80NK (digital, NPN); servo = SG90.
9. ~~Ángulo de la barrera~~ **Respondida:** basta con el **ángulo ordenado** (`servo.read()`); la barrera se da por abierta cuando el ángulo ordenado llega al de apertura y pasa el tiempo de movimiento del servo. No detecta un atasco.

**Sensores del proyecto (decisión del usuario):** cámara (color de la pieza), ángulos de las articulaciones del myCobot, los dos IR E18-D80NK y el sensor de color del Alvik. Ángulo de la barrera = ángulo ordenado.
8. La recogida en M4 será sobre el Alvik: hay que enseñar de nuevo la pose de pick a la altura de la pieza encima del robot.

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
