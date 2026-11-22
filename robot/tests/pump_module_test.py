"""Prueba del modulo robot/pump.py en la Pi (el brazo no se mueve)."""
import sys
import time
sys.path.insert(0, '/home/pi/scada')
import pump

pump.setup()
print('estado inicial', pump.state(), flush=True)
print('\n=== pump_on(): BOMBA ENCENDIDA 3 s ===', flush=True)
pump.pump_on()
print('  estado', pump.state(), flush=True)
for s in range(3, 0, -1):
    print(f'  {s}...', flush=True)
    time.sleep(1)
print('\n=== release(): bomba apagada + VALVULA abierta 1 s ===', flush=True)
pump.release()
print('estado final', pump.state(), flush=True)
