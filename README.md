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
