"""Historian de la línea en SQLite (biblioteca estándar): data/scada.db.

Tablas
  sessions  una fila por ejecución del orquestador (inicio, fin, opciones, CSV del registro)
  events    TODOS los eventos con hora UTC: los mismos que el CSV del recorrido (Alvik, Arduino, brazo, cámara, PC, operador)
  cycles    una fila por ciclo: tiempos, color declarado / detectado / recogido, resultado de la clasificación
  measurements  medidas del sistema al empezar y al acabar: latencias de los enlaces, ritmo de bucle, fps de la cámara
  marks     telemetría del Alvik en cada marca: parada o cruce, color, sensores de línea, distancia, batería
  kpi       KPI acumulados de la sesión tras cada ciclo (OEE, disponibilidad, rendimiento, calidad, exactitud...)

Por qué SQLite: un solo archivo, sin servidor ni instalación, transacciones (no se corrompe si se corta el programa),
consultas SQL para los KPI y se abre con cualquier herramienta (DB Browser for SQLite, Python, Excel vía ODBC).
Para este volumen (unos cientos de eventos por ciclo) sobra; con varias líneas o muchos clientes, un historian de series
temporales (InfluxDB, TimescaleDB) o un servidor SQL.
"""
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scada.db')

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_utc TEXT NOT NULL,
    ended_utc TEXT,
    options TEXT,                 -- JSON con las opciones del orquestador
    csv_log TEXT                  -- CSV del registro de la misma sesión
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    ts_utc TEXT NOT NULL,         -- hora del PC en UTC (ISO 8601, ms)
    cycle INTEGER,                -- número de ciclo (0 = fuera de ciclo)
    source TEXT NOT NULL,         -- ALVIK, ARDUINO, BRAZO, CAMARA, PC, OPERADOR, HMI, KPI ...
    event TEXT NOT NULL,
    detail TEXT,
    duration_s REAL               -- duración asociada en segundos (tramo, giro, espera...), si la hay
);
CREATE INDEX IF NOT EXISTS ix_events_session ON events(session_id, ts_utc);
CREATE TABLE IF NOT EXISTS cycles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    cycle INTEGER NOT NULL,
    start_utc TEXT NOT NULL,
    end_utc TEXT NOT NULL,
    cycle_time_s REAL,            -- s, desde que el operador inicia en M1 hasta el giro final en M1
    result TEXT,                  -- OK | ABORTADO
    declared_color TEXT,          -- red | green | unknown (verdad de terreno declarada por el operador)
    detected_color TEXT,          -- red | green | NULL (cámara)
    pick_color TEXT,              -- contenedor al que fue la pieza
    no_part INTEGER,              -- 1 si la cámara no vio pieza
    grade TEXT,                   -- OK | ERROR | NO (no detectada) | SIN (sin verdad) | NULL (sin cámara)
    picked INTEGER,               -- 1 si el brazo completó el pick and place
    gate_wait_s TEXT,             -- JSON: esperas en el cruce desde la detección del IR (s)
    dwell_m4_s REAL,              -- s, Alvik parado en M4 hasta que el brazo sale con la pieza
    pick_s REAL,                  -- s, pick and place completo hasta el brazo en home
    detect_s REAL                 -- s, decisión de la cámara
);
CREATE TABLE IF NOT EXISTS marks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    ts_utc TEXT NOT NULL,
    cycle INTEGER,
    mark TEXT NOT NULL,           -- M1..M4
    kind TEXT NOT NULL,           -- parada (el Alvik para en la marca) | cruce (la cruza sin parar)
    direction TEXT,               -- ida (M1 -> M4) | vuelta (M4 -> M1)
    leg_from TEXT, leg_to TEXT,   -- tramo en el que se leyó
    h REAL, s REAL, v REAL,       -- color al confirmar el azul (H 0-360, S y V 0-1)
    line_l INTEGER, line_c INTEGER, line_r INTEGER,   -- sensores de línea en ese momento (unidades del Alvik, ~50 blanco, ~2000 negro)
    dist_cm REAL,                 -- cm recorridos desde el inicio del tramo hasta confirmar la marca
    coast_cm REAL,                -- cm recorridos en recto sobre la marca sin ver la línea hasta confirmar el azul (paradas)
    leg_s REAL,                   -- s, duración del tramo (paradas)
    battery REAL,                 -- %, batería del Alvik ya parado (paradas)
    rest_h REAL, rest_blue INTEGER   -- color ya parado (STATUS) y si lo da por azul
);
CREATE INDEX IF NOT EXISTS ix_marks ON marks(mark, kind, direction);
CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    ts_utc TEXT NOT NULL,
    phase TEXT,                   -- inicio | fin (de la sesión)
    name TEXT NOT NULL,           -- p. ej. arduino_rtt, alvik_rtt, arm_rtt, arduino_loop_hz, alvik_loop_hz, camera_fps
    value REAL,                   -- media (o valor único)
    unit TEXT,                    -- ms, Hz, us, fps ...
    n INTEGER, vmin REAL, vmax REAL
);
CREATE TABLE IF NOT EXISTS kpi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    ts_utc TEXT NOT NULL,
    cycle INTEGER,
    availability REAL, performance REAL, quality REAL, oee REAL,   -- fracciones 0..1
    accuracy REAL,                -- fracción 0..1 (solo ciclos con color declarado)
    good INTEGER, completed INTEGER, aborted INTEGER,
    good_per_hour REAL, mean_cycle_s REAL, mean_gate_wait_s REAL, mean_dwell_m4_s REAL,
    ideal_cycle_s REAL, planned_s REAL, run_s REAL
);
"""


def utc(ts=None):
    t = datetime.fromtimestamp(ts, timezone.utc) if ts is not None else datetime.now(timezone.utc)
    return t.isoformat(timespec='milliseconds')


class Historian:
    def __init__(self, options=None, csv_log=None, path=DB):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = os.path.abspath(path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL')     # lecturas (informe, otra herramienta) mientras se escribe
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()
        with self.lock:
            cur = self.db.execute('INSERT INTO sessions(started_utc, options, csv_log) VALUES (?,?,?)',
                                  (utc(), json.dumps(options or {}), csv_log))
            self.db.commit()
            self.session = cur.lastrowid

    def event(self, row):
        """row: fila del Journal (hora local ISO, vuelta, fuente, evento, detalle, duracion_s)."""
        try:
            ts = datetime.fromisoformat(row['hora']).astimezone(timezone.utc).isoformat(timespec='milliseconds')
        except (KeyError, ValueError):
            ts = utc()
        dur = float(row['duracion_s']) if row.get('duracion_s') not in (None, '') else None
        with self.lock:
            self.db.execute('INSERT INTO events(session_id, ts_utc, cycle, source, event, detail, duration_s) '
                            'VALUES (?,?,?,?,?,?,?)',
                            (self.session, ts, row.get('vuelta'), row['fuente'], row['evento'], row.get('detalle'), dur))
            if row['fuente'] == 'ALVIK' and row['evento'] == 'MARCA':
                try:
                    m = json.loads(row.get('detalle') or '{}')
                    self.db.execute(
                        'INSERT INTO marks(session_id, ts_utc, cycle, mark, kind, direction, leg_from, leg_to, h, s, v, '
                        'line_l, line_c, line_r, dist_cm, coast_cm, leg_s, battery, rest_h, rest_blue) '
                        'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (self.session, ts, row.get('vuelta'), m['mark'], m['kind'], m.get('dir'), m.get('from'),
                         m.get('to'), m.get('h'), m.get('s'), m.get('v'), m.get('line_l'), m.get('line_c'),
                         m.get('line_r'), m.get('dist_cm'), m.get('coast_cm'), m.get('leg_s'), m.get('battery'),
                         m.get('rest_h'), m.get('rest_blue')))
                except (ValueError, KeyError):
                    pass
            self.db.commit()

    def cycle(self, c):
        with self.lock:
            self.db.execute(
                'INSERT INTO cycles(session_id, cycle, start_utc, end_utc, cycle_time_s, result, declared_color, '
                'detected_color, pick_color, no_part, grade, picked, gate_wait_s, dwell_m4_s, pick_s, detect_s) '
                'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (self.session, c['cycle'], utc(c['start']), utc(c['end']), c['cycle_time_s'], c['result'],
                 c['declared_color'], c['detected_color'], c['pick_color'], int(c['no_part']), c['grade'],
                 int(c['picked']), json.dumps(c['gate_wait_s']), c['dwell_m4_s'], c['pick_s'], c['detect_s']))
            self.db.commit()

    def measurement(self, phase, name, value, unit, n=None, vmin=None, vmax=None):
        with self.lock:
            self.db.execute('INSERT INTO measurements(session_id, ts_utc, phase, name, value, unit, n, vmin, vmax) '
                            'VALUES (?,?,?,?,?,?,?,?,?)', (self.session, utc(), phase, name, value, unit, n, vmin, vmax))
            self.db.commit()

    def kpi(self, cycle, k):
        cols = ['availability', 'performance', 'quality', 'oee', 'accuracy', 'good', 'completed', 'aborted',
                'good_per_hour', 'mean_cycle_s', 'mean_gate_wait_s', 'mean_dwell_m4_s', 'ideal_cycle_s', 'planned_s', 'run_s']
        with self.lock:
            self.db.execute(f'INSERT INTO kpi(session_id, ts_utc, cycle, {", ".join(cols)}) '
                            f'VALUES (?,?,?,{",".join("?" * len(cols))})',
                            [self.session, utc(), cycle] + [k.get(c) for c in cols])
            self.db.commit()

    def close(self):
        with self.lock:
            self.db.execute('UPDATE sessions SET ended_utc=? WHERE id=?', (utc(), self.session))
            self.db.commit()
            self.db.close()
