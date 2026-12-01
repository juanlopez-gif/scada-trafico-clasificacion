# Bitácora

## 2026-11-22

- **Robot identificado:** myCobot Pi 280 conectado por Ethernet al PC. Acceso por IPv6 link-local, porque el PC tiene una IP fija
  192.168.1.5 y la Pi está en APIPA 169.254.169.88. Detalles en `robot_setup.md`.
- **Clave SSH dedicada** `mycobot_ed25519` instalada en la Pi, para lanzar scripts desde el PC sin teclear la contraseña.
- **Prueba de movimiento:** J6 ±10°, posición cero, `[30,-20,-20,0,0,0]` y vuelta. Todo correcto a velocidad 20.
- **Reloj de la Pi** puesto en hora con la hora UTC del PC. Decisión: las marcas de tiempo las pone el PC (la Pi pierde la
  hora al reiniciar).
- **J4 recalibrado** (cero en la muesca). Persiste un error de posicionado de 2–7° que depende de la zona y del sentido.
- **Compensación de J4** (`robot/mycobot_comp.py`, copia en la Pi en `~/scada/`): llegar siempre desde arriba y sumar +2.2°.
  - v1: aproximación fija de +8°.
  - v2: aproximación de +15° y bajada mínima de 5°.
  - Las dos fallan para objetivos positivos (+3.4°, +5.6°). La traza mostró que la causa es la dependencia de la zona, no la
    bajada final. Se deja como **experimental**, sin usarla en producción.
- **Repositorio creado.**
- **J3 revisado** (barrido ±30°): posiciona bien (≤ 0.8°, sin efecto del sentido). Durante el barrido J4 cedió hasta ~4° por
  el peso de la muñeca. Pendiente revisar a mano si hay juego mecánico (tornillos) que el encoder no ve.
- Añadidos `robot/tests/joint_sweep.py` (barrido genérico de una articulación) y `robot/tests/play_test.py` (prueba pasiva de holgura).
- **Prueba pasiva de holgura:** según los sensores, J2 1.8°, J3 1.0° y J4 1.6° bajo empuje manual. Pendiente que el usuario compare con
  el movimiento que nota a mano (si es mayor, el juego es mecánico, de tornillos).
- **Conclusión de la holgura:** el usuario nota a mano un juego claramente mayor que los 1–2° que miden los sensores → el juego
  es mecánico, fuera del servo (tornillos o acoplamiento del antebrazo). Siguiente paso: apretar con el brazo apagado y repetir
  `play_test.py`, la comprobación del cero y `joint_sweep.py 4`.
- **Tras apretar:** J3 bien (0.9° bajo empuje). J4 cede 5.7° y no vuelve a su objetivo. Leídos los parámetros de los servos:
  la dirección 21 (¿ganancia P?) vale 8 en J4–J6 frente a 32 en J1–J3. Posible causa del error de J4. Sin cambios todavía.
- **J4, dirección 21: 8 → 12** (usuario asume el riesgo; significado no documentado). Sin vibración en reposo. Revertir con `set_servo_data(4,21,8)`.
- Holgura con J4 = 12: J4 5.09° (antes 5.70°). Mejora marginal, no concluyente; pendiente el barrido de J4 para comparar.
- **Barrido de J4 con ganancia 12:** error medio de 3.06° a 2.04°, máximo de 6.7° a 4.0°. Se mantiene el valor 12.
- **J4, dirección 21: 12 → 16.** Sin vibración. Error medio de 2.04° a 1.56° (3.06° con el valor original 8). Se mantiene 16.
- **J4 recalibrado tras apretar** (la referencia se había movido unos 5°). El barrido no cambia: el desfase de -1.3 a -3° es un error
  permanente del servo (sin término integral), no del cero. Propuesta: compensación "llegar desde arriba + 1.4°".
- **Compensación v3** (`OFFSET_DEG` 2.2 → 1.4), copiada a la Pi: error medio 0.58° (antes 1.60°), 5/6 puntos a ±0.4°. Falla 30° viniendo desde abajo (+2.7°).
- **Compensación v4** (corrección con realimentación, copiada a la Pi): los 6 puntos a ±0.4°, error medio 0.15°. Validada solo con el brazo vertical.
- **Bomba de vacío:** funciona siempre. Ni las salidas G2/G5 de la base ni el GPIO5 de la Pi la controlan. Pendiente identificar el conector.
- **Bomba resuelta:** caja G5 → GPIO21 (motor), caja G2 → GPIO20 (válvula), activas a nivel bajo. Módulo `robot/pump.py` probado.
  Pendiente que arranque apagada tras reiniciar (`gpio=20,21=op,dh` en `/boot/config.txt`).
- **Arranque con la bomba apagada verificado** tras reiniciar. Prueba de tensión con la bomba 3 s: sin caídas de tensión ni reinicio.
  El reinicio de las 19:09 sigue sin explicación.
- **Modo enseñanza** (`robot/teach.py`) y **primera recogida** (`robot/pick_demo.py`, poses en `robot/poses.json`): ciclo de 17.9 s, error en la posición de recogida ≤ 1.7°.
- `pick_demo.py` acepta como argumento los segundos de succión (por defecto 1.5). Repetición con 3 s: ciclo de 16.5 s. En la recogida J2 llega a -91.14° (enseñado -91.93°), unos 0.8° más alto.
- **Válvula de la bomba invertida:** BAJO = cerrada. Corregido en `robot/pump.py` v2. Las recogidas anteriores se hicieron con la válvula abierta.
- **Válvula de la bomba sin actuar** (no hace clic aunque GPIO20 cambia). Fallo de hardware o de cableado; pendiente revisión física.
- **Vacío nuevo con Arduino** (propio del usuario, sustituye a la caja de bomba de la Pi). Placa **Arduino UNO R4 WiFi** (USB 2341:1002) en el PC, COM8.
  Firmware `arduino/vacuum_controller/vacuum_controller.ino` (copiado del proyecto robot1 del usuario): pin 9 bomba (ALTO = encendida),
  pin 10 válvula (ALTO = abierta), 9600 baudios, comandos `p`/`r`/`o` → `PICK`/`RELEASE`/`OFF`. Instalado `arduino-cli` 1.6.0 (winget, ArduinoSA.CLI),
  core `arduino:renesas_uno` 1.5.3 ya presente. Compilado y subido (`--fqbn arduino:renesas_uno:unor4wifi`).
  Prueba `arduino/tools/vacuum_test.ps1` (PICK 5 s → RELEASE → OFF): las tres respuestas OK. El R4 no se reinicia al abrir el puerto, así que
  no aparece el mensaje de arranque (a diferencia del Uno R3). Confirmado por el usuario: la bomba aspira y la válvula suelta.
- **El vacío lo controla el PC** (decisión del usuario). Nuevos `robot/arm_move.py` (en la Pi: recorre poses de `poses.json`, `pose:velocidad`,
  sale con código 2 si no puede leer ángulos o el error pasa de 5°, `--dry-run` sin mover) y `arduino/tools/pick_pc.ps1` (en el PC: brazo por SSH +
  vacío por COM8; home → aproximación → pick → `p` → espera → aproximación → home → `r`; se para si falla un tramo y manda `o` al salir).
  `arm_move.py` copiado a la Pi. Prueba en seco (sin mover el brazo): correcta. `robot/pump.py` y `pick_demo.py` quedan para la caja de bomba antigua.
- **Primera recogida real con `pick_pc.ps1`** (succión 1.5 s): ciclo de 20.7 s, sin abortos; el Arduino respondió PICK/RELEASE OK.
  Error en la posición de recogida ≤ 1.9° (J2 llega a -91.58°, enseñado -91.93°). Unos 4.5 s del ciclo se van en abrir las dos sesiones SSH. **Confirmado por el usuario: cogió la pieza y la soltó en el cero.**
- **Tiempo de ciclo reducido** (pedido por el usuario): nuevo `robot/arm_server.py` (en la Pi; una sola sesión SSH por ciclo, órdenes `move`/`angles`/`quit`
  por stdin, sondeo de parada cada 0.25 s en lugar de 0.4 s) y `pick_pc.ps1` v2 (lo usa; espera la respuesta del Arduino en lugar de 1 s fijo;
  opciones `-Cycles` y `-Gap`). Problema encontrado: PowerShell 5.1 antepone un BOM UTF-8 a lo que escribe en stdin → el servidor descarta
  caracteres no ASCII y el PC escribe bytes ASCII directamente. Mismas velocidades (15 / 10).
  **3 recogidas seguidas: 13.5, 13.4 y 13.4 s** (antes 20.7 s, −35 %). Error en la recogida ≤ 1.9° y repetible entre ciclos.
  Tramos: home 0.9 s, aproximación 3.5 s, bajada 1.5 s, succión 2.0 s, subida 1.5 s, vuelta a home 3.9 s.
- **J4 con el brazo inclinado** (`robot/tests/j4_tilt_test.py`, lanzado con `j4_tilt_all.ps1`; J4 a velocidad 20, 6 objetivos por pasada):

  | Postura | Sin compensar: error medio / máx. | Compensación v4: error medio / máx. |
  |---|---|---|
  | media (J2 = -45°, J4 ±30°) | -2.43° / 3.86° | -0.26° / 0.30° |
  | aproximación de la recogida (J2 = -75°, J4 ±15°) | -2.50° / 3.67° | -0.13° / 0.34° |

  La compensación v4 vale también con el brazo inclinado; no hace falta cambiar `OFFSET_DEG`. Cuesta ~1–1.5 s más por movimiento de J4.
  Sin compensar, J4 queda siempre por debajo y el error es mayor llegando desde abajo (3.5–3.9°), igual que con el brazo vertical.
  Nota: la recogida (`arm_server.py`) aún usa `send_angles` sin compensar (J4 queda +1.1..+1.3° en pick y ~-3° en la aproximación).
- **Compensación de J4 en la bajada al pick** (pedido por el usuario): `arm_server.py` acepta `pose:vel:c` (usa `send_angles_comp`) y
  `pick_pc.ps1` baja con `pick:10:c`. 3 ciclos: **J4 en el pick a +0.44°, 0.00° y +0.09°** (antes +1.05..+1.32°); resto de articulaciones ≤ 1.8°.
  Coste: la bajada pasa de 1.5 s a 6.5 s → **ciclo de 18.4–18.7 s** (antes 13.4 s). El tiempo extra sale de la subida previa de J4 (+15°)
  y de las esperas de `wait_still` (0.6 s + sondeo cada 0.4 s). Posible mejora: dejar J4 alto ya en la aproximación para que la bajada
  llegue desde arriba sin el movimiento extra.
- **Recorte de la recogida compensada** (pedido por el usuario): nueva pose `pick_approach_hi` (aproximación con J4 = 17.37°, 15° por encima
  del pick) para que la bajada compensada llegue a J4 desde arriba sin el movimiento extra; `mycobot_comp.wait_still` toma la espera de
  `WAIT_START_S` / `WAIT_PERIOD_S` (por defecto 0.6 / 0.4 s, sin cambios para los scripts de prueba) y `arm_server.py` los baja a 0.4 / 0.25 s.
  3 ciclos: **15.7, 16.0 y 16.0 s** (antes 18.4–18.7 s; sin compensar 13.4 s). Bajada compensada 3.7–4.1 s (antes 6.5 s).
  **J4 en el pick: -0.53°, 0.00° y -0.35°.** Resto de articulaciones ≤ 1.8°.
  Aviso: al subir, J4 queda a -4.1..-4.6° en `pick_approach` (sin compensar, llegando desde arriba), cerca del límite de aborto de 5°.
- **Margen de J4 en la subida** (pedido por el usuario): `arm_server.py` usa límite de aborto por articulación: 5° en general y 7° para J4 en
  pasos sin compensar (`MAX_ERR_J4_RAW_DEG`), porque su error sistemático medido llega a -4.6°. En pasos compensados (`:c`) J4 sigue a 5°.
  No cambia ningún movimiento. Comprobado en la Pi con los errores reales de la subida (-4.56° → no aborta) y casos límite.
- **Repetición de 3 ciclos** con la versión del commit 0992230: **15.3, 15.0 y 15.6 s**, sin abortos. J4 en el pick: -0.18°, -0.44° y +0.35°.
  Resto de articulaciones en el pick ≤ 1.8° (J6 -1.6..-1.8°, J2 +0.8..+0.9°). J4 en la subida: -3.95..-4.39° (por debajo del nuevo límite de 7°). **Confirmado por el usuario: cogió la pieza en los 3 ciclos.**
- **Plan del SCADA** (`docs/plan_scada.md`, pedido por el usuario; solo plan, sin implementar): arquitectura con el PC como orquestador
  (conectores por equipo, historian SQLite, KPI, HMI web), tareas pendientes del brazo (R1–R8), vacío, Alvik/cruce/cámara, fases F1–F6,
  preguntas abiertas (contenedores, cámara, comunicación del Alvik y del cruce, color real, HMI exigida) y riesgos.
- **Prueba de 3 ciclos tras subir el plan (22:31 local):** ciclo 1 de 18.9 s (el brazo partía de una postura fuera del cero,
  `[22.6, 22.9, -31.4, -106.3, 13.6, 64.7]`, y el primer `home` tardó 4.5 s), ciclo 2 de 15.3 s; J4 en el pick -0.44° en ambos.
  **El ciclo 3 abortó** antes de bajar: `get_angles()` devuelve `[]` de forma continua (0/20 lecturas buenas en 10 s, minutos después).
  La bomba no llegó a encenderse. La Pi se había apagado y reiniciado entre las pruebas (apagado registrado a las 03:17 UTC, arranque con
  recuperación del sistema de archivos EXT4; el enlace Ethernet cayó y volvió a los 4–5 min del arranque). Sin limitación de tensión
  (`throttled=0x0`). Pendiente: saber si el reinicio fue manual y recuperar la comunicación con la base del brazo.
- **Reinicio del robot por el usuario (22:34 local):** la base vuelve a responder (20/20 lecturas buenas). J4 conserva la ganancia 16 (dir. 21),
  GPIO20/21 en ALTO (bomba antigua apagada), sin limitación de tensión. Reloj de la Pi puesto con la hora UTC del PC.
  El brazo arranca con J4 en -107.3° (muñeca doblada), igual que al empezar la prueba anterior: la vuelta a `home` mueve J4 ~107°.
- **Tras el reinicio:** brazo llevado al cero (J4 venía de -107°). Nueva prueba de 3 ciclos (22:35): el ciclo 1 cogió la pieza y **abortó al
  volver a home** (`get_angles()` vacío). El usuario confirma que la bomba quedó apagada (el Arduino respondió `OFF` 3 veces) y la pieza suelta.
- **Diagnóstico del fallo de lectura:** no es la Pi (sin reinicio, sin limitación de tensión) ni el bus entero: J1–J5 responden al encoder 10/10
  y todos los servos responden a `get_servo_data`, pero **J6 no devuelve su encoder (0/10)**, y basta un servo sin posición para que
  `get_angles()` y `get_coords()` devuelvan `[]`. `focus_servo(6)` no lo recupera; el reinicio del robot sí (temporalmente).
  Hipótesis (sin confirmar): J6 se bloquea o entra en protección por el tubo de vacío o el cable que tiran de la muñeca al girar J6 a ~36°
  en cada ciclo, o hay un conector de J6 flojo. Nuevo `robot/tests/servo_check.py` (sin mover) para ver qué articulación falla.
- **Recogida sin girar J6** (decisión del usuario): en `robot/poses.json`, J6 = 0 en `pick`, `pick_approach` y `pick_approach_hi`
  (enseñado 36.38°, guardado en `_pick_taught_j6`). La ventosa es redonda y J6 gira sobre su eje, así que no cambia la posición de agarre.
  Copiado a la Pi. J6 sigue sin dar su encoder (0/10) hasta reiniciar el robot.
- **Reinicio del robot y 3 ciclos con J6 = 0 (22:42):** antes, `servo_check.py` 10/10 en las 6 articulaciones (J4 vuelve a arrancar caído a -106°;
  llevado al cero a velocidad 10 en 9.7 s). **3 ciclos de 15.3 s, sin abortos.** J4 en el pick: +0.70°, -0.18°, -0.18°. J6 se queda en 1.23° todo el
  ciclo (ya no gira). Después, J6 sigue respondiendo (5/5). **Confirmado por el usuario: cogió la pieza en los 3 ciclos.** Pendiente: confirmar con más ciclos que J6 no vuelve a fallar.
- **Prueba larga: 10 ciclos seguidos con J6 = 0 (22:44–22:49):** los 10 de **15.3 s**, sin abortos. J4 en el pick entre -0.27° y +0.09°;
  resto de articulaciones ≤ 1.8°. J4 en la subida -4.65..-4.83° (límite 7°). Tras la prueba, `servo_check.py`: las 6 articulaciones 5/5.
  J6 no vuelve a fallar con 13 ciclos seguidos desde el reinicio → se da por buena la hipótesis del tubo/J6 girando. **Confirmado por el usuario: cogió la pieza en los 10 ciclos.**

## 2026-11-23

- **Dos contenedores: rojo y verde** (dato del usuario). Nuevo `robot/teach_record.py` (+ `teach_record.ps1`): suelta los servos y graba la posición
  con ESPACIO (`u` borra, `q` termina), guardando al momento en `~/scada/taught/`. El usuario grabó `place_red_approach`, `place_red`,
  `place_green_approach` y `place_green` (copia en `robot/taught/teach_20261123_035349.json`, añadidas a `poses.json`).
  Observación: `place_green_approach` quedó en el lado del rojo (y = -91 mm) y no encima del verde (y = +52 mm); el usuario lo da por bueno.
- **`pick_pc.ps1 -Colors red,green`:** un ciclo por color, sin pausa: cero → pick (compensado) → `p` → aproximación de recogida →
  `place_<color>_approach` → `place_<color>` → `r` → `place_<color>_approach` → cero.
  **Primera clasificación: rojo 25.2 s, verde 25.6 s, sin abortos.** Error en `place_red` ≤ 2.7° (J4), en `place_green` ≤ 3.5° (J4).
- **Corrección tras la prueba:** el Arduino responde `RELEASE` antes de abrir la válvula (100 ms + 700 ms), y el brazo empezaba a subir a la vez.
  Añadida una espera `-ReleaseWait` (1 s por defecto) antes de levantar desde el contenedor.
- El usuario confirma que la primera clasificación (rojo + verde) **funcionó bien**. **Repetición con la espera de 1 s tras soltar:** rojo 26.3 s,
  verde 26.9 s, sin abortos; J4 en el pick 0.00° / -0.18°; error en las posiciones de dejada ≤ 3.9° (J4, sin compensar). **Confirmado por el usuario: cada pieza en su contenedor.**
- **Repetición de la clasificación (23:06):** rojo 26.2 s, verde 26.6 s, sin abortos. J4 en el pick +1.67° (rojo, por encima de la tolerancia de
  corrección de 1°: la compensación no lo bajó más) y 0.00° (verde). Error en las dejadas ≤ 3.95° (J4). **Confirmado por el usuario: cada pieza en su contenedor.**

## 2026-11-28

- **Inicio del Alvik.** Mesa blanca con cinta negra como carretera (dato del usuario). Recomendación para la marca de parada: **azul mate**
  (contrasta con blanco y negro y no se confunde con las piezas rojas y verdes de la estación; amarillo descartado por parecerse al blanco).
  Esquema en `docs/img/alvik_marca_azul.png` (generado con `docs/img/draw_alvik_marker.py`): marca de 3–4 cm a lo largo que tapa todo el
  ancho de la cinta. Pendiente: medir el sensor de color sobre blanco, negro y azul reales antes de fijar umbrales.
- **Programa del Alvik** `alvik/alvik_line_stop/alvik_line_stop.ino` (C++, librería oficial Arduino_Alvik 1.1.1, núcleo `arduino:esp32` 2.0.18):
  órdenes por USB a 115200 (`g` avanzar, `s` parar, `r` lectura, `m` continuo, `+/-` velocidad, `?` ayuda). Para solo en azul (2 lecturas seguidas
  de `blue`/`light_blue`), si pierde la línea (suma de los 3 sensores < `LINE_MIN`), si lo levantan o a los 60 s; no arranca fuera de la cinta.
  Consola en el PC: `alvik/tools/alvik.ps1` (interactiva o `-Send`). Instalados `arduino:esp32` y `Arduino_Alvik` (permiso del usuario) y el
  driver DFU de la Nano ESP32 (`dpinst`, el usuario aceptó la ventana de administrador).
- Fallo corregido antes de moverlo: la librería da las etiquetas en minúsculas (`blue`, `light_blue`); el programa comparaba con mayúsculas.
- **La placa se quedaba en modo de carga (ROM, USB 303A:1001, COM9):** el núcleo ESP32 (`USBCDC.cpp`) reinicia en modo de carga al ver la
  secuencia DTR/RTS que usa esptool, y la consola la generaba al abrir/cerrar el puerto. La marca (`RTC_CNTL_OPTION1`, 0x6000812C bit 0) sobrevive
  al botón de reset. Solución: `alvik.ps1` abre con DTR y RTS activos y baja primero DTR al cerrar; para recuperar la placa sin quitar la
  alimentación: `esptool --chip esp32s3 --port COM9 --after hard_reset write_mem 0x6000812C 0 0x1`. Comprobado: tras dos lecturas sigue en modo normal.
- **Medidas de los sensores** (sin mover): blanco → línea 49/48/49 (suma ~146), color `white`/`yellow` (saturación 0.11, al límite);
  cinta negra → línea 687/702/604 (suma ~1990), color `black`. `LINE_MIN = 300` queda entre ambos. Falta medir la marca azul.
- **Control por WiFi (decisión del usuario: TCP + supervisor Python, sin ROS; misma estructura cmd/status que el proyecto agv_alvik_microros).**
  - Firmware `alvik/alvik_wifi_agv/alvik_wifi_agv.ino`: WiFi (credenciales en `arduino_secrets.h`, fuera de git; plantilla `.example`), servidor
    TCP en el puerto 5000 y mDNS `alvik.local`. Órdenes `PING, STATUS, FOLLOW, MOVE <cm>, TURN <deg>, ROTATE_180, SPEED <rpm>, STOP`; respuestas
    `ACK <orden>`, `DETECTED BLUE`, `<orden> COMPLETE`, `IDLE`, `STOPPED <motivo>`, `ERROR`, `HB` cada 1 s. Seguridad: LINE_LOST en FOLLOW y MOVE
    hacia delante, LIFTED, TIMEOUT y NO_LINK (sin mensajes del PC 3 s o conexión caída). FOLLOW arrancando sobre el azul ignora la marca hasta salir.
    Azul por HSV (no por la etiqueta de la librería). Compila; aún no subido.
  - Supervisor `alvik/supervisor.py` (solo biblioteca estándar): una orden cada vez, espera la confirmación, PING cada 1 s, STOP con Ctrl-C,
    registro CSV con hora UTC del PC en `alvik/logs/` (fuera de git). Probado contra un robot simulado (secuencia correcta y parada ante `STOPPED`).
  - Red: el PC estaba en eduroam (WPA2-Enterprise, 5 GHz, no apta). El usuario indica la red **ISECapstone** (2,4 GHz, WPA2-Personal, señal 89 %).
    El PC también tiene que conectarse a ISECapstone para hablar con el robot.
- **Firmware WiFi subido** (credenciales escritas por el usuario). El Alvik entra en ISECapstone con IP 192.168.0.240 (PC 192.168.0.193);
  `supervisor.py status` responde por `alvik.local` y por IP (READY, STATUS, HB, PONG; ping 35–91 ms). Batería 99 %. Sin mover el robot todavía.
- El usuario confirma que `supervisor.py follow` **funciona muy bien** (avanza por la cinta y para en el azul).
- **Ruta de 4 marcas azules con avance manual** (pedido por el usuario). Firmware v2: `FOLLOW [cm]` ignora el azul durante los primeros cm
  (por defecto 3 cm, medidos con la posición de las ruedas) para poder arrancar encima de una marca (antes salía y volvía a parar en la misma);
  velocidad 15 → 25 RPM con la ganancia proporcional a la velocidad (KP = 1.33·RPM). Supervisor: `ruta` (`--marks 4 --start 1`): ENTER avanza
  a la siguiente marca; en la marca 4 y al volver a la 1 hace `ROTATE_180` solo; `s` para, `e` estado, `p N` fija la marca. Si falla el giro, el
  siguiente ENTER lo reintenta (fallo encontrado y corregido con el robot simulado: el contador seguía sumando). Subido y comprobado por WiFi
  (`rpm=25 ignore_cm=3.0`); pendiente la prueba real de la ruta.
- **Primera prueba de la ruta: se paraba en todas las marcas con `LINE_LOST`** (no `DETECTED BLUE`). Diagnóstico: las marcas (2–3 cm, dato del
  usuario) reflejan el IR de los sensores de línea como blanco (parado sobre una marca: suma 199, blanco ~146) y esos sensores pisan la marca antes
  que el sensor de color, así que frenaba antes de ver el azul (la medida anterior de 1880 era con el sensor de color sobre la marca y los de línea
  ya fuera). **Firmware v3:** si la línea desaparece de golpe yendo centrado (|e| ≤ 0.5), cruza recto a 15 RPM un máximo de 4 cm buscando el azul
  (`DETECTED BLUE`) o la línea (sigue); si no, `LINE_LOST`. Si iba desviado, frena al instante como antes. FOLLOW puede arrancar sobre una marca.
  Cada parada que no sea por orden envía antes un `STATUS` con los sensores. Mensajes `INFO` con los cm cruzados para ajustar. Subido. **El usuario confirma que la ruta funciona bien con v3.**
- **Registro por marca** (pedido por el usuario): `supervisor.py ruta` guarda en `alvik/logs/ruta_<fecha_hora>.csv` una fila por tramo y por giro
  (hora UTC del PC de salida y llegada, duración, desde→hasta, sentido, resultado/motivo, cm cruzados recto sobre la marca, HSV y sensores de
  línea parado sobre la marca de llegada, batería) y al salir imprime un resumen (tiempos por tramo, cruces, rango de tono, fallos, giros).
  Nuevo modo automático `--auto N` (N vueltas 1→4→1, pausa `--pause` s en cada marca, se detiene al primer fallo). Firmware sin cambios.
  Probado contra el robot simulado (6 tramos + 2 giros, CSV y resumen correctos).
- **Prueba de 10 vueltas automáticas (19:05–19:13 local, `alvik/logs/ruta_20261129_000504.csv`): 60/60 tramos y 20/20 giros sin fallos.**
  - Tiempos medios: 1→2 6.47 s, 2→3 5.10, 3→4 6.15, 4→3 4.59, 3→2 5.17, 2→1 7.74 (desviación 0.05–0.13 s; 1→2 0.46 s por el primer tramo,
    7.84 s, que salió de la colocación a mano). Giro 180 medio 2.17 s. Una vuelta 1→4→1: ~35 s de marcha + ~4.3 s de giros.
  - Los tramos que salen de un extremo son más cortos que los de llegada (4→3 −1.6 s frente a 3→4; 1→2 −1.3 s frente a 2→1): al girar 180 sobre
    el eje de las ruedas, los sensores delanteros quedan unos centímetros más adelantados en el nuevo sentido. Es sistemático, no un fallo.
  - Cruce recto sobre la marca: 40/60 tramos, 0.6–1.8 cm (límite 4 cm). En la marca 3 nunca hizo falta (los sensores de línea siguen viendo negro).
  - Color parado sobre la marca: H 206–240, S ≥ 0.82, **V 0.04–0.10 (11 lecturas en 0.04, justo en el umbral `BLUE_V_MIN`)**; azul confirmado 60/60.
    El margen de V es escaso: el negro da V = 0.00, así que se puede bajar `BLUE_V_MIN` a 0.02 (y abrir H a 195–265) sin riesgo de confundirlo.
  - Batería 97 → 96 %.
- **Firmware v4:** margen del azul ampliado a H 195–265, S ≥ 0.5, **V ≥ 0.02** (antes H 200–260, V ≥ 0.04). `STATUS` muestra `blue_v_min`.
  Subido y comprobado por WiFi (`blue_v_min=0.02`; sobre blanco `blue=0`). Pendiente: repetir las 10 vueltas.
- **10 vueltas con v4 (19:20–19:29, `ruta_20261129_002059.csv`): otra vez 60/60 tramos y 20/20 giros sin fallos.** Tiempos casi iguales
  (1→2 6.35 s, 2→3 5.07, 3→4 6.17, 4→3 4.54, 3→2 5.08, 2→1 7.80; giro 2.15 s; marcha total 350 s frente a 352 s). Cruce recto 0.4–1.4 cm.
  **Pero el brillo del azul bajó:** V media 0.062 → 0.039; 26/60 llegadas con V < 0.04 (con el umbral de v3 habrían quedado fuera, así que la
  ampliación era necesaria) y 8/60 justo en 0.02, el nuevo umbral. H = 240.0 exacto en 27/60 (posible recorte de la normalización del sensor).
  Conclusión: el brillo V no es fiable para distinguir el azul (depende de la luz); lo que separa de verdad es la saturación (azul ≥ 0.82,
  negro 0.00, blanco 0.11). Propuesta: calibrar el sensor de color sobre el blanco y el negro de la mesa (`color_calibration` de la librería)
  y volver a medir antes de tocar más umbrales.
- El usuario aclara que **hay varios tipos de azul** en las marcas (explica la variación de H 206–240 y de V entre marcas) y que, como funciona,
  se deja así: **no se calibra el sensor de color por ahora**. Umbrales v4 (H 195–265, S ≥ 0.5, V ≥ 0.02).
- **Flujo definitivo de la línea** (descrito por el usuario): M1 carga manual → para en M2 → IR de proximidad antes de la barrera la abre
  (servo, se lee el ángulo) → pasa M3 sin parar → para en M4: cámara detecta el color, el myCobot recoge y clasifica → giro 180 → para en M3,
  otro IR abre la barrera → vuelta. Los IR abren y cierran la barrera. Pulsadores descartados como sensores (un pulsador que pulsa una persona
  es mando de operador, no sensor de proceso). Añadido como sección 0 de `docs/plan_scada.md`, con 7 preguntas abiertas.
- Cierre de la barrera (decisión del usuario): **la cierra el IR del otro lado** al detectar el Alvik ya cruzado (ida: abre IR-A, cierra IR-B;
  vuelta: abre IR-B, cierra IR-A). Actualizado en `docs/plan_scada.md`.
- Respuestas del usuario sobre el flujo: barrera, IR, semáforo (rojo cerrada / amarillo abriendo / verde abierta) y pulsador "hay pieza" en el
  **mismo Arduino UNO R4 del vacío**; a la vuelta no para en M2 (paradas: ida M2 y M4, vuelta M3 y M1); el Alvik sigue solo cuando el ángulo
  confirma la barrera abierta; cámara por USB al PC. Propuesta de pines y avisos en `docs/plan_scada.md` (un servo normal no devuelve su ángulo;
  fuente aparte para el servo; firmware sin bloqueos; lógica de la barrera en el propio Arduino).
- Hardware del cruce (dato del usuario): IR **E18-D80NK** (5 V; marrón +5 V, azul GND, negro salida NPN → `INPUT_PULLUP`, LOW = detecta; alcance
  3–80 cm ajustable) y micro servo **SG90** (marrón GND, rojo +5 V, amarillo señal; sin realimentación de posición). Pendiente: cómo leer el ángulo real.
- **Ángulo de la barrera: ángulo ordenado con `servo.read()`** (decisión del usuario; no se mide la posición real). **Sensores del proyecto:** cámara,
  articulaciones del myCobot, los dos IR E18-D80NK y el color del Alvik. Actualizado `docs/plan_scada.md`.
- **Firmware `arduino/line_controller/line_controller.ino`** (vacío + barrera + semáforo + pulsador en el UNO R4 WiFi): sin bloqueos (millis),
  `p/r/o` compatibles, `STATUS/BOPEN/BCLOSE`, eventos de IR, barrera y pulsador. Barrera con servo a 1°/10 ms (0→90° en ~0.9 s, fase amarilla),
  abierta = ángulo ordenado en 90° + 250 ms; cierre por el IR del otro lado cuando deja de ver el Alvik 300 ms; reapertura si un IR detecta
  mientras se cierra. Compila (57.8 kB). No subido: el Arduino no estaba conectado. Conexiones y protocolo en `arduino/README.md`.
- **Esquema de conexiones** `docs/img/conexiones_line_controller.svg` (+ `.png` renderizado con Edge headless): pin, color de cable, componente, alimentación (+5V Arduino / +5V externa / GND) y función de cada elemento de `line_controller.ino`. Enlazado en `arduino/README.md`.
- **Esquema: pulsador de 4 patas.** Añadido símbolo y nota: las patas están unidas por parejas; se usan dos en diagonal (D2 y GND), las otras libres.
- **Alimentación: una sola fuente externa de 5 V** para servo, IR y vacío (decisión del usuario). Esquema y `arduino/README.md` actualizados: IR con marrón a +5 V externa, GND común con el Arduino, +5 V externo sin unir al pin 5V del Arduino, fuente ≥ 2 A, condensadores 470–1000 µF junto al servo y 100 µF junto a los IR (evitar falsas detecciones por caídas de tensión al arrancar bomba/servo; el firmware ya filtra cambios < 50 ms).
- **`line_controller.ino` adaptado para la primera prueba sin LEDs ni condensadores** (compila, 59.1 kB; sin subir: Arduino no conectado):
  - Evento `LIGHT R|Y|G` en cada cambio del semáforo, para verlo en el PC sin LEDs (las salidas D6-D8 sin nada conectado no molestan).
  - Contadores `glitch_a`/`glitch_b` en `STATUS` (+ orden `ZERO`): pulsos de los IR más cortos que el antirrebote de 50 ms. Sirven para ver,
    sin condensadores, si la fuente externa cae al arrancar bomba o servo.
  - **Corrección de un fallo latente:** en la librería Servo del R4, `read()` devuelve casi siempre un grado menos que `write()` (guarda
    microsegundos y convierte con división entera; solo 0/45/90/135/180 son exactos, comprobado en los 181 ángulos). Con un ángulo distinto
    de 0/90 la barrera se habría quedado en OPENING para siempre. Ahora se compara `servo.read()` con `read_of(objetivo)`, el valor que
    la librería devuelve para ese ángulo. Se sigue usando el ángulo ordenado, como se decidió.
  - Orden `ANGLES <cerrada> <abierta>` para ajustar los ángulos al montar la barrera sin volver a subir el programa (solo con la barrera
    cerrada, no se guardan al reiniciar).
  - Al arrancar, `LIGHT R` se manda después de `READY` (Serial se abre antes de usar el semáforo).
- **`arduino/tools/line_console.ps1`**: consola de pruebas: muestra los mensajes del Arduino con hora y color, deja escribir órdenes
  (`p/r/o` como letra suelta, el resto con salto de línea), guarda `arduino/logs/line_<fecha_hora>.log` y al salir manda `o`.
  Probada solo la apertura con un puerto inexistente (mensaje de error correcto); falta probarla con el Arduino.
- Procedimiento de la primera prueba en `arduino/README.md`.

### 2026-11-29 — Primera prueba del recorrido completo sin pick and place
- **Petición del usuario:** probar solo el recorrido (sin el myCobot). La barrera se abre nada más detectar el IR, pero la orden de
  avanzar al Alvik llega **5 s después de la detección** del IR (y con la barrera abierta por ángulo ordenado).
- **Firmware del Alvik: `FOLLOW [cm] [n]`.** Cruza sin parar las `n` primeras marcas azules (aviso `PASSED BLUE k`) y para en la
  siguiente; tras cruzar una marca vuelve a ignorar el azul `BLUE_IGNORE_CM` (3 cm) para no contarla dos veces. `FOLLOW` y
  `FOLLOW <cm>` siguen igual, así que `supervisor.py ruta` no cambia. Así se hacen las paradas selectivas del flujo (M3 a la ida, M2 a
  la vuelta) sin pararse ni un instante. Compila (789.7 kB); **sin subir** (hay que conectar el Alvik por USB).
- **`orquestador/recorrido.py`** (solo biblioteca estándar; el puerto serie del Arduino con la API de Windows por ctypes, porque en
  este PC hay instalado otro paquete llamado `serial` que no es pyserial y choca con él). Reutiliza la clase `Alvik` de `supervisor.py`.
  Pasos: pulsador o ENTER en M1 → `FOLLOW` a M2 → espera `BARRIER OPENING by=A` (el Arduino abre al detectar) + `BARRIER OPEN` y
  avanza a los `--espera-ir` s (5) contados desde la detección → `FOLLOW 3 1` hasta M4 (comprueba 1 `PASSED BLUE`) → comprueba
  `BARRIER CLOSED` → pausa `--pausa-m4` → `ROTATE_180` → `FOLLOW` a M3 → misma espera con IR-B → `FOLLOW 3 1` hasta M1 →
  `ROTATE_180`. Si el IR no detecta en `--timeout-ir` s (20), la barrera no abre en 10 s, empieza a cerrarse durante la espera o el
  Alvik para por su cuenta: STOP y fin. Antes de empezar exige `STATUS` con `barrier=CLOSED`.
  Registro `orquestador/logs/recorrido_<fecha_hora>.csv` (ignorado por git) y resumen de tiempos (tramos, giros, espera tras el IR).
- **Probado con simuladores** del Alvik y del Arduino (TCP, `--com tcp:host:puerto`): 2 vueltas completas con espera de 2 s
  (avance a 2.01 s del IR en las 4 barreras) y el caso de fallo (IR-B no detecta → STOP y aborta). Falta la prueba real.
- Primera versión del cierre: comprobaba `BARRIER CLOSED` 0.1 s después de llegar y daba un aviso falso; ahora espera hasta 5 s
  (cierre = 300 ms sin ver el Alvik + ~1.2 s de movimiento).
- **Subidos los dos firmwares (2026-11-29 01:15).** `line_controller` al UNO R4 (COM8): `?`, `STATUS` y `o` responden
  (`barrier=CLOSED angle=0 ira=0 irb=0 light=R pump=0 valve=0 glitch_a=0 glitch_b=0`, `OFF`), sin accionar bomba ni barrera.
  `alvik_wifi_agv` con `FOLLOW [cm] [n]` al Alvik por DFU (COM10): responde por WiFi en 192.168.0.240, `state=IDLE`. Batería al **25 %**
  y fuera de la cinta (`line=47,46,48`) en el momento de la comprobación. El cruce de marcas sin parar aún no se ha probado en la mesa.
- **Servo SG90 roto:** no se movía aunque el Arduino mandaba bien las órdenes (`BARRIER OPEN angle=90`). El usuario lo cambió y ya funciona.
  IR comprobados a mano con `line_console.ps1`: abre por IR-A en 1.1 s y cierra por IR-B 0.34 s después de dejar de ver la mano.
- **Prueba real del recorrido completo sin pick and place: 2/2 vueltas correctas** (batería del Alvik al 27 %, sin LEDs ni condensadores).
  Logs `orquestador/logs/recorrido_20261129_012820.csv` y `recorrido_20261129_013010.csv`.

  | | vuelta 1 | vuelta 2 |
  |---|---|---|
  | M1 → M2 | 7.73 s | 6.19 s |
  | M2 → M4 (cruza M3, `PASSED BLUE 1`) | 11.10 s | 11.17 s |
  | giro en M4 | 2.24 s | 2.23 s |
  | M4 → M3 | 4.49 s | 4.53 s |
  | M3 → M1 (cruza M2, `PASSED BLUE 1`) | 12.72 s | 12.73 s |
  | giro en M1 | 2.14 s | 2.14 s |
  | orden de avanzar tras el IR (objetivo 5 s) | 5.01 / 5.02 s | 5.01 / 5.03 s |
  | vuelta completa (con 3 s en M4 y las dos esperas) | 58.6 s | 54.2 s |

  - El IR detecta al Alvik antes de que pare: IR-A 0.7 s antes de la parada en M2, IR-B 1.4 s antes de la de M3. Por eso la espera
    real parado es de unos 4.3 s en M2 y 3.6 s en M3 (los 5 s cuentan desde la detección, como pidió el usuario).
  - Barrera abierta 1.2 s después del IR; cerrada en las 4 pasadas antes de que el Alvik llegara a la siguiente parada.
  - Cruce de marcas sin parar correcto en los 4 casos. Al salir de M3 y de M2 recorre 0.7-2.0 cm recto sobre la marca (coasting).
  - `STATUS` inicial con `glitch_a=2 glitch_b=6`: acumulados desde el arranque del Arduino, durante las pruebas a mano y el cambio
    del servo; no prueban que la fuente caiga. Pendiente: `ZERO` y repetir para medirlo limpio.
  - En la vuelta 2 hubo un `BUTTON PIECE` 1 s antes de que el orquestador empezara a esperar la pieza; se ignoró (solo cuenta lo
    pulsado después de `ESPERA PIEZA`) y el usuario volvió a pulsar.

### 2026-11-29 — Pick sobre el Alvik en M4 y recorrido con pick and place
- **Alvik a M4 para enseñar:** opción `--llevar-m4` en `orquestador/recorrido.py` (abre la barrera, `FOLLOW 3 2`, la cierra).
  Primer intento: paró a los 6.4 s sobre una marca azul sin pasar IR-B, es decir, no llegó a M4 (de M1 a M4 tarda ~17 s). Causa probable,
  sin confirmar: contó dos veces la misma marca (la de salida y/o M2) al cruzar marcas. El usuario lo llevó a M4 a mano.
  La barrera estaba abierta al empezar (`closer=B`): `--llevar-m4` acepta ahora la barrera ya abierta.
- **Decisión del usuario:** los movimientos del Alvik y del brazo los lanza el usuario; yo doy los comandos (las lecturas sin
  movimiento, como STATUS, sí las hago).
- **Poses de pick sobre el Alvik** grabadas por el usuario con `teach_record.ps1` (`robot/taught/teach_20261129_060549.json`, copiado
  de la Pi): `pick_approach_hi` (z 216 mm), `pick_approach` (z 148 mm), `pick` (z 136 mm). En `robot/poses.json` con **J6 = 0**
  (enseñado -26.71), como las anteriores. `home` y las de place (preplace) **sin cambios**, como pidió el usuario. Las de la mesa del
  2026-11-22 quedan en `_pick_mesa_2026-11-22`. Copiado a la Pi (`~/scada/poses.json`; copia anterior en `poses_backup_20261129.json`).
  `_pick_approach_hi_info` borrado: la nueva `pick_approach_hi` es una pose alta real, no `pick_approach` con J4 + 15.
- **Secuencia de pick nueva** (bajada y subida pasando por las tres poses, para no rozar el Alvik con un movimiento articular directo):
  `home:15 pick_approach_hi:15 pick_approach:10 pick:10:c` → `p` → succión 1.5 s →
  `pick_approach:10 pick_approach_hi:10 place_<c>_approach:15 place_<c>:10` → `r` → 1 s → `place_<c>_approach:10 home:15`.
  Igual en `arduino/tools/pick_pc.ps1`.
- **`recorrido.py --pick`:** en M4 hace el pick and place (clase `Arm`: una sesión SSH con `arm_server.py`; vacío `p/r/o` por el
  mismo puerto del Arduino de la línea, esperando `PICK/RELEASE/OFF`). Color por vuelta con `--colores` (por defecto `red,green`,
  a falta de cámara). Al empezar y al terminar manda `o`. Si el brazo responde `ERR` o no responde en 90 s: STOP al Alvik y fin.
  Probado con simuladores (2 vueltas, rojo y verde) y apertura real de la sesión del brazo (READY/BYE, sin mover). Falta la prueba real.
- **`pick` vuelto a grabar** por el usuario (solo esa pose): `[-7.03, -56.51, -42.27, 17.49, 2.1, 0.0]` (J6 enseñado -4.39 → 0),
  coordenadas x 258.4, y -94.0, **z 143.7 mm** (`robot/taught/teach_20261129_061514.json`). Actualizado en el repo y en la Pi.
  **Aviso:** `pick_approach` (x 240.9, y -94.2, z 147.6) queda solo **4 mm por encima** de `pick` y desplazada 17.5 mm en x, así
  que la bajada final es casi horizontal y podría empujar la pieza. Pendiente de decidir con el usuario si se vuelve a grabar
  `pick_approach` en vertical sobre `pick`.
- **Pick sin `pick_approach` ni compensación de J4** (petición del usuario, para probar): bajada `home:15 pick_approach_hi:15 pick:10`,
  subida `pick_approach_hi:10 place_<c>_approach:15 place_<c>:10` (y sin color `pick_approach_hi:10 home:15`). En `recorrido.py` y en
  `pick_pc.ps1`. `pick_approach` se queda en `poses.json` pero no se usa. Sin `:c`, `arm_server` admite en J4 hasta 7° de error
  (`MAX_ERR_J4_RAW_DEG`) y el error sistemático medido de J4 llegaba a -4.6°: la altura real de la ventosa puede variar unos mm.
- **Ruido en los IR:** al lanzar el recorrido con pick, `STATUS` daba `barrier=OPEN closer=A glitch_a=27161 glitch_b=24120`
  (a la 01:28 eran 2 y 6). Es decir, miles de pulsos cortos descartados en los dos IR y, al menos uno lo bastante largo (> 50 ms) para
  abrir la barrera solo (`closer=A`: la abrió IR-B). Sospechas, sin confirmar: la bomba (pruebas de pick) o el servo aguantando la
  barrera abierta en 90° desde las 01:37, metiendo ruido en la fuente externa compartida por servo, IR y vacío sin condensadores.
  Propuesta: medir con `ZERO` + `STATUS` en reposo, con la barrera abierta y con la bomba encendida; si sube, alimentar los IR desde el
  5V del Arduino (como el esquema original) y/o poner los condensadores.
- `recorrido.py`: si la barrera está abierta al empezar y ningún IR detecta nada, manda `BCLOSE` y espera `BARRIER CLOSED` (antes
  se paraba pidiendo cerrarla a mano).
- **IR otra vez al 5V del Arduino** (cambiado por el usuario tras el ruido: miles de detecciones falsas y una apertura sola de la barrera con los IR en la fuente externa compartida con bomba y servo). Esquema (SVG/PNG) y `arduino/README.md` actualizados. Falta medir con `ZERO` + bomba encendida que el ruido ha desaparecido.
- **Tres mejoras pedidas por el usuario:**
  1. **El Alvik sale de M4 en cuanto el brazo sube con la pieza a `pick_approach_hi`** (la siguiente pose conocida tras el pick,
     fuera del Alvik). El resto del pick (contenedor, soltar y volver a home) sigue en otro hilo mientras el Alvik gira y vuelve. Antes
     de terminar la vuelta (y antes de apagar el vacío al salir) se espera a que el brazo acabe; si falla, se informa al final de la vuelta.
     Resumen nuevo: tiempo que el Alvik está parado en M4 por el pick.
  2. **Espera tras el IR: 3 s** (antes 5) por defecto en `--espera-ir`.
  3. **Cierre de la barrera 1 s después de que el IR de cierre detecte el Alvik** (`CLOSE_DELAY_MS`), sin esperar a que deje de verlo
     (antes: 300 ms después de dejar de verlo). Como el IR de cierre sigue viendo el Alvik mientras la barrera baja, la reapertura de
     seguridad durante el cierre ahora solo la dispara el IR del lado de apertura (con `BCLOSE` manual, cualquiera). Tras una reapertura
     vuelve a esperar a que el IR de cierre detecte. **Riesgo a vigilar:** si el Alvik aún está bajo la barrera 1 s después de pasar
     por delante del IR de cierre, la barrera baja sobre él (depende de la distancia barrera–IR y de la velocidad).
  Compila (59.1 kB). Probado en simulador (el Alvik gira 2.7 s después de empezar el pick, mientras el brazo deja la pieza).
  **Sin subir:** COM8 ocupado ("No device found on COM8"), seguramente por la consola o el recorrido abiertos.
- **Firmware con cierre a 1 s subido** por el usuario (`arduino-cli` con la ruta completa: su PowerShell no lo tenía en el PATH).
- **Prueba real: 2 ciclos completos con pick and place, 2/2 correctos** (rojo y verde, esperando el pulsador en M1 en cada ciclo;
  batería del Alvik al 21 % al empezar). Log `orquestador/logs/recorrido_20261129_022608.csv`.

  | | media (2 ciclos) |
  |---|---|
  | M1 → M2 | 7.0 s (6.2 / 7.8) |
  | M2 → M4 (cruza M3) | 11.1 s |
  | Alvik parado en M4 por el pick (hasta brazo en `pick_approach_hi` con la pieza) | 11.2 s |
  | pick and place completo (hasta brazo en home) | 24.9 s |
  | giro en M4 / en M1 | 2.1 s / 2.1 s |
  | M4 → M3 | 4.5 s |
  | M3 → M1 (cruza M2) | 12.8 s |
  | orden de avanzar tras el IR (objetivo 3 s) | 3.04 s (4 barreras) |
  | ciclo completo desde el pulsador | 58.2 s |

  - El Alvik sale de M4 13.7 s antes de que el brazo termine (el brazo deja la pieza y vuelve a home mientras el Alvik vuelve).
  - Cierre: `BARRIER CLOSING` ~1.03 s después de que el IR de cierre detecta, en las 4 pasadas; el usuario confirma que funciona.
  - Errores del brazo dentro de los límites: máximo J2 -3.25° en `pick_approach_hi` con la pieza y J4 -4.04° en `place_red`.
  - `STATUS` inicial `glitch_a=0 glitch_b=0`, pero los contadores se pusieron a cero al subir el firmware: no confirma por sí solo que
    el ruido se haya ido con los IR en el 5V del Arduino; en los 2 ciclos no hubo aperturas falsas.
  - Tiempo en M4 (11.2 s): home 0.9 + `pick_approach_hi` 2.9 + `pick` 2.9 + succión 1.5 + subida 2.9. Posible mejora: dejar el brazo
    esperando en `pick_approach_hi` mientras el Alvik llega a M4 (ahorraría ~3.8 s por ciclo).
- `recorrido.py` fallaba al arrancar con `getaddrinfo failed`: Windows no resolvió `alvik.local` (mDNS), aunque el Alvik respondía
  por su IP. Ahora, si el nombre no conecta, prueba con `ALVIK_IP = 192.168.0.240`. Alvik al 20 % de batería.
- **Estado de montaje (informado por el usuario, 2026-11-29):** el temblor del servo con la bomba en marcha **ya está arreglado**
  (no detalló el cambio); **no se pondrán condensadores** (decisión del usuario: el esquema los deja como recomendación, no se montan);
  el Alvik está cargando. Pendiente de montaje: solo los LEDs del semáforo.

### 2026-11-29 — HMI web: simulación y directo
- **Petición del usuario:** una simulación en HTML de la línea que use datos reales cuando el sistema está en marcha.
- **`hmi/linea.html`** (un solo archivo, sin librerías externas): esquema SVG animado (Alvik entre M1–M4 con su sentido, barrera
  con su ángulo, semáforo, haces de los IR, brazo en vista superior con sus poses, vacío, pieza y contenedores rojo/verde),
  paneles de estado, KPI (ciclos, tiempo medio de ciclo, espera en el cruce, Alvik parado en M4, pick completo, piezas por color;
  clasificación correcta pendiente de la cámara) y eventos. Los mismos eventos (fuente, evento, detalle, duración) alimentan los
  dos modos, así que se dibuja igual en simulación y en directo.
  - Directo: Server-Sent Events desde el orquestador. El Alvik se anima entre marcas con la duración media de cada tramo y se
    ajusta al llegar (`LLEGA`); el brazo, con la duración media de cada pose al recibir el `move`, y se ajusta con cada `STEP`.
  - Simulación: reproduce el ciclo con los tiempos medidos en la prueba real de 2 ciclos (incluye el brazo dejando la pieza
    mientras el Alvik vuelve). Velocidad 1–8×, pausa, pieza manual o automática, colores.
- **`orquestador/hmi_server.py`** (biblioteca estándar): sirve la página y `/events` en `127.0.0.1:8080` (solo este PC); envía el
  historial de la sesión al conectarse. `recorrido.py` publica cada fila del registro (`Journal.pub`); `--hmi-puerto`, `--sin-hmi`.
- **Simulador de pruebas guardado en el repo:** `orquestador/sim/sim_linea.py` (Alvik + Arduino por TCP) y `brazo_simulado.py`.
- Probado: simulación en el navegador (un ciclo completo, pieza al contenedor rojo) y directo con el orquestador contra los
  simuladores (2 ciclos, rojo y verde; la página se puso al día al abrirla a mitad y quedó en "desconectado" con el último estado).
  Corregidos tras la prueba: el dibujo se recortaba en pantallas estrechas y los controles de simulación salían también en directo.
  Falta verla con la línea real.
- **Recorrido abortado al salir de M1 (05:15):** `ERROR NO_LINE suma=201`. El firmware no arranca `FOLLOW` si los 3 sensores de línea
  no ven negro (suma < 300) y el color no es azul: protección para no salir nunca de la cinta. 201 es lo que dan blanco (~146) o una
  marca azul (~199) bajo los sensores de línea, con el sensor de color fuera de la marca. Un minuto después `STATUS` daba
  `line=794,776,765` (sobre la cinta), así que el Alvik estaba mal colocado o se recolocó. Sin cambios en el código (no se puede
  bajar el umbral: blanco y marca dan casi lo mismo). Batería al 58 %.

### 2026-11-29 — Cámara en M4 y HMI en inglés con la disposición real
- **Petición del usuario:** HMI en inglés y parecida al testbed real (foto del usuario); cámara USB ya conectada: definir a mano
  una ROI de 4 puntos guardada en JSON (la cámara se mueve a menudo) y que, al llegar el Alvik a M4, la cámara detecte el color
  y solo con un resultado se mande el pick.
- **Cámaras del PC:** índice 0 = webcam del portátil, 1 = cámara del testbed (comprobado con una foto de cada una; la de la webcam
  se borró al momento). En la imagen del testbed: el **contenedor azul tiene las piezas rojas** y el **amarillo la verde**, que
  coincide con `place_red` (J1 -40°, izquierda del brazo) y `place_green` (J1 +29°, derecha).
- **`camara/vision.py`** (OpenCV 4.13): cámara en un hilo (último fotograma, sin fotogramas viejos), ROI poligonal, clasificación
  HSV por fracción de píxeles de la ROI (rojo H 0-9 y 165-180 con S ≥ 130; verde H 38-90 con S ≥ 90; gana si ≥ 6 % de la ROI y al
  menos el doble que el otro color), 5 fotogramas seguidos iguales, máximo 8 s, foto de cada detección en `camara/capturas/`
  (ignorada por git). Saturación alta en el rojo porque la madera de la mesa es naranja.
  Comprobado con una foto real: piezas rojas → `red` 45 %, pieza verde → `green` 34 %, madera, cinta y contenedor vacío → nada.
- **`camara/roi_tool.py`:** ventana con la imagen en directo, 4 clics, deshacer/borrar, detección en directo con los % y `s` para
  guardar en `camara/camara.json` (con foto de referencia). Textos de la ventana en inglés.
- **`recorrido.py --camara`:** abre la cámara al empezar (exige ROI); en M4 `CAMARA DETECTANDO` → `CAMARA COLOR <color> (x % de la
  ROI)` y pick con ese color; si no hay color en 8 s, STOP y fin (el Alvik queda en M4). Resumen con nº de detecciones y tiempo.
  Probado con la cámara real y el Alvik, el Arduino y el brazo simulados: `red` (26 % de la ROI) en 0.4 s y pick rojo; y ROI sobre
  madera → sin color (`None`) a los 2 s.
- **HMI reescrita en inglés** con la disposición real: pista vertical de M1 (cerca) a M4 (brazo al fondo), contenedor azul (piezas
  rojas) a la izquierda y amarillo (verdes) a la derecha, servo de la barrera, IR-A/IR-B y semáforo a la izquierda, cámara en
  trípode mirando a M4 con su ROI (amarilla al detectar, del color detectado después). Registro de eventos traducido al inglés
  (los códigos del orquestador siguen en español en el CSV). KPI nuevo: tiempo de detección de la cámara.
- **Simulador:** pulsa el botón varias veces al empezar (la cámara tarda en abrir y el primer pulso llegaba antes de esperar la pieza).
- **Nada que subir al Alvik ni al Arduino:** todo es del PC.
- **Recorrido que no conectaba con el Alvik (19:16):** `alvik.local` no resolvía y la IP daba `timed out`. Causa: el PC no estaba en
  la WiFi ISECapstone (confirmado por el usuario; después, con el PC en ISECapstone, el Alvik respondía: IDLE, batería 99 %). Otras
  causas posibles que da ahora el mensaje: Alvik apagado o aún conectándose a la WiFi, u otro programa conectado a él. Antes salía un
  traceback y quedaban abiertos el brazo y la cámara; ahora prueba nombre e IP, explica qué revisar y cierra todo.
- **Imagen de la cámara en la HMI:** `hmi_server.py` sirve `/camera.mjpg` (MJPEG ~5 imágenes/s, 640 px) y `/camera.jpg` cuando se
  lanza con `--camara`; cada imagen lleva dibujada la ROI y el color leído en ese fotograma (`Detector.jpeg()`, no decide nada: la
  decisión sigue siendo 5 fotogramas iguales). Tarjeta "Camera · M4 station" en la HMI (en inglés). Probado en directo.
- **Fotogramas quemados al abrir la cámara:** el primer fotograma tras abrirla salía casi blanco (exposición automática sin
  ajustar). `Camera` espera ahora 1.5 s (`WARMUP_S`) antes de dar imágenes. Con eso, la ROI del usuario
  (`[[689,330],[695,372],[743,368],[731,325]]`, sobre la cinta junto a M4) da `none` sin el Alvik delante, como debe.
- Prueba del camino de fallo dentro del orquestador: con una ROI que ya no apuntaba a ninguna pieza (la cámara se había movido),
  `CAMARA DETECTANDO` → a los 8 s `ABORTADO la camara no ve una pieza roja ni verde...` y STOP.

### 2026-11-29 — Control desde la HMI, sin pieza → vuelta, parpadeo en M1 y verdad de terreno
- **Peticiones del usuario:** iniciar la ruta con un botón de la HMI; si no hay pieza, aviso y el Alvik vuelve a M1; al llegar a M1,
  los tres LEDs parpadean a la vez; en M1, opción de terminar el programa (sin fijar los ciclos por terminal); y cómo obtener la
  verdad de terreno para la exactitud de la clasificación.
- **Firmware `line_controller`:** `BLINK ON` / `BLINK OFF` (los 3 LEDs a la vez cada 400 ms, evento `LIGHT BLINK`; se apaga solo si la
  barrera empieza a moverse y al apagarlo vuelve a anunciar la luz de la barrera). `STATUS` incluye `blink=`. Compila (59.4 kB).
  **Sin subir:** lo sube el usuario.
- **Verdad de terreno (decisión propuesta e implementada):** el operador declara el color real al iniciar cada ciclo desde la HMI
  ("Start cycle · RED part" / "GREEN part"; también teclas r / v). Es el momento natural (acaba de cargar la pieza) y no añade
  pasos. El botón físico y ENTER inician sin color declarado (`unknown`): esos ciclos no cuentan para la exactitud.
  En M4: `CLASIFICACION OK / ERROR / NO DETECTADA / SIN VERDAD`. KPI: exactitud = OK / (OK + ERROR + NO DETECTADA).
- **`recorrido.py`:** sin número fijo de vueltas (`--vueltas 0` por defecto). En M1 (`wait_start`): `BLINK ON` y espera a
  HMI Start (con color) / botón / teclado (inicio) o HMI Finish / q (fin). Mantenimiento desde la HMI solo esperando en M1
  (abrir/cerrar barrera, vacío ON/OFF); antes de salir siempre apaga el vacío y cierra la barrera si estaba abierta.
  Sin pieza en M4: `CAMARA SIN PIEZA` + `AVISO`, no hay pick y el Alvik gira y vuelve a M1 normalmente.
  `--vueltas N` sigue sirviendo para parar después de N vueltas.
- **`hmi_server.py`:** `POST /command` (`start` con color, `finish`, `gate`, `vacuum`). Solo acepta JSON con la cabecera `X-SCADA: 1`
  (una web de otro origen no puede mandarla sin permiso CORS, que no se da) y escucha solo en 127.0.0.1.
- **HMI:** tarjeta "Operator" (inicio con color, sin color, Finish & close) y "Maintenance", activas solo con el Alvik esperando en
  M1; semáforo parpadeando; KPI de exactitud y de piezas no detectadas / ciclos sin verdad; textos en inglés.
- **Simulador:** modo `hmi` (no pulsa el botón; se inicia desde la HMI).
- Probado con el simulador y la HMI: Open gate → Start RED → cámara sin pieza (`NO DETECTADA (real red)`) → vuelta a M1 →
  `BLINK ON` → botón físico (inicio `unknown`) → nueva vuelta; y en otra ejecución Finish → el programa termina (vacío OFF, brazo BYE).
  Resumen con exactitud comprobado con filas de ejemplo (2/4 = 50 %).
- **Corrección del parpadeo (el usuario lo quería de otra forma):** no es "esperando en M1", es una **alarma de ciclo sin pieza**.
  Si el ciclo fue normal (había pieza) no parpadea nunca. Si la cámara no ve pieza en M4, el PC manda `BLINK ON` en ese momento y
  el parpadeo sigue durante toda la vuelta y la espera en M1, hasta que se inicia un ciclo nuevo o se para el sistema (`BLINK OFF`).
  - Firmware: el parpadeo ya no se corta cuando la barrera se mueve; mientras dura, la alarma tapa al semáforo (la barrera funciona
    igual y su luz se sigue anunciando al PC). Al apagarlo manda `LIGHT BLINK OFF` y vuelve a encender la luz de la barrera.
    Compila (59.4 kB); **sin subir**.
  - `recorrido.py`: `BLINK ON` solo en `CAMARA SIN PIEZA`; `BLINK OFF` al iniciar ciclo, al terminar y al salir.
  - HMI: la alarma se muestra aparte del color del semáforo ("ALARM: all blinking (no part)").
  - Probado con el simulador: ciclo con ROI sobre madera → `SIN PIEZA` → `BLINK ON` en M4 → vuelta completa (la barrera se abre por
    IR-B sin cortar la alarma) → `BLINK OFF` solo al pulsar Finish. Ciclos con pieza: ningún `BLINK ON`.
  - De paso: `POST /command` sin la cabecera `X-SCADA` → 403 (comprobado); exactitud con un verde declarado y visto rojo → `ERROR`.

### 2026-11-29 — Historian SQLite y OEE
- **Petición del usuario:** desarrollar el OEE y el almacenamiento en SQLite.
- **`orquestador/historian.py`** (sqlite3 de la biblioteca estándar, modo WAL): `data/scada.db` con `sessions`, `events` (todas las
  filas del registro con hora UTC, ciclo, fuente, evento, detalle, duración), `cycles` (una por ciclo) y `kpi` (acumulados de la
  sesión tras cada ciclo). Se escribe cada evento al momento (commit por evento: a este ritmo, unos cientos por ciclo, no pesa y si se
  corta el programa no se pierde nada). `data/` ignorado por git.
- **`orquestador/kpi.py`**, definición del OEE de esta célula (documentada en el propio archivo):
  disponibilidad = tiempo de marcha (ciclos completados) / tiempo planificado (del inicio del primer ciclo al final del último:
  incluye la carga en M1 y los ciclos abortados); rendimiento = ciclo ideal (55 s, `--ciclo-ideal`; el mejor real fue ~58 s) ×
  ciclos completados / tiempo de marcha, máximo 1; calidad = ciclos buenos / completados (bueno = clasificación OK con color
  declarado o, sin color declarado, pieza recogida; malo = error, no detectada o sin pieza). Además exactitud, piezas buenas/hora,
  ciclo medio, espera en el cruce y tiempo parado en M4. Comprobado a mano con 4 ciclos de ejemplo (74 % × 94 % × 67 % = 46 %).
- **`recorrido.py`:** al cerrar cada ciclo (o al abortarlo) guarda la fila del ciclo y los KPI, los manda al registro como
  `KPI OEE {json}` (llegan a la HMI) e imprime una línea de OEE; resumen final con el OEE. Corregido: el color declarado y el
  "ciclo iniciado" se registraban con el número del ciclo anterior; ahora se registran ya dentro del ciclo nuevo.
- **HMI:** tarjeta "OEE · session" con el valor y las barras de disponibilidad, rendimiento y calidad (verde ≥ 85 %, ámbar ≥ 60 %,
  rojo por debajo), ciclos, buenas/hora y exactitud. La simulación calcula su OEE con la misma definición. El reloj de la simulación
  avanza también con un temporizador (en una pestaña oculta el refresco de pantalla se frenaba y la simulación iba lentísima).
- **`orquestador/kpi_report.py`:** lista de sesiones con su OEE, detalle de ciclos y KPI por sesión, exportación a CSV
  (`data/export/`) y `--purgar-eventos DIAS` (política de retención: eventos crudos 1 año, ciclos y KPI siempre).
- Probado con el simulador, la cámara real y una base de datos de prueba: 2 ciclos (rojo declarado y visto rojo; verde declarado y
  visto rojo) → OEE 49 % (98 % × 100 % × 50 %), 170 eventos guardados, informe correcto.

### 2026-11-29 — Telemetría del Alvik por marca y batería en el historian
- **Petición del usuario:** guardar la batería y la telemetría del Alvik en cada marca (lo que detecta al parar o al cruzar),
  organizada por marcas para ver las variaciones.
- **Firmware del Alvik** (compila, 790 kB; **sin subir**, hay que conectar el Alvik por USB): al confirmar una marca manda la lectura
  de ese instante. Marca cruzada: `PASSED BLUE k hsv=h,s,v line=l,c,r dist=cm`; marca de parada: `INFO parada hsv=.. line=.. dist=..`
  antes de `DETECTED BLUE` (que no cambia, para no romper `supervisor.py`). `dist` = cm desde el inicio del tramo.
- **`recorrido.py`:** tras cada tramo, un evento `ALVIK MARCA {json}` por marca (cruces y parada) con marca, tipo (parada/cruce),
  sentido, tramo, H/S/V, sensores de línea, distancia, y en las paradas además los cm en recto sobre la marca, la duración del tramo,
  la batería y el color ya parado (un `STATUS` al llegar). Al empezar, `ALVIK ESTADO` con la batería. Con el firmware anterior se
  guardan igual las paradas (sin H/S/V del instante, sí con batería y color ya parado).
- **Historian:** tabla nueva `marks` (rellenada desde esos eventos).
- **`kpi_report.py --marcas [--sesion N]`:** por marca, tipo y sentido: media ± desviación [mín..máx] de H, S, V, suma de línea,
  distancia, cm en recto y tiempo de tramo; batería primera → última; "azul ya parado" n/N. `--exportar` incluye `marks`.
- **HMI:** batería del Alvik (ámbar < 40 %, rojo < 20 %) y última lectura de marca en "Status"; los eventos de marca en el registro.
- **Simulador:** manda las lecturas nuevas con ruido y una batería que baja.
- Probado con el simulador: 2 ciclos → 12 lecturas en `marks`, informe con los 6 grupos (M2/M4 parada ida, M3 cruce ida, M3/M1 parada
  vuelta, M2 cruce vuelta) y batería 95 → 91 %.
- **Primera prueba real con telemetría (20:16):** el firmware nuevo del Alvik ya estaba subido (`INFO parada hsv=233.7,1.00,0.03
  line=416,60,68 dist=16.4`). Pick rojo correcto (cámara `red` en 0.4 s, exactitud 1/1). Pero el programa se cayó al llegar a M3 de
  vuelta: `TypeError` en `mark_telemetry` porque en esa parada no hubo `INFO marca cruzada recto` (el Alvik no tuvo que ir en recto
  sobre la marca) y `num(None)` no capturaba `TypeError`. Corregido (dato ausente → `None`) y probado con esa misma traza.
  Además, cualquier error inesperado del programa ahora manda STOP al Alvik, se registra como `ABORTADO` con el error y cierra el
  ciclo en la base de datos (antes solo salía el traceback y el ciclo no se guardaba).
- **Primera sesión real completa en el historian (sesión 2, 20:19–20:21):** 2 ciclos con cámara y pick (verde declarado → cámara
  `green` → contenedor amarillo; rojo → `red` → azul), exactitud 2/2. Ciclos de 55.7 y 54.2 s; Alvik parado en M4 11.0–11.1 s; pick
  completo 24.6–24.9 s. **OEE 90.2 %** (disponibilidad 90.2 %, por la espera en M1 entre ciclos; rendimiento 100 %; calidad 100 %).
  `data/scada.db`: 2 sesiones, 261 eventos, 2 ciclos, 15 lecturas de marca, 2 filas de KPI (la sesión 1 es la que se cayó).
  - Telemetría por marca: distancias muy repetibles en las marcas de llegada (M4 ida 42.4 cm las dos veces, M1 vuelta 48.9–49.0) y más
    variables en M2 ida (23.0–29.5 cm, depende de dónde se colocó el Alvik en M1). H sale casi siempre exactamente 240.0: el color de
    la librería parece cuantizado con brillos tan bajos (V ~0.03). En M3 cruzada a la ida los sensores de línea suman ~1010 (ya sobre
    negro al confirmar el azul) frente a ~200 en el resto: el azul se confirma al final de esa marca.

### 2026-11-29 — Documento del proyecto (LaTeX, en inglés)
- **Petición del usuario:** empezar el documento en LaTeX, en inglés sencillo, sin frases del tipo "no es X sino Y", con huecos para
  imágenes (salvo capturas que pueda tomar yo) y la BOM con huecos donde falte información.
- **`docs/report/main.tex`** → `main.pdf` (15 páginas, compila con `latexmk -pdf` sin errores ni desbordes). Secciones: resumen,
  historia del sistema (ciclo M1–M4), arquitectura (diagrama TikZ `architecture.tex` por niveles ISA-95 con protocolos y dónde se
  adquiere, procesa, guarda, calcula y visualiza), BOM, SBOM (versiones reales: Arduino CLI 1.6.0, núcleo renesas_uno 1.5.3,
  Servo 1.3.0, esp32 2.0.18-arduino.5, Arduino_Alvik 1.1.1, Python 3.11.8, SQLite 3.43.1, OpenCV 4.13.0, NumPy 2.4.2; en la Pi
  Raspbian 10, Python 3.7.3, pymycobot 2.5.3), decisiones (conexiones con ventajas e inconvenientes, contexto de datos con unidades,
  muestreo, transmisión, almacenamiento, filtrado, cortes de comunicación, tipo de almacenamiento y retención, KPI y dónde se
  calculan, visualización por tipo de usuario), resultados reales, cómo reproducirlo, limitaciones y versión 2, código y vídeo.
- **Capturas tomadas por mí:** HMI en simulación (`img/hmi_simulation.png`, con Edge headless y el parámetro nuevo
  `?autostart=1&speed=8` de la HMI), vista de la cámara con la ROI (`img/camera_roi.jpg`, sin personas) y el esquema de cableado
  traducido al inglés (`make_wiring_en.py` → `img/wiring_line_controller_en.svg/.png`).
- **Huecos marcados en rojo (`\TBD`, `\imgplaceholder`):** autores, curso, foto del testbed, HMI en directo, cámara con pieza,
  modelos de cámara/bomba/válvula/etapa de potencia/fuente, cantidades, ritmo del bucle del Arduino y del Alvik, resultados de una
  sesión larga, URL del repositorio y del vídeo.
- De paso, en la HMI: las barras del OEE no se rellenaban (eran `span` en línea), la etiqueta del semáforo pisaba la de IR-A y la
  simulación manda ya batería y lecturas de marca.

### 2026-11-29 — Documento rehecho (el usuario lo vio flojo) y mediciones automáticas
- **Crítica del usuario:** introducción floja (sin ISA-95 ni hardware), etiquetas del diagrama solapadas, Design decisions sin
  introducción, SQLite poco explicado (sin esquema), sin resultados, y huecos TBD que se podían medir. Cable USB del UNO R4 < 1 m.
- **Mediciones nuevas en el código** (para que la próxima ejecución rellene el informe sola):
  - `line_controller.ino`: `STATUS` añade `loop_hz` (pasadas del bucle por segundo) y `loop_max_us` (pasada más lenta del último
    segundo). Compila (59.7 kB). **Sin subir.**
  - `alvik_wifi_agv.ino`: `STATUS` añade `loop_hz` y `loop_max_ms` del bucle de control. Compila (790 kB). **Sin subir.**
  - `recorrido.py`: al empezar y al acabar cada sesión mide sin mover nada: ida y vuelta con el Arduino (10 × STATUS), con el
    Alvik (10 × PING/PONG) y con el brazo (5 × `angles`), ritmo de bucle de los dos firmwares, batería y fps de la cámara.
    Tabla nueva `measurements` en el historian y evento `PC MEDIDAS`. Si falla una medida, el recorrido sigue.
  - Probado con el simulador (16 medidas guardadas y tabla generada).
- **`orquestador/results_latex.py`:** genera `docs/report/results_auto.tex` desde `data/scada.db`: sesiones y OEE, todos los ciclos,
  duración de cada paso (ciclo, tramos, espera en el cruce, M4, pick, cámara, apertura y cierre de la barrera y retardo de cierre
  medidos desde los eventos del Arduino), telemetría por marca, medidas del sistema y volumen de datos. Generado con la sesión real:
  barrera abre en 1.17 s, cierra en 1.17 s y empieza a cerrar 1.03 s tras el IR de cierre; espera tras el IR 3.04 s.
- **Informe (`main.tex`, 25 páginas, compila sin errores):** introducción nueva (contexto, recorrido de datos de Industria 4.0,
  modelo ISA-95 con sus 5 niveles y alcance 0–2, objetivos, tabla de requisitos del curso → dónde se cumplen, resumen del hardware);
  tabla de mensajes de cada enlace; introducción de Design decisions con los tres principios del diseño; cable < 1 m; sección nueva
  "Historian (SQLite)" con el porqué, diagrama de tablas y relaciones, columnas de cada tabla con tipo y unidad, cómo entran los
  datos, extracto real de `events` y del ciclo 1 de la sesión 2, y consultas SQL de ejemplo; KPI con el cálculo real de la sesión 2;
  resultados con la campaña de pruebas previa, las tablas automáticas y una discusión. Diagrama de arquitectura redibujado sin
  solapes (las flechas USB y Wi-Fi llegan al orquestador, el SSH ya no cruza la visión).
- Para que salgan las medidas de bucle hay que subir los dos firmwares y correr una sesión; después
  `python orquestador/results_latex.py` y `latexmk -pdf main.tex`.
- **Figura 2 y tablas (comentario del usuario: seguía solapando y no se distinguían las filas):** dentro del documento la fuente
  sans es más ancha que en la prueba suelta y las cajas crecían; ahora todas las cajas tienen ancho de texto fijo (`text width`) y
  posiciones recalculadas; las etiquetas Wi-Fi y SSH ya no se cruzan con otras líneas (comprobado a 220 dpi dentro del PDF).
  Tablas: cabecera tintada, filas alternas sombreadas (`xcolor[table]`, `\rowcolors`), sin huecos junto a las reglas y más
  altura de fila; en la tabla del esquema de la base de datos cada fila lleva el nombre de su tabla (en gris, el primero en negrita).

## 2026-11-30 — Datos del informe aportados por el usuario

- Portada: autor Juan López Oliván; curso ISE 571: Industry 4.0 (sección 0001, Fall 2026).
- BOM: cámara NexiGo HFR 1080p 60 fps; válvula de aire FA0520CD, 4.5 V DC (se alimenta de los 5 V externos).
- BOM con los datos del usuario: bomba mini pump JQB2438274 4.5 V DC (TCS Electrical Motor Co.); válvula FA0520CD 4.5 V
  (www.dgzqkj.cn); etapa de potencia = 2 MOSFET P30N06LE (nivel lógico, conmutación por el lado bajo) con diodo 1N4001 en
  antiparalelo, resistencia de puerta 1 kΩ y pull-down 10 kΩ (comprobado: con 5 V en la puerta el divisor deja ~4.5 V, de sobra
  para el P30N06LE; el pull-down lo mantiene apagado durante el reset); alimentación externa = 4 pilas NiMH de 1.2 V = 4.8 V
  (servo, bomba y válvula). Texto del informe y esquema en inglés (`make_wiring_en.py`) actualizados a 4.8 V.
- Fotos reales del testbed (`img/testbed_overview.jpg`, `testbed_gate_wiring.jpg`, `testbed_camera_view.jpg`, reducidas a
  1600 px) sustituyen el placeholder de la Figura 1 (tres subfiguras, paquete `subcaption`).
- BOM cerrado con los datos del usuario: myCobot 280 Pi (ventosa incluida con el brazo), piezas 4 (2 rojas, 2 verdes) de
  3.8 × 3.8 × 1 cm, portátil Acer Aspire A515-45; trípode, cables y cinta sin modelo (el usuario no lo considera relevante).
  Enlace al repositorio en la sección de código; quitado el punto "other points from the team" (autor único); limitación de
  alimentación actualizada a 4.8 V. Quedan TBD: resultados de la sesión larga y enlace al vídeo.

## 2026-11-30 — Sesión larga (sesión 5), resultados en el informe, vídeo sincronizado y vista de la base de datos

- **Sesión 5 (real):** 24 ciclos en 25 min, arrancados uno a uno desde la HMI, con cámara, pick, barrera e historian. Tres
  ciclos fueron pruebas a propósito: 4 = sin pieza y color sin declarar (SIN), 5 = pieza verde declarada roja (ERROR: la
  cámara leyó verde y el brazo la dejó en el contenedor amarillo, que es el correcto), 6 = sin pieza declarada roja (NO).
  Los otros 21 ciclos (12 rojas, 9 verdes) OK. KPI finales: OEE 77.5 %, disponibilidad 88.5 %, rendimiento 100 %,
  calidad 87.5 %. Ciclo con pieza 54.2 ± 0.3 s; sin pieza 50.7 s; cámara 0.40 ± 0.09 s; barrera 48 aperturas en 24 ciclos,
  1 glitch filtrado en IR-B, ninguna apertura falsa. Medidas: bucle del Arduino ~67 kHz, Alvik 50 Hz, SSH al brazo 81 ms,
  cámara 10.7 fps, batería 95 → 89 %.
- **Informe:** `results_latex.py` regenerado con la base real; subsección nueva "Long session (session 5)" y discusión
  reescrita con los números anteriores. Nota honesta: los RTT de USB serie y Wi-Fi (0–256 ms, 0–175 ms) están limitados
  por el sondeo del hilo lector del PC; se presentan como cotas superiores. Queda solo el TBD del enlace al vídeo.
- **Vídeo (`ISE 571/final_project/`):** se sincronizan la grabación del móvil y la de pantalla contra la base de datos:
  en la pantalla se detecta la luz verde del semáforo de la HMI y en el móvil el brazo de la barrera, y se ajustan sus
  flancos a los eventos `LIGHT G/Y` y `BARRIER OPENING/CLOSED` del historian (16 y 10 flancos, residuo ±0.04 s). Resultado:
  pantalla = hora de la base − 0.79 s, móvil = hora − 1.84 s → la pantalla se recorta 1.05 s. Montaje 1920×1080: móvil
  (HDR HLG convertido a SDR con tonemap) a la izquierda, HMI arriba a la derecha y panel de subtítulos abajo; los
  subtítulos (inglés) salen de las horas reales de los eventos (ciclos 2–5: rojo OK, verde OK, sin pieza, declaración
  errónea) y hay un reloj de la línea. ffmpeg de `imageio-ffmpeg` (pip). Scripts en `docs/video/` (signals → sync → captions → render.sh).
- **`orquestador/db_view.py` (nuevo):** genera `data/scada_view.html` (ignorado por git) con las tablas, número de filas y
  columnas, sesiones, ciclos y KPI de la sesión, marcas agrupadas, medidas y los eventos de un ciclo de ejemplo.
- **Vídeo a Google Drive:** creada la carpeta "ISE 571 Final Project" en el Drive del usuario
  (https://drive.google.com/drive/folders/11u-9mKWvySNXPYAnPRlM_yjOvmfz4Mr7). El conector solo sube archivos de hasta 10 MB y
  el vídeo pesa 56 MB, así que el usuario lo arrastra a mano. El enlace de la carpeta va en la sección "Video" del informe,
  con lo que muestra y cómo se sincronizó; el informe ya no tiene TBD reales.
- **Vídeo de la base de datos:** `docs/video/dbvideo.py` recorre la vista `data/scada_view.html` (captura alta con Edge
  headless, 1920 px de ancho) con subtítulos por tabla: tablas, sessions, cycles, kpi, marks, measurements y los eventos
  del ciclo sin pieza (1:34). Comprimido a 6 MB para el conector de Drive (límite ~7 MB) y subido a la carpeta
  "ISE 571 Final Project"; copia en `ISE 571/final_project/scada_database_tour.mp4`. Mencionado en la sección Video.

## 2026-11-30 — Informe: gráficas, KPI, resultados y capturas reales (comentario del usuario: KPI, BOM/SBOM, historian y resultados flojos)

- **`docs/report/make_figures.py` (nuevo):** genera desde `data/scada.db` seis gráficas vectoriales: matriz de clasificación
  (pieza real vs cámara y declaración vs cámara, 26 ciclos), fracción de la ROI por ciclo con el umbral del 6 %, tiempo de
  cada ciclo de la sesión 5 coloreado por resultado, evolución del OEE y sus tres factores ciclo a ciclo, cronograma de
  los pasos de cada ciclo (a partir de los eventos del Alvik) y repetibilidad de cámara y barrera (puntos + cajas).
- **KPIs:** introducción (las tres preguntas), tabla de definiciones (fórmula y qué significa aquí), tabla de valores
  finales de la sesión 5 con la causa de cada pérdida, gráfica del OEE y explicación de cómo leerla; ejemplo de la sesión 2.
- **Resultados:** reescritos en torno a las gráficas, con un recuadro de resultado principal: 24/24 piezas leídas con su
  color real y en su contenedor, 2/2 ciclos vacíos detectados, 23/23 coincidencias cuando la declaración era correcta; los
  únicos desacuerdos son las dos pruebas con declaración errónea a propósito. Revisadas las imágenes guardadas: los rojos
  dan fracciones menores porque la cámara los ve rojo-anaranjados y, en los primeros ciclos rojos, la pieza estaba en parte
  fuera de la ROI (6–8 %, justo en el umbral); se dice tal cual y se proponen mejoras. Las tablas automáticas pasan al
  Apéndice A.
- **BOM y SBOM:** introducción que explica qué es cada uno y para qué sirve; BOM agrupado por función (controladores,
  estación del robot, barrera, alimentación, visión, pista y piezas, equipos IT). **Historian:** frase de introducción.
- **Visualización:** capturas reales de la HMI sacadas del vídeo de pantalla (ciclo en marcha y alarma sin pieza) e
  imágenes guardadas por la cámara (roja 33 %, verde 81 %, sin pieza); fuera los placeholders y la figura de la ROI vacía.
- **Vídeos y enlaces:** sección "Videos" con tabla (vídeo, duración, contenido) y enlaces con texto en vez de URLs largas;
  enlaces en color (hyperref `colorlinks`); enlace del repositorio corto. Informe: 33 páginas, compila sin errores.
- **Marcas M1–M4 en las fotos (petición del usuario):** `docs/report/label_photos.py` etiqueta las marcas (y la barrera en
  la vista general) en las tres fotos del testbed → `img/testbed_*_labeled.jpg`; posiciones comprobadas a ojo sobre cada
  foto. La Figura 1 usa las fotos etiquetadas y su pie explica qué pasa en cada marca.
- El usuario subió el vídeo principal a la carpeta de Drive (`scada_demo_synced_subtitled.mp4`, 56 MB, compartido por
  enlace). El informe enlaza ahora cada vídeo directamente a su archivo.
