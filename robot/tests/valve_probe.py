"""Sondeo de la valvula con el motor de la bomba encendido (el brazo no se mueve).

El usuario tapa la ventosa con el dedo y anota en que fases aspira.
Al terminar deja la bomba en reposo (motor apagado, valvula abierta).
"""
import time
import RPi.GPIO as GPIO

PUMP, VALVE = 21, 20
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(PUMP, GPIO.OUT, initial=GPIO.HIGH)
GPIO.setup(VALVE, GPIO.OUT, initial=GPIO.HIGH)


def phase(name, valve_level, secs=6):
    GPIO.output(VALVE, valve_level)
    GPIO.output(PUMP, GPIO.LOW)
    print(f'\n=== FASE {name} (motor ENCENDIDO, GPIO20={"BAJO" if valve_level == GPIO.LOW else "ALTO"}) ===', flush=True)
    for s in range(secs, 0, -1):
        print(f'  {s}...', flush=True)
        time.sleep(1)


phase('1', GPIO.LOW)
phase('2', GPIO.HIGH)
phase('3', GPIO.LOW)
phase('4', GPIO.HIGH)
GPIO.output(PUMP, GPIO.HIGH)
GPIO.output(VALVE, GPIO.HIGH)
print('\nFIN. Reposo: motor apagado, GPIO20 en ALTO.', flush=True)
