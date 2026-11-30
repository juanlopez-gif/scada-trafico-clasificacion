"""Informe de KPI desde el historian (data/scada.db). Solo lee, salvo --purgar-eventos.

Uso:
    python orquestador/kpi_report.py                    # todas las sesiones con su último OEE
    python orquestador/kpi_report.py --sesion 3         # ciclos y evolución de los KPI de una sesión
    python orquestador/kpi_report.py --exportar         # CSV de sessions, cycles y kpi en data/export/ (para la memoria)
    python orquestador/kpi_report.py --purgar-eventos 365   # borra eventos de más de 365 días (ciclos y KPI se conservan)
"""
import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from historian import DB  # noqa: E402


def pct(v):
    return '-' if v is None else f'{v * 100:5.1f}%'


def main():
    ap = argparse.ArgumentParser(description='KPI de la línea desde data/scada.db')
    ap.add_argument('--db', default=DB)
    ap.add_argument('--sesion', type=int)
    ap.add_argument('--exportar', action='store_true')
    ap.add_argument('--purgar-eventos', dest='purgar', type=int, metavar='DIAS')
    a = ap.parse_args()
    if not os.path.exists(a.db):
        print(f'No hay base de datos todavía ({a.db}): lanza el recorrido primero.')
        return 1
    db = sqlite3.connect(a.db)
    db.row_factory = sqlite3.Row

    if a.purgar:
        limit = (datetime.now(timezone.utc) - timedelta(days=a.purgar)).isoformat()
        n = db.execute('DELETE FROM events WHERE ts_utc < ?', (limit,)).rowcount
        db.commit()
        print(f'Borrados {n} eventos anteriores a {limit[:10]} (ciclos y KPI se conservan).')
        return 0

    if a.exportar:
        out = os.path.join(os.path.dirname(a.db), 'export')
        os.makedirs(out, exist_ok=True)
        for table in ('sessions', 'cycles', 'kpi', 'events'):
            rows = db.execute(f'SELECT * FROM {table}').fetchall()
            path = os.path.join(out, f'{table}.csv')
            with open(path, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                if rows:
                    w.writerow(rows[0].keys())
                    w.writerows([tuple(r) for r in rows])
            print(f'{path}: {len(rows)} filas')
        return 0

    if a.sesion:
        s = db.execute('SELECT * FROM sessions WHERE id=?', (a.sesion,)).fetchone()
        if not s:
            print(f'No existe la sesión {a.sesion}')
            return 1
        print(f'Sesión {s["id"]}: {s["started_utc"]} -> {s["ended_utc"] or "(sin cerrar)"}  registro {s["csv_log"]}')
        print('\nciclo  resultado  t_ciclo  declarado  camara  contenedor  clasif  M4_parado  pick')
        for c in db.execute('SELECT * FROM cycles WHERE session_id=? ORDER BY cycle', (a.sesion,)):
            print(f'{c["cycle"]:5}  {c["result"]:9}  {c["cycle_time_s"]:6.1f}s  {c["declared_color"] or "-":9}  '
                  f'{c["detected_color"] or "-":6}  {c["pick_color"] or "-":10}  {c["grade"] or "-":6}  '
                  f'{(c["dwell_m4_s"] or 0):8.1f}s  {(c["pick_s"] or 0):5.1f}s')
        print('\nciclo   OEE     disp.   rend.   calidad  exactitud  buenas/h')
        for k in db.execute('SELECT * FROM kpi WHERE session_id=? ORDER BY id', (a.sesion,)):
            gph = '-' if k['good_per_hour'] is None else f'{k["good_per_hour"]:.0f}'
            print(f'{k["cycle"]:5}  {pct(k["oee"])}  {pct(k["availability"])}  {pct(k["performance"])}  {pct(k["quality"])}'
                  f'   {pct(k["accuracy"])}   {gph:>6}')
        return 0

    print('sesion  inicio (UTC)          ciclos  buenas  OEE     disp.   rend.   calidad  exactitud')
    for s in db.execute('SELECT * FROM sessions ORDER BY id'):
        k = db.execute('SELECT * FROM kpi WHERE session_id=? ORDER BY id DESC LIMIT 1', (s['id'],)).fetchone()
        if k:
            print(f'{s["id"]:6}  {s["started_utc"][:19]}  {k["completed"]:6}  {k["good"]:6}  {pct(k["oee"])}  '
                  f'{pct(k["availability"])}  {pct(k["performance"])}  {pct(k["quality"])}   {pct(k["accuracy"])}')
        else:
            print(f'{s["id"]:6}  {s["started_utc"][:19]}       0       -  (sin ciclos)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
