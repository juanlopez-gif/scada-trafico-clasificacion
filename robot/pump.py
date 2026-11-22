"""Control de la bomba de vacio del myCobot Pi 280 (proyecto SCADA). Se ejecuta en la Pi.

Cableado verificado (2026-11-22):
  caja de la bomba G5 (motor)  -> Pi GPIO21 (BCM)
  caja de la bomba G2 (valvula) -> Pi GPIO20 (BCM)
Las dos senales son activas a nivel BAJO: BAJO = encendido / valvula abierta; ALTO = apagado.

Al arrancar la Pi, GPIO20/21 quedan en BAJO y la bomba se enciende sola hasta que se llama a setup()
(o se configura /boot/config.txt para que arranquen en ALTO; ver docs/robot_setup.md).

Uso:
    import pump
    pump.setup()      # deja todo apagado
    pump.pump_on()    # aspira (coger pieza)
    pump.release()    # apaga la bomba y abre la valvula para soltar la pieza
"""
import time
import RPi.GPIO as GPIO

PIN_PUMP = 21   # caja G5
PIN_VALVE = 20  # caja G2
ON, OFF = GPIO.LOW, GPIO.HIGH

_ready = False


def setup():
    """Configura los pines y deja la bomba apagada y la valvula cerrada."""
    global _ready
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(PIN_PUMP, GPIO.OUT, initial=OFF)
    GPIO.setup(PIN_VALVE, GPIO.OUT, initial=OFF)
    _ready = True


def _ensure():
    if not _ready:
        setup()


def pump_on():
    """Enciende la bomba con la valvula cerrada (aspira)."""
    _ensure()
    GPIO.output(PIN_VALVE, OFF)
    GPIO.output(PIN_PUMP, ON)


def pump_off():
    """Apaga la bomba sin abrir la valvula (el vacio se pierde poco a poco)."""
    _ensure()
    GPIO.output(PIN_PUMP, OFF)


def release(valve_secs=1.0):
    """Apaga la bomba y abre la valvula valve_secs segundos para soltar la pieza."""
    _ensure()
    GPIO.output(PIN_PUMP, OFF)
    GPIO.output(PIN_VALVE, ON)
    time.sleep(valve_secs)
    GPIO.output(PIN_VALVE, OFF)


def state():
    """Devuelve {'pump': bool, 'valve_open': bool} leyendo los pines (para la telemetria del SCADA)."""
    _ensure()
    return {'pump': GPIO.input(PIN_PUMP) == ON, 'valve_open': GPIO.input(PIN_VALVE) == ON}
