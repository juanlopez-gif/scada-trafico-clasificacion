# Simulador de pruebas del orquestador

Sustituye al Alvik (TCP 127.0.0.1:5057), al Arduino de la línea (TCP 127.0.0.1:5058) y al brazo (`brazo_simulado.py`, por
stdin/stdout como `arm_server.py`) para probar `recorrido.py` y la HMI sin mover nada. Los tiempos son cortos (no los reales).

```powershell
python orquestador/sim/sim_linea.py ok          # en una terminal (ok | sin_ir: IR-B no detecta a la vuelta)
python orquestador/recorrido.py --vueltas 2 --pick --host 127.0.0.1 --port 5057 --com tcp:127.0.0.1:5058 --espera-ir 2 --succion 0.3 --espera-suelta 0.2 --arm-cmd "python orquestador/sim/brazo_simulado.py"
```

Con el recorrido en marcha, la HMI en directo está en http://localhost:8080. Cada ejecución del simulador sirve para una sola
conexión: vuelve a lanzarlo antes de cada prueba.
