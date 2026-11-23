"""Comprobacion completa de la bomba (el brazo no se mueve):
  1) clic de la valvula con el motor apagado (GPIO20 alterna 4 veces)
  2) succion con motor encendido y valvula en BAJO (6 s)
  3) succion con motor encendido y valvula en ALTO (6 s)
Al terminar deja la bomba en reposo (motor apagado, valvula en ALTO).
"""
import time
import RPi.GPIO as GPIO

PUMP, VALVE = 21, 20
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(PUMP, GPIO.OUT, initial=GPIO.HIGH)
GPIO.setup(VALVE, GPIO.OUT, initial=GPIO.HIGH)


def countdown(secs):
    for s in range(secs, 0, -1):
        print(f'  {s}...', flush=True)
        time.sleep(1)


print('\n=== 1: CLIC DE LA VALVULA (motor apagado) - escucha ===', flush=True)
for i in range(4):
    GPIO.output(VALVE, GPIO.LOW)
    print(f'  valvula BAJO {i + 1}', flush=True)
    time.sleep(1)
    GPIO.output(VALVE, GPIO.HIGH)
    print(f'  valvula ALTO {i + 1}', flush=True)
    time.sleep(1)

print('\n=== 2: MOTOR ON + valvula BAJO - dedo en la ventosa ===', flush=True)
GPIO.output(VALVE, GPIO.LOW)
GPIO.output(PUMP, GPIO.LOW)
countdown(6)

print('\n=== 3: MOTOR ON + valvula ALTO - dedo en la ventosa ===', flush=True)
GPIO.output(VALVE, GPIO.HIGH)
countdown(6)

GPIO.output(PUMP, GPIO.HIGH)
GPIO.output(VALVE, GPIO.HIGH)
print('\nFIN. Reposo: motor apagado, valvula ALTO.', flush=True)
