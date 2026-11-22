"""Prueba de la bomba de vacio por los GPIO de la Raspberry Pi (el brazo no se mueve).

Cableado (usuario, 2026-11-22): G2 de la caja de la bomba -> Pi GPIO20 (BCM); G5 de la caja -> Pi GPIO21 (BCM).
Hipotesis: G5 = motor de la bomba, G2 = valvula de liberacion; activos a nivel BAJO.
No se llama a GPIO.cleanup() para que los pines se queden en ALTO (apagado) al terminar.
"""
import time
import RPi.GPIO as GPIO

PIN_G2 = 20  # caja G2 (valvula?)
PIN_G5 = 21  # caja G5 (bomba?)

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(PIN_G2, GPIO.OUT, initial=GPIO.HIGH)
GPIO.setup(PIN_G5, GPIO.OUT, initial=GPIO.HIGH)


def phase(name, secs):
    print(f'\n=== FASE {name} ===', flush=True)
    for s in range(secs, 0, -1):
        print(f'  {s}...', flush=True)
        time.sleep(1)


phase('1: GPIO20 ALTO + GPIO21 ALTO  (esperado: TODO APAGADO)', 5)
GPIO.output(PIN_G5, GPIO.LOW)
phase('2: GPIO21 BAJO  (esperado: BOMBA ENCENDIDA)', 5)
GPIO.output(PIN_G5, GPIO.HIGH)
phase('3: GPIO21 ALTO  (esperado: bomba apagada)', 3)
GPIO.output(PIN_G2, GPIO.LOW)
phase('4: GPIO20 BAJO  (esperado: VALVULA abre, "pfff")', 2)
GPIO.output(PIN_G2, GPIO.HIGH)
print('\nFIN. Estado final: GPIO20 = ALTO, GPIO21 = ALTO (todo apagado si la hipotesis es correcta).', flush=True)
