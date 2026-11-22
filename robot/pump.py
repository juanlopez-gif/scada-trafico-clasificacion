"""Control de la bomba de vacio del myCobot Pi 280 (proyecto SCADA). Se ejecuta en la Pi.

Cableado verificado (2026-11-22):
  caja de la bomba G5 (motor)   -> Pi GPIO21 (BCM)
  caja de la bomba G2 (valvula) -> Pi GPIO20 (BCM)
Logica verificada con el usuario:
  motor   GPIO21: BAJO = encendida,       ALTO = apagada
  valvula GPIO20: BAJO = CERRADA (aspira), ALTO = ABIERTA (entra aire, suelta la pieza)
  (v1 suponia la valvula al reves: con la bomba encendida y GPIO20 en ALTO el motor giraba pero no hacia vacio.)

Estado de reposo: bomba apagada y valvula abierta (los dos pines en ALTO), que es lo que deja
/boot/config.txt al arrancar (gpio=20,21=op,dh).

Uso:
    import pump
    pump.setup()      # reposo: bomba apagada, valvula abierta
    pump.pump_on()    # cierra la valvula y aspira (coger pieza)
    pump.release()    # apaga la bomba y abre la valvula para soltar la pieza
"""
import time
import RPi.GPIO as GPIO

PIN_PUMP = 21   # caja G5
PIN_VALVE = 20  # caja G2
PUMP_ON, PUMP_OFF = GPIO.LOW, GPIO.HIGH
VALVE_CLOSED, VALVE_OPEN = GPIO.LOW, GPIO.HIGH

_ready = False


def setup():
    """Configura los pines en reposo: bomba apagada y valvula abierta."""
    global _ready
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(PIN_PUMP, GPIO.OUT, initial=PUMP_OFF)
    GPIO.setup(PIN_VALVE, GPIO.OUT, initial=VALVE_OPEN)
    _ready = True


def _ensure():
    if not _ready:
        setup()


def pump_on():
    """Cierra la valvula y enciende la bomba (aspira)."""
    _ensure()
    GPIO.output(PIN_VALVE, VALVE_CLOSED)
    GPIO.output(PIN_PUMP, PUMP_ON)


def pump_off():
    """Apaga la bomba con la valvula cerrada (la pieza sigue sujeta mientras se mantiene el vacio)."""
    _ensure()
    GPIO.output(PIN_PUMP, PUMP_OFF)


def release(valve_secs=1.0):
    """Apaga la bomba y abre la valvula para soltar la pieza; queda en reposo (valvula abierta)."""
    _ensure()
    GPIO.output(PIN_PUMP, PUMP_OFF)
    GPIO.output(PIN_VALVE, VALVE_OPEN)
    time.sleep(valve_secs)


def state():
    """Devuelve {'pump': bool, 'valve_open': bool} leyendo los pines (para la telemetria del SCADA)."""
    _ensure()
    return {'pump': GPIO.input(PIN_PUMP) == PUMP_ON, 'valve_open': GPIO.input(PIN_VALVE) == VALVE_OPEN}
