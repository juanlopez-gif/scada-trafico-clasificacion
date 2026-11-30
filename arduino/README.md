# Vacío con Arduino

Sustituye a la caja de bomba conectada a la Pi (`robot/pump.py`). Placa **Arduino UNO R4 WiFi**, conectada al PC por USB (COM8).

- Firmware: `vacuum_controller/vacuum_controller.ino`. Pin 9 = bomba (ALTO = encendida), pin 10 = válvula (ALTO = abierta, rompe el vacío).
- Protocolo serie a 9600 baudios, un carácter sin salto de línea:
  - `p` → `PICK`: válvula cerrada, espera 100 ms y enciende la bomba (sigue encendida hasta `r` u `o`).
  - `r` → `RELEASE`: apaga la bomba, espera 100 ms, abre la válvula 700 ms y la vuelve a cerrar.
  - `o` → `OFF`: todo apagado.
- Al arrancar, los dos pines están en BAJO (bomba apagada).

Subir el firmware (PowerShell, con `arduino-cli` instalado):

```powershell
arduino-cli compile --fqbn arduino:renesas_uno:unor4wifi arduino\vacuum_controller
arduino-cli upload -p COM8 --fqbn arduino:renesas_uno:unor4wifi arduino\vacuum_controller
```

Probar la bomba: `arduino\tools\vacuum_test.ps1 -Port COM8 -Hold 5` (PICK → espera → RELEASE → OFF; manda OFF al salir pase lo que pase).
El puerto solo lo puede abrir un programa a la vez (cierra el monitor serie del IDE antes).

## Recogida coordinada desde el PC

`arduino\tools\pick_pc.ps1 [-Suction 1.5] [-DryRun]`: mueve el brazo por SSH con `~/scada/arm_move.py` (en la Pi) y controla el vacío por COM8.
Secuencia home → aproximación → pick → PICK → espera → aproximación → home → RELEASE. Con `-DryRun` el brazo no se mueve y la bomba no se enciende.

## Controlador de la línea: vacío + barrera + semáforo + pulsador (`line_controller/`)

![Esquema de conexiones](../docs/img/conexiones_line_controller.png)

(Fuente editable: `docs/img/conexiones_line_controller.svg`.)

Sustituye a `vacuum_controller.ino` en la misma placa (UNO R4 WiFi, 9600 baudios). Mantiene `p`/`r`/`o` con las mismas respuestas, así
que `pick_pc.ps1` sigue funcionando. Sin esperas bloqueantes: el vacío y la barrera funcionan a la vez.

| Elemento | Pin | Cables |
|---|---|---|
| Bomba / válvula | D9 / D10 | a la etapa de potencia (sin cambios) |
| Servo SG90 | D3 | amarillo a D3, **rojo a la fuente externa de 5 V**, marrón a GND común; condensador 470–1000 µF en su alimentación |
| IR-A E18-D80NK (lado M2) | D4 | negro a D4, **marrón al 5V del Arduino**, azul a GND |
| IR-B E18-D80NK (lado M3) | D5 | negro a D5, **marrón al 5V del Arduino**, azul a GND |
| Semáforo rojo / amarillo / verde | D6 / D7 / D8 | cada LED con resistencia de 220–330 Ω a GND |
| Pulsador "hay pieza" | D2 | a GND |

Órdenes: `p`, `r`, `o` (letras sueltas); `STATUS`, `BOPEN`, `BCLOSE`, `ANGLES <cerrada> <abierta>`, `ZERO`, `?` (líneas).
`BLINK ON` / `BLINK OFF`: alarma de ciclo sin pieza, los tres LEDs parpadean a la vez hasta `BLINK OFF` (tapa al semáforo; la barrera sigue funcionando).
`ANGLES` cambia los ángulos en caliente (solo con la barrera cerrada; no se guardan al reiniciar). `ZERO` pone a cero `glitch_a/glitch_b`.
Eventos: `READY`, `IR A 1/0`, `IR B 1/0`, `BARRIER OPENING by=A|B|CMD`, `BARRIER OPEN angle=90`, `BARRIER CLOSING by=..`,
`BARRIER CLOSED angle=0`, `BARRIER REOPEN obstaculo`, `BUTTON PIECE`, `LIGHT R|Y|G` (estado del semáforo, se ve sin LEDs).

Barrera (lógica en el propio Arduino): cerrada + un IR detecta → abre (semáforo amarillo) y el IR del otro lado será el que cierre;
abierta (verde) cuando el ángulo ordenado (`servo.read()`) llega a 90° y pasan 250 ms; se cierra 1 s después de que el IR del otro lado
detecte el Alvik (sin esperar a que deje de verlo); si mientras se cierra el IR del lado de apertura detecta algo, vuelve a abrirse. Ángulos 0° (cerrada) y 90° (abierta), a ajustar
al montar. Nota para el orquestador: IR-A puede abrir la barrera antes de que el Alvik llegue a parar en M2, así que `BARRIER OPEN` puede
llegar antes que `DETECTED BLUE`.

### Primera prueba (sin LEDs ni condensadores)

El firmware funciona igual sin los LEDs: el semáforo se ve en el PC con los eventos `LIGHT R/Y/G`. Sin condensadores, `STATUS` cuenta
en `glitch_a`/`glitch_b` los pulsos cortos de los IR que el antirrebote descarta: si suben al accionar bomba o servo, la fuente cae.

```powershell
.rduino	ools\line_console.ps1
```

1. Al conectar: `READY` y `LIGHT R`. `STATUS` → `barrier=CLOSED angle=0 ira=0 irb=0`.
2. IR-A: mano delante → `IR A 1`, `BARRIER OPENING by=A`, `LIGHT Y`, `BARRIER OPEN angle=90`, `LIGHT G`.
3. IR-B (el de cierre): mano delante → `IR B 1` y, 1 s después (aunque siga la mano), `BARRIER CLOSING by=B` … `BARRIER CLOSED angle=0`.
   Repetir empezando por IR-B (abre B, cierra A).
4. Seguridad: mientras se cierra, mano delante de un IR → `BARRIER REOPEN obstaculo`.
5. Pulsador → `BUTTON PIECE`.
6. Alimentación: `ZERO`, luego varias veces `p` / `r` y `BOPEN` / `BCLOSE` sin nada delante de los IR. No debe salir ningún `IR A 1` /
   `IR B 1` y `STATUS` debería dar `glitch_a=0 glitch_b=0`. Si no, poner los condensadores (primero el del servo).
7. Ángulos: si la barrera no queda bien, `ANGLES <cerrada> <abierta>` (p. ej. `ANGLES 5 95`) hasta dar con ellos y apuntarlos en
   `CLOSED_ANGLE`/`OPEN_ANGLE`. Nota: `servo.read()` devuelve casi siempre un grado menos que lo ordenado (solo 0, 45, 90, 135 y 180
   son exactos); el firmware ya lo tiene en cuenta.

Al salir con `q` la consola manda `o` (bomba apagada). Todo queda en `arduino/logs/line_<fecha_hora>.log` (ignorado por git).
