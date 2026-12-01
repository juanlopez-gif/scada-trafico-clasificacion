# Device simulator

Replaces the Alvik (TCP 127.0.0.1:5057), the line Arduino (TCP 127.0.0.1:5058) and the arm (`brazo_simulado.py`, over
stdin/stdout like `arm_server.py`) to test the orchestrator and the HMI without moving anything. The times are short, not
the real ones.

```powershell
python orquestador/sim/sim_linea.py ok     # in one terminal (modes: ok | sin_ir = IR-B does not detect on the way back | hmi)
python orquestador/recorrido.py --vueltas 2 --pick --host 127.0.0.1 --port 5057 --com tcp:127.0.0.1:5058 --espera-ir 2 --succion 0.3 --espera-suelta 0.2 --arm-cmd "python orquestador/sim/brazo_simulado.py"
```

While it runs, the live HMI is at http://localhost:8080. Each run of the simulator serves a single connection: start it
again before each test.
