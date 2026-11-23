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
