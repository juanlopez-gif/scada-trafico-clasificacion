# SCADA for an AGV traffic and part-sorting cell

Final project for **ISE 571: Industry 4.0** (Fall 2026) by Juan López Oliván. The full report is in
[docs/report/main.pdf](docs/report/main.pdf).

**Try the HMI in your browser (simulation, no hardware needed):**
https://juanlopez-gif.github.io/scada-trafico-clasificacion/hmi/linea.html

An Arduino Alvik AGV carries a red or green part along a taped track with four blue marks (M1 to M4). Between M2 and M3
there is a gate with a servo barrier, two IR sensors and a traffic light, run by an Arduino UNO R4 WiFi. At M4 a USB
camera reads the color of the part and a myCobot 280 Pi arm picks it with a suction cup and places it in the blue bin
(red parts) or the yellow bin (green parts). A PC coordinates everything, stores every event in a SQLite historian,
calculates the KPIs (OEE, accuracy, cycle times) and serves a web HMI.

## Repository layout

```
orquestador/            PC software (Python 3.11)
  recorrido.py          orchestrator: process logic, devices, HMI commands, measurements
  historian.py          SQLite historian (data/scada.db)
  kpi.py                OEE and other KPIs, calculated after every cycle
  hmi_server.py         HTTP + Server-Sent Events server for the HMI (localhost:8080)
  kpi_report.py         session reports and CSV export
  results_latex.py      result tables of the report, generated from the historian
  db_view.py            HTML view of the database (data/scada_view.html)
  sim/                  device simulator to test the software without hardware
hmi/linea.html          web HMI (also runs alone in simulation mode)
camara/                 camera: ROI tool, color detection, settings (camara.json)
arduino/                line controller firmware (gate, IR, traffic light, button, vacuum) and test consoles
alvik/                  Alvik firmware (Wi-Fi TCP server, line following, marks) and its Python client
robot/                  programs that run on the arm's Raspberry Pi, taught poses
docs/                   report (LaTeX + PDF) and robot setup guide
```

Some file and folder names are in Spanish: *orquestador* = orchestrator, *recorrido* = route, *camara* = camera,
*linea* = line, *sim_linea* = line simulator, *brazo* = arm.

## Running the cell

1. Flash the firmware (see [arduino/README.md](arduino/README.md)); for the Alvik, copy
   `alvik/alvik_wifi_agv/arduino_secrets.h.example` to `arduino_secrets.h` and write the Wi-Fi name and password.
2. Set up the arm (see [docs/robot_setup.md](docs/robot_setup.md)).
3. Draw the camera ROI once (see [camara/README.md](camara/README.md)).
4. Place the Alvik at M1 facing M2 and run:

```powershell
python orquestador/recorrido.py --pick --camara
```

5. Open http://localhost:8080. In the Operator panel, load a part on the Alvik and press **Start cycle · RED part** or
   **Start cycle · GREEN part** (the declared color is the ground truth for the accuracy KPI). Finish with
   **Finish & close** while the AGV is at M1.

Main options: `--espera-ir 3` (seconds between the IR detection and the order to move), `--ciclo-ideal 55` (ideal
cycle for the performance KPI), `--vueltas N` (stop after N cycles; 0 = no limit), `--sin-hmi`, `--sin-historian`.
Run `python orquestador/recorrido.py -h` for the full list.

If the camera sees no part at M4, the HMI shows an alarm, there is no pick, the Alvik returns to M1 and the three
traffic-light LEDs blink until the next cycle starts.

## HMI

`hmi/linea.html` shows the line (Alvik, marks, gate, traffic light, IR sensors, arm, vacuum, bins), the live camera
image, the OEE and its factors, the status of every device, the session KPIs and the event log.

- **Live:** the orchestrator starts the HMI server; open http://localhost:8080 while it runs.
- **Simulation:** open `hmi/linea.html` directly in a browser; it replays a cycle with the times measured on the real line.

## Historian and KPIs

Every run of the orchestrator writes to `data/scada.db` (SQLite): the session, every event with its UTC time, one row
per cycle, the Alvik telemetry at every mark, system measurements and the KPIs after every cycle.

The repository includes the real database of the tests (`data/scada.db`, 5 sessions, 26 cycles, 2342 events), the source
of every result and figure in the report. It can be opened with any SQLite tool (for example DB Browser for SQLite) or
with the commands below.

```powershell
python orquestador/kpi_report.py                 # sessions and their OEE
python orquestador/kpi_report.py --sesion 5      # cycles and KPIs of one session
python orquestador/kpi_report.py --marcas        # Alvik telemetry per mark
python orquestador/kpi_report.py --exportar      # CSV files in data/export/
python orquestador/db_view.py                    # browsable HTML view of the database
```

## Testing without hardware

See [orquestador/sim/README.md](orquestador/sim/README.md).

## Videos

- [The cell running](https://drive.google.com/file/d/15ueLMwnd6iIgYSMZe9SHikjlfJV7-iUD/view) (4:27): phone camera and HMI,
  synchronized, with subtitles.
- [Tour of the historian](https://drive.google.com/file/d/1BzpWPqBiSf6EhrJqbR7AHrGANUSwp9N5/view) (1:34).

## Note on the language of the code

The documentation and the report are in English. Code comments, console messages and the event names stored in the
historian are in Spanish (for example *LLEGA* = arrives, *AVANZA* = moves on, *GIRO* = turn, *VUELTA COMPLETA* = cycle
complete, *ESPERA PIEZA* = waiting for a part, *CAMARA* = camera, *BRAZO* = arm, *OPERADOR* = operator).
