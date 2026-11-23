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
