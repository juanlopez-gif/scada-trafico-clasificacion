"""Brazo simulado: imita arm_server.py (READY, STEP por pose, OK) para probar recorrido.py sin el myCobot."""
import sys, time
print('READY [0,0,0,0,0,0]', flush=True)
for line in sys.stdin:
    parts = line.split()
    if not parts: continue
    if parts[0] == 'angles': print('ANGLES [0,0,0,0,0,0]', flush=True); print('OK', flush=True); continue
    if parts[0] == 'quit': print('BYE', flush=True); break
    if parts[0] == 'move':
        for t in parts[1:]:
            time.sleep(0.6); print(f'STEP {t} t=0.6s', flush=True)
        print('OK', flush=True)
