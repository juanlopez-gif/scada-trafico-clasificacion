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
