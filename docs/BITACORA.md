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
