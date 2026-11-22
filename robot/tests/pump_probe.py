"""Sondeo del control de la bomba de vacio: prueba cada posible salida 5 s y lo anuncia en pantalla.

El brazo no se mueve. Ejecutar con python3 -u para ver las fases en directo.
El usuario anota en que fase se para (o cambia) la bomba.
"""
import time
from pymycobot.mycobot import MyCobot
import RPi.GPIO as GPIO

mc = MyCobot('/dev/ttyAMA0', 1000000)
time.sleep(0.5)
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)


def phase(name, action, secs=5):
    print(f'\n=== FASE {name} ===', flush=True)
    action()
    for s in range(secs, 0, -1):
        print(f'  {s}...', flush=True)
        time.sleep(1)


phase('A: base G5 = 0', lambda: mc.set_basic_output(5, 0))
phase('B: base G5 = 1', lambda: mc.set_basic_output(5, 1))
phase('C: Pi GPIO5 = ALTO', lambda: (GPIO.setup(5, GPIO.OUT), GPIO.output(5, GPIO.HIGH)))
phase('D: Pi GPIO5 = BAJO', lambda: GPIO.output(5, GPIO.LOW))
GPIO.output(5, GPIO.HIGH)
print('\nFIN. Estado final: base G5 = 1, Pi GPIO5 = ALTO (GPIO2 no se ha tocado).', flush=True)
