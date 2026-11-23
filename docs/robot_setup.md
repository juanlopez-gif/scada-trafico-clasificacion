# myCobot Pi 280: puesta en marcha y mediciones

## Red

- PC: adaptador `Ethernet` (Realtek GbE), IP fija manual 192.168.1.5/24.
- Pi: `raspberrypi.local` → 169.254.169.88 (dirección automática APIPA, sin DHCP).
- Las dos IPv4 están en subredes distintas: **por IPv4 no hay comunicación**. Se usa IPv6 link-local:
  `fe80::dd9d:a398:6441:a5f8%7` (el `%7` es el índice del adaptador Ethernet del PC; puede cambiar si cambian los adaptadores,
  compruébalo con `Get-NetAdapter`).
- Alternativa para IPv4/VNC: añadir una IP 169.254.x.x/16 al adaptador Ethernet del PC (requiere administrador).
- Servicios abiertos: SSH (22), VNC (5900). El servidor socket de pymycobot (9000) no está arrancado.

## Sistema de la Pi

- Raspbian 10 (Debian Buster), kernel 5.10.52-v7l+, armv7l. OpenSSH 7.9p1.
- pymycobot 2.5.3; brazo en `/dev/ttyAMA0` a 1 000 000 baud.
- Usuario `pi`. La contraseña es la de fábrica: conviene cambiarla (`passwd`) antes de usar una red compartida.

## Acceso SSH sin contraseña

- Clave dedicada en el PC: `%USERPROFILE%\.ssh\mycobot_ed25519` (sin passphrase, comentario `pc-scada-mycobot`),
  instalada en `~/.ssh/authorized_keys` de la Pi.
- Revocar: borrar en la Pi la línea con `pc-scada-mycobot` de `~/.ssh/authorized_keys`.

```powershell
ssh -i $env:USERPROFILE\.ssh\mycobot_ed25519 pi@fe80::dd9d:a398:6441:a5f8%7
```

## Reloj

- La Pi no tiene RTC ni internet: arrancó con fecha 2024-04-05. Se puso en hora el 2026-11-22 copiando la hora UTC del PC
  (`sudo date -u -s ...`).
- Zona horaria de fábrica: `Asia/Shanghai` (+08:00). No se ha cambiado.
- Tras un reinicio la hora volverá a ser incorrecta. **Decisión recomendada:** las marcas de tiempo de la telemetría las pone
  el PC al recibir cada dato; la hora de la Pi no se usa para registrar.

## Lecturas iniciales (2026-11-22)

- `is_power_on()` = 1, velocidad configurada 50.
- Ángulos iniciales: `[168.57, -60.55, 79.01, 66.79, 169.89, -125.77]`.
- Posición cero alcanzada: `[0.08, -0.52, -0.17, -2.02, 1.66, -1.84]`, coords `[51.3, -61.9, 410.4, ...]`.
- `[30,-20,-20,0,0,0]` a velocidad 20 → `[29.88, -20.56, -20.83, -3.07, 1.23, -1.49]`.
- `get_angles()` devuelve `[]` de forma puntual; hay que reintentar. `is_servo_enable()` devuelve `None` en este firmware.

## J4: recalibración y error de posicionado

1. `release_servo(4)` → muesca alineada a mano → `set_servo_calibration(4)` → `focus_servo(4)`.
   En la muesca, la lectura pasó de 0.87° a 0.08°.
2. Barrido sin compensar (brazo vertical, velocidad 20, error = real − objetivo, en grados):

   | Objetivo | Llegando desde abajo | Llegando desde arriba |
   |---|---|---|
   | -30 | -2.78 | -2.87 |
   | -15 | -6.70 | -2.40 |
   | 0 | -5.27 | -2.02 |
   | 15 | -3.23 | -1.73 |
   | 30 | -1.79 | -1.79 |

3. Compensación "llegar desde arriba + 2.2°" (`robot/mycobot_comp.py`). Verificación: errores 0.08, **5.59** (30°),
   -0.02, **3.36** (15°), -0.49, 0.08.
4. Traza (`robot/tests/j4_trace.py`): orden 45° subiendo → 47.1°; orden 32.2° bajando → 35.6°; orden 2.2° bajando → 0.0°.

**Conclusión:** el error de J4 depende de la zona (el peso de la muñeca tira hacia fuera de la vertical) y tiene una holgura
de unos 5°. Una compensación sin realimentación no lo corrige de forma fiable; el error medio baja de ~3° a ~1.6°, pero puede
llegar a +5.6°. Además, el efecto del peso cambiará con la postura de J2/J3, que no se ha medido.

Pendiente:
- Comprobar a mano la holgura mecánica de J4 con el brazo encendido.
- Comprobar si hay herramienta montada en el extremo (carga).
- Decidir entre aceptar ±3–5° (la cámara corrige la posición de la pieza), una corrección con realimentación o revisar el servo.

## J3: barrido de comprobación (2026-11-22)

Barrido sin compensar (`robot/tests/joint_sweep.py 3 30 20`, brazo vertical, velocidad 20). Error = real − objetivo, en grados:

| Objetivo | Subiendo | Bajando |
|---|---|---|
| -30 | -0.76 | -0.76 |
| -15 | -0.64 | -0.64 |
| 0 | -0.35 | -0.35 |
| 15 | +0.20 | +0.46 |
| 30 | +0.41 | +0.41 |

- **J3 posiciona bien:** error ≤ 0.8° y casi no cambia según el sentido (holgura ≤ 0.3° según su propio encoder).
- Al llevar J3 a +30°, **J4 (que no se movía) pasó de -0.5° a +3.95°**: la muñeca cede por su peso. Esto apunta otra vez a J4.
- Límite de la prueba: el encoder mide el eje del servo. Si el juego está entre el servo y el segmento (tornillos de la
  carcasa o del acoplamiento flojos), el barrido no lo detecta. Hay que revisarlo a mano: con el brazo encendido, mover
  suavemente el segmento; si se mueve pero la lectura no cambia, el juego es mecánico (tornillos) y no del servo.

## Prueba pasiva de holgura (2026-11-22)

`robot/tests/play_test.py 20`: brazo vertical y encendido, el usuario empuja el antebrazo durante 20 s (72 muestras).
Cuánto se movió cada articulación según su sensor (max − min, en grados): J1 0.34, **J2 1.83**, **J3 1.04**, **J4 1.57**, J5 0.00, J6 0.00.

Bajo una fuerza ligera, los servos se desvían menos de 2° según sus sensores. Si a mano el segmento se mueve claramente más
que eso, el juego está fuera del servo (tornillos de la carcasa o acoplamiento) → revisar con el brazo apagado.

## Después de apretar tornillos (2026-11-22)

- Al cortar los 12 V la Pi se reinicia: el reloj volvió a 2024 y se puso en hora otra vez. El brazo quedó plegado
  (`[0.17, -4.48, 18.1, -118.38, 26.36, -6.24]`) y se llevó a la vertical a velocidad 15 → `[0.17, -0.52, 0.17, -5.8, 2.1, -1.23]`.
- Holgura pasiva (20 s, 72 muestras), cuánto se movió cada articulación (max − min, en grados): J1 0.69, J2 1.48, J3 0.88,
  **J4 5.70**, J5 2.02, J6 0.00. J4 se quedó donde lo dejó el empuje (de -5.8 pasó a ±3) y no volvió al objetivo.

### Parámetros internos de los servos (`get_servo_data`, solo lectura)

| Dirección | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---|---|---|---|---|---|
| 21 | 32 | 32 | 32 | **8** | 8 | 8 |
| 22 | 32 | 32 | 32 | 32 | 32 | 24 |
| 23 | 0 | 0 | 0 | 0 | 0 | 0 |
| 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| 26 | 3 | 3 | 3 | 3 | 3 | 3 |
| 27 | 3 | 3 | 3 | 3 | 3 | 3 |

Si, como creo recordar, la documentación de Elephant usa estas direcciones (21 = P, 22 = D, 23 = I, 24 = fuerza mínima de arranque,
26/27 = zona insensible en cada sentido), J4–J6 tienen una ganancia P 4 veces menor que J1–J3. Eso explica que J4 ceda
por el peso de la muñeca y no corrija errores de unos 3–6°. **Sin confirmar con la documentación; no se ha cambiado ningún parámetro.**

### Cambio de parámetro en J4 (2026-11-22, autorizado por el usuario asumiendo el riesgo)

- La documentación oficial (pymycobot MyCobot_280_en.md) **no define** las direcciones de `set_servo_data`. Que la dirección 21 sea la ganancia P es una deducción.
- `set_servo_data(4, 21, 12)`: J4 pasó de **8 → 12** (comprobado leyéndolo de nuevo). Valor original: 8. Para revertir: `set_servo_data(4, 21, 8)`.
- En reposo, durante 6 s sin vibración: J4 fijo en -3.51°, rango 0.00°.
- Holgura pasiva con J4 = 12 (20 s), cuánto se movió cada articulación en grados: J1 0.69, J2 1.31, J3 0.96, **J4 5.09** (antes 5.70), J5 0.09, J6 0.00.
  Tras el empuje J4 quedó en -1.66° (no vuelve al objetivo). Mejora marginal, y no es concluyente porque la fuerza de empuje no está controlada.

### Barrido de J4 con ganancia 12 (comparable con el de ganancia 8)

`joint_sweep.py 4 30 20`, brazo vertical. Error = real − objetivo, en grados:

| Objetivo | Subiendo (8) | Subiendo (12) | Bajando (8) | Bajando (12) |
|---|---|---|---|---|
| -30 | -2.78 | -1.90 | -2.87 | -1.90 |
| -15 | -6.70 | **-3.98** | -2.40 | -1.69 |
| 0 | -5.27 | **-3.60** | -2.02 | -1.58 |
| 15 | -3.23 | -2.17 | -1.73 | -1.21 |
| 30 | -1.79 | -1.18 | -1.79 | -1.18 |

- Error absoluto medio: **3.06° → 2.04°** (−33 %). Error máximo: 6.70° → 3.98°. Diferencia entre subir y bajar en -15°: 4.3° → 2.3°.
- El efecto del cambio es claro y apoya que la dirección 21 actúa como ganancia proporcional.
- Todos los errores siguen siendo negativos (≈ -1.2 a -1.9° al bajar): queda un desfase sistemático, quizá porque el cero se movió al apretar.

### J4 con ganancia 16

- `set_servo_data(4, 21, 16)` (12 → 16), comprobado leyéndolo de nuevo. En reposo durante 6 s no vibra (rango 0.00°).
- Barrido `joint_sweep.py 4 30 20`, error en grados:

| Objetivo | Subiendo (8 / 12 / **16**) | Bajando (8 / 12 / **16**) |
|---|---|---|
| -30 | -2.78 / -1.90 / **-1.55** | -2.87 / -1.90 / **-1.55** |
| -15 | -6.70 / -3.98 / **-3.01** | -2.40 / -1.69 / **-1.43** |
| 0 | -5.27 / -3.60 / **-2.63** | -2.02 / -1.58 / **-1.23** |
| 15 | -3.23 / -2.17 / **-1.56** | -1.73 / -1.21 / **-1.03** |
| 30 | -1.79 / -1.18 / **-0.83** | -1.79 / -1.18 / **-0.83** |

- Error absoluto medio: 3.06° (8) → 2.04° (12) → **1.56° (16)**. Error máximo: 6.70° → 3.98° → **3.01°**.
- Cada aumento mejora menos que el anterior. Los errores siguen siendo todos negativos.

### J4: recalibración tras apretar (ganancia 16)

- Con la muesca alineada, J4 leía -5.27° (el apriete había movido la referencia unos 5°). `set_servo_calibration(4)` → 0.0°. La ganancia 16 se mantiene.
- Barrido `joint_sweep.py 4 30 20`, error en grados (una lectura salió vacía):

| Objetivo | Subiendo | Bajando |
|---|---|---|
| -30 | -1.64 | -1.64 |
| -15 | -3.10 | -1.43 |
| 0 | -2.81 | -1.31 |
| 15 | -2.44 | -1.38 |
| 30 | (sin lectura) | -0.21 |

- **Prácticamente igual que antes de recalibrar.** El desfase negativo no venía del cero: J4 siempre se para por debajo del
  objetivo. Encaja con un control proporcional sin término integral (dirección 23 = 0) frente a una carga constante en el
  sentido negativo (peso de la herramienta o tensión de cables). Al subir la ganancia P disminuye, pero no desaparece.
- Al bajar, el error es ya bastante constante (-1.3 a -1.6°). Opción para corregirlo: "llegar desde arriba + 1.4°" en software.

### Compensación v3 (offset 1.4°, ganancia J4 = 16, cero recalibrado)

`robot/tests/j4_verify.py` (orden 0, 30, -15, 15, -30, 0), error en grados:

| Objetivo | v1/v2 (ganancia 8) | **v3** |
|---|---|---|
| 0 | +0.08 | **+0.08** |
| 30 | +5.59 | **+2.69** |
| -15 | -0.02 | **-0.02** |
| 15 | +3.36 | **+0.38** |
| -30 | -0.49 | **-0.23** |
| 0 | +0.08 | **+0.08** |

- Error absoluto medio: 1.60° → **0.58°**. Cinco de seis puntos quedan a ±0.4°.
- Falla el caso de 30° viniendo desde abajo: sube a 45°, baja a 31.4° y se para en 32.69° (+1.3° por encima de la orden).
  Tras una subida grande, la bajada siguiente se queda corta: parece holgura al cambiar de sentido.
- Posible mejora: una corrección con realimentación (leer y reenviar una vez si |error| > 1°).

### Compensación v4 (v3 + corrección con realimentación)

Si tras el movimiento |error| > 1°, el módulo lee el ángulo real y reenvía la orden de J4 corrigiéndola (2 veces como máximo, 5° por intento como máximo).
`j4_verify.py`, error en grados (tiempo entre paréntesis):

| Objetivo | v3 | **v4** |
|---|---|---|
| 0 | +0.08 | **+0.08** (2.6 s) |
| 30 | +2.69 | **-0.12** (5.2 s, una corrección) |
| -15 | -0.02 | **-0.02** (2.3 s) |
| 15 | +0.38 | **+0.38** (4.0 s) |
| -30 | -0.23 | **-0.23** (2.3 s) |
| 0 | +0.08 | **+0.08** (3.5 s) |

- **Los seis puntos quedan a ±0.4°.** Error absoluto medio **0.15°** (sin compensar, con la ganancia original: 3.06°).
- Coste: unos 2–5 s por movimiento de J4. Hay que tenerlo en cuenta en el KPI de tiempo de ciclo del brazo.
- Validado solo con el brazo vertical y J4 entre ±30°. En otras posturas de J2/J3 hay que volver a medir.

## Bomba de vacío (2026-11-22)

- El usuario la conectó a los pines rotulados "G2" y "G5". La bomba funciona **continuamente** desde que se conectó.
- `set_basic_output(5, 0/1)` y `(2, 0/1)` (salidas de la base, como en el ejemplo de Elephant para la 280): **no cambia nada**.
- `robot/tests/pump_probe.py` (5 s por fase: base G5 = 0, base G5 = 1, Pi GPIO5 alto, Pi GPIO5 bajo): **no cambia nada**.
- Hipótesis: la bomba está alimentada directamente (5 V/GND) y el hilo de control no llega a la salida que creemos, o "G2/G5"
  son pines de otro conector (Atom del extremo). Pendiente identificar el conector físico.

### Bomba: cableado real y control (resuelto)

- Los rótulos "G2" y "G5" son **de la caja de la bomba**, no del robot: **G5 (motor) → Pi GPIO21**, **G2 (válvula) → Pi GPIO20** (BCM).
- Las dos señales son **activas a nivel bajo** (bajo = encendido o válvula abierta). Al arrancar la Pi esos pines quedan en bajo, y por eso
  la bomba funcionaba continuamente.
- `robot/tests/pump_gpio_test.py`: con los dos pines en alto se apaga; GPIO21 bajo la enciende; GPIO20 bajo abre la válvula. Confirmado por el usuario.
- Módulo `robot/pump.py` (copia en la Pi en `~/scada/`): `setup()`, `pump_on()`, `pump_off()`, `release()` y `state()`. Probado con
  `robot/tests/pump_module_test.py`: encender 3 s → soltar, el estado se lee bien.
- **Pendiente:** tras cada reinicio la bomba arranca sola hasta que se ejecuta `pump.setup()`. Solución propuesta: añadir
  `gpio=20,21=op,dh` a `/boot/config.txt` (el firmware deja los pines como salida en alto desde el arranque). No aplicado.

### Bomba: arranque apagado tras reiniciar (aplicado)

- Copia de seguridad: `/boot/config.txt.bak-20261122`. Añadido al final de `/boot/config.txt`, en una sección `[all]`:
  `gpio=20,21=op,dh` (GPIO20/21 como salida en ALTO desde el arranque, es decir, bomba apagada). Se aplica en el próximo reinicio; sin verificar todavía.

### Reinicio inesperado de la Pi durante las pruebas de la bomba

- A las 19:16 UTC la Pi llevaba 7 min encendida: se reinició sola hacia las 19:09 UTC, durante las pruebas de la bomba.
  El registro del sistema no se guarda entre arranques, así que no se puede ver la causa. `vcgencmd get_throttled` = 0x0
  (sin caídas de tensión desde este arranque).
- Como no hay RTC, cada arranque empieza en la misma fecha guardada (2024-04-06 03:17 CST). Se volvió a poner la hora.
- Hipótesis: el pico de corriente al arrancar la bomba hace caer la tensión de la Pi. Vigilar: comprobar `uptime` y
  `get_throttled` antes y después de cada `pump_on()`.
- **Verificado tras reiniciar (19:17 UTC):** al arrancar, GPIO20 y GPIO21 están como `OUTPUT level=1`, es decir, bomba apagada desde el arranque.
  Puede haber un instante muy breve en bajo antes de que el firmware aplique la configuración.
- **Prueba de tensión:** bomba encendida 3 s, midiendo cada 0.5 s. `get_throttled` = 0x0 en todo momento, tensión del núcleo 0.85 V
  estable y el identificador de arranque no cambió: la Pi no se reinició. **La bomba no provoca caídas de tensión en un encendido normal.**
  La causa del reinicio de las 19:09 sigue sin conocerse. Si se repite, conviene guardar el registro entre arranques
  (`Storage=persistent` en journald) para poder ver qué pasó.

## Modo enseñanza y primera recogida (2026-11-22)

- `robot/teach.py` (+ `teach.ps1`): suelta todos los servos, muestra los ángulos en directo y al terminar (o con Ctrl-C) vuelve
  a dar fuerza en la posición actual. Se ejecuta con `ssh -t` desde la Pi para que Ctrl-C llegue y los servos recuperen la fuerza.
- Posición de recogida enseñada a mano: `[-12.39, -91.93, 0.0, 2.37, 1.23, 36.38]`, coords `[262.4, -122.1, 81.2, -179.8, 2.9, -140.6]`
  (ventosa hacia abajo, z ≈ 81 mm). Guardada en `robot/poses.json` junto con `home` y `pick_approach` (J2 = -75°, unos 17° por encima).
- `robot/pick_demo.py`: home → aproximación → recogida (bomba) → subir → home → soltar. Velocidad 15 (10 cerca de la pieza),
  sin compensar J4. Primera ejecución:

| Paso | Tiempo | Error máximo |
|---|---|---|
| home | 4.1 s | 1.8° (J5/J6) |
| aproximación | 3.6 s | 3.4° (J4) |
| recogida | 1.7 s | 1.7° (J6); J2 0.6°, J4 1.3° |
| subir | 1.7 s | 2.6° (J2) |
| home | 4.1 s | 1.8° |

  **Ciclo total: 17.9 s** (incluye 1.5 s de succión y 1 s de válvula).

### Bomba: corrección de la lógica de la válvula

- Con la bomba encendida y GPIO20 en ALTO, el motor giraba pero **no aspiraba**. Con GPIO20 en BAJO sí aspira (confirmado por el usuario).
- Lógica correcta: **GPIO20 BAJO = válvula cerrada (aspira)**, **ALTO = válvula abierta (entra aire, suelta)**. El motor no cambia (GPIO21 BAJO = encendido).
- `robot/pump.py` v2: `pump_on()` pone los dos pines en BAJO; `release()` apaga el motor y deja la válvula abierta (reposo).
  `setup()` y el arranque (`gpio=20,21=op,dh`) dejan los dos pines en ALTO, es decir, motor apagado y válvula abierta: reposo correcto.
- Las recogidas anteriores (`pick_demo.py`) se hicieron con la válvula abierta, así que la ventosa casi no sujetaba.

### Bomba: la válvula no actúa (hardware, pendiente)

- Después de corregir la lógica, la ventosa aspiró una vez. Después dejó de hacer vacío con cualquier combinación.
- `robot/tests/valve_probe.py`: motor encendido y GPIO20 alternando bajo/alto en 4 fases de 6 s → **ninguna fase aspira**.
- Prueba de clic: GPIO20 alternando 6 veces con el motor apagado → **la válvula no hace ningún clic**. La señal de la Pi sí cambia (comprobado con raspi-gpio).
- Diagnóstico: la válvula no se activa, por fallo de hardware o de cableado: hilo G2 ↔ GPIO20 flojo, falta de alimentación de 5 V/GND en la caja,
  o válvula/driver averiado. Que funcionara una vez y luego dejara de hacerlo apunta a una conexión floja o a alimentación insuficiente.
- Comprobaciones propuestas: medir con un polímetro G2 de la caja respecto a GND (≈0 V en bajo, ≈3.3 V en alto); revisar los 5 V/GND de la caja;
  intercambiar los hilos G2/G5 entre GPIO20/21 para descartar el pin de la Pi.

## J4 con el brazo inclinado (2026-11-22)

Prueba `robot/tests/j4_tilt_test.py <mid|approach> <raw|comp>` (todas las pasadas con `robot/tests/j4_tilt_all.ps1`).
J4 a velocidad 20, objetivos 0, 30, -15, 15, -30, 0 (media) o 0, 15, -10, 10, -15, 0 (aproximación, más cerca de la mesa).

| Postura | Sin compensar: error medio / máx. | Compensación v4: error medio / máx. |
|---|---|---|
| media (J2 = -45°) | -2.43° / 3.86° | -0.26° / 0.30° |
| aproximación de la recogida (J2 = -75°) | -2.50° / 3.67° | -0.13° / 0.34° |

Conclusión: la compensación v4 (`OFFSET_DEG` = 1.4°, ganancia de J4 = 16) es válida también con el brazo inclinado, con error ≤ 0.34°.
Las demás articulaciones se mantienen a ≤ 1.8° de la postura durante el barrido.

## Recogida coordinada desde el PC (2026-11-22)

El vacío lo controla un Arduino UNO R4 WiFi en el PC (COM8, ver `arduino/README.md`). El brazo se controla con una sola sesión SSH
(`robot/arm_server.py`). Con `arduino/tools/pick_pc.ps1` el ciclo pasa de 20.7 s (una sesión SSH por tramo) a 13.4 s.
