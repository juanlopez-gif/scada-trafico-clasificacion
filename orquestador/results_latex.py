"""Genera las tablas de resultados del informe (docs/report/results_auto.tex) a partir del historian data/scada.db.

Uso:
    python orquestador/results_latex.py              # todas las sesiones con ciclos
    python orquestador/results_latex.py --desde 2    # solo desde la sesión 2 (descarta pruebas viejas)
Después:  cd docs/report && latexmk -pdf main.tex
Todo lo que sale en esas tablas se calcula aquí con SQL sobre la base de datos: si se vuelve a correr el sistema, basta con
relanzar este script para que el informe tenga los resultados nuevos.
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from historian import DB  # noqa: E402

OUT = os.path.join(HERE, '..', 'docs', 'report', 'results_auto.tex')


def esc(s):
    return str(s).replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('%', r'\%').replace('&', r'\&').replace('#', r'\#')


def st(v):
    """(n, media, desv, min, max) de una lista."""
    v = [x for x in v if x is not None]
    if not v:
        return None
    m = sum(v) / len(v)
    sd = (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5 if len(v) > 1 else 0.0
    return len(v), m, sd, min(v), max(v)


def fmt_st(v, d=2):
    s = st(v)
    if not s:
        return '--', '--', '--'
    n, m, sd, lo, hi = s
    return str(n), f'{m:.{d}f} $\\pm$ {sd:.{d}f}', f'{lo:.{d}f}--{hi:.{d}f}'


def pct(v):
    return '--' if v is None else f'{100 * v:.1f}\\,\\%'


def ts(s):
    return datetime.fromisoformat(s).timestamp()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--desde', type=int, default=1, help='primera sesión a incluir')
    a = ap.parse_args()
    db = sqlite3.connect(a.db)
    db.row_factory = sqlite3.Row
    W = []
    w = W.append
    sess = db.execute('SELECT * FROM sessions WHERE id >= ? ORDER BY id', (a.desde,)).fetchall()
    sids = [s['id'] for s in sess]
    q = ','.join('?' * len(sids)) or 'NULL'
    gen = datetime.now().strftime('%Y-%m-%d %H:%M')
    w(f'% Generado por orquestador/results_latex.py el {gen} desde data/scada.db (sesiones >= {a.desde}). No editar a mano.')
    w(f'\\newcommand{{\\resultsgenerated}}{{{gen}}}')

    # ------------------------------------------------------------ 1. sesiones y OEE
    w('\\begin{table}[H]\\centering\\footnotesize\\setlength{\\tabcolsep}{4pt}')
    w('\\caption{Sessions stored in the historian and their final KPIs (one row per run of the orchestrator).}\\label{tab:sessions}')
    w('\\begin{tabular}{@{}rlrrrrrrrr@{}}\\toprule')
    w('Session & Start (UTC) & Cycles & Good & Aborted & OEE & Avail. & Perf. & Quality & Accuracy \\\\\\midrule')
    nrows = 0
    for s in sess:
        k = db.execute('SELECT * FROM kpi WHERE session_id=? ORDER BY id DESC LIMIT 1', (s['id'],)).fetchone()
        if not k:
            continue
        nrows += 1
        w(f"{s['id']} & {s['started_utc'][:16].replace('T', ' ')} & {k['completed']} & {k['good']} & {k['aborted']} & "
          f"{pct(k['oee'])} & {pct(k['availability'])} & {pct(k['performance'])} & {pct(k['quality'])} & {pct(k['accuracy'])} \\\\")
    if not nrows:
        w('\\multicolumn{10}{c}{no completed cycles yet} \\\\')
    w('\\bottomrule\\end{tabular}\\end{table}')

    # ------------------------------------------------------------ 2. ciclos
    cyc = db.execute(f'SELECT * FROM cycles WHERE session_id IN ({q}) ORDER BY session_id, cycle', sids).fetchall()
    w('\\begin{table}[H]\\centering\\footnotesize\\setlength{\\tabcolsep}{3.5pt}')
    w('\\caption{Every cycle stored in the \\texttt{cycles} table.}\\label{tab:cycles}')
    w('\\begin{tabular}{@{}rrlllllrrrr@{}}\\toprule')
    w('Ses. & Cycle & Result & Declared & Camera & Bin & Grade & Cycle [s] & AGV at M4 [s] & Pick [s] & Camera [s] \\\\\\midrule')
    for c in cyc:
        f = lambda v: '--' if v is None else f'{v:.1f}'  # noqa: E731
        w(f"{c['session_id']} & {c['cycle']} & {esc(c['result'])} & {esc(c['declared_color'] or '--')} & "
          f"{esc(c['detected_color'] or ('none' if c['no_part'] else '--'))} & {esc(c['pick_color'] or '--')} & {esc(c['grade'] or '--')} & "
          f"{f(c['cycle_time_s'])} & {f(c['dwell_m4_s'])} & {f(c['pick_s'])} & {f(c['detect_s'])} \\\\")
    if not cyc:
        w('\\multicolumn{11}{c}{no cycles yet} \\\\')
    w('\\bottomrule\\end{tabular}\\end{table}')

    # ------------------------------------------------------------ 3. tiempos de cada paso
    ok = [c for c in cyc if c['result'] == 'OK']
    marks = db.execute(f'SELECT * FROM marks WHERE session_id IN ({q})', sids).fetchall()
    legs = {}
    for m in marks:
        if m['kind'] == 'parada' and m['leg_s'] is not None:
            legs.setdefault(f"{m['leg_from']} $\\rightarrow$ {m['leg_to']}", []).append(m['leg_s'])
    rows = [('Full cycle', [c['cycle_time_s'] for c in ok])]
    for k in ('M1 $\\rightarrow$ M2', 'M2 $\\rightarrow$ M4', 'M4 $\\rightarrow$ M3', 'M3 $\\rightarrow$ M1'):
        if k in legs:
            rows.append((f'Leg {k}', legs[k]))
    waits = [x for c in ok for x in json.loads(c['gate_wait_s'] or '[]')]
    rows += [('Gate wait (IR detection to order to move)', waits),
             ('AGV stopped at M4 (arrival to arm clear)', [c['dwell_m4_s'] for c in ok]),
             ('Pick and place (to arm at home)', [c['pick_s'] for c in ok]),
             ('Camera decision', [c['detect_s'] for c in ok if not c['no_part']])]
    # barrera, a partir de los eventos del Arduino
    ev = db.execute(f"SELECT ts_utc, event FROM events WHERE session_id IN ({q}) AND source='ARDUINO' ORDER BY session_id, id",
                    sids).fetchall()
    opening, closing, close_delay = [], [], []
    t_open = t_close = None
    last_ir = {}
    closer = None
    for e in ev:
        t, name = ts(e['ts_utc']), e['event']
        if name.startswith('IR ') and name.endswith(' 1'):
            last_ir[name[3]] = t
        if name.startswith('BARRIER OPENING by='):
            t_open = t
            by = name.split('=')[1]
            closer = {'A': 'B', 'B': 'A'}.get(by)
        elif name.startswith('BARRIER OPEN ') and t_open:
            opening.append(t - t_open)
            t_open = None
        elif name.startswith('BARRIER CLOSING by=') and name.split('=')[1] in ('A', 'B'):
            t_close = t
            ir = name.split('=')[1]
            if ir in last_ir and 0 < t - last_ir[ir] < 5:
                close_delay.append(t - last_ir[ir])
        elif name.startswith('BARRIER CLOSED') and t_close:
            closing.append(t - t_close)
            t_close = None
    rows += [('Gate opening (OPENING to OPEN)', opening), ('Gate closing (CLOSING to CLOSED)', closing),
             ('Closing IR detection to CLOSING (target 1 s)', close_delay)]
    w('\\begin{table}[H]\\centering\\small')
    w('\\caption{Duration of each step over all completed cycles (seconds): number of samples, mean $\\pm$ standard deviation, '
      'and range. Leg times come from the \\texttt{marks} table, gate times from the Arduino events.}\\label{tab:steps}')
    w('\\begin{tabular}{@{}lrll@{}}\\toprule Step & n & Mean $\\pm$ SD [s] & Range [s] \\\\\\midrule')
    for name, v in rows:
        n, ms, rg = fmt_st(v)
        w(f'{name} & {n} & {ms} & {rg} \\\\')
    w('\\bottomrule\\end{tabular}\\end{table}')

    # ------------------------------------------------------------ 4. telemetría por marca
    groups = {}
    for m in marks:
        groups.setdefault((m['direction'], m['mark'], m['kind']), []).append(m)
    order = {'M1': 1, 'M2': 2, 'M3': 3, 'M4': 4}
    w('\\begin{table}[H]\\centering\\small')
    w('\\caption{Alvik telemetry at each mark (\\texttt{marks} table): hue, line-sensor sum and distance from the start of the '
      'leg when the mark is confirmed. "stop" = the Alvik stops on the mark, "pass" = it crosses it without stopping.}\\label{tab:marks}')
    w('\\begin{tabular}{@{}lllrlll@{}}\\toprule Dir. & Mark & Type & n & Hue [°] & Line sum & Distance [cm] \\\\\\midrule')
    for key in sorted(groups, key=lambda k: (k[0] != 'ida', order.get(k[1], 9) * (1 if k[0] == 'ida' else -1))):
        g = groups[key]
        line = [(r['line_l'] or 0) + (r['line_c'] or 0) + (r['line_r'] or 0) if r['line_l'] is not None else None for r in g]
        _, h, _ = fmt_st([r['h'] for r in g], 1)
        _, ls, _ = fmt_st(line, 0)
        _, dd, _ = fmt_st([r['dist_cm'] for r in g], 1)
        w(f"{'outbound' if key[0] == 'ida' else 'return'} & {key[1]} & {'stop' if key[2] == 'parada' else 'pass'} & {len(g)} & {h} & {ls} & {dd} \\\\")
    if not groups:
        w('\\multicolumn{7}{c}{no mark telemetry yet} \\\\')
    w('\\bottomrule\\end{tabular}\\end{table}')
    batt = [m['battery'] for m in sorted(marks, key=lambda r: r['ts_utc']) if m['battery'] is not None]
    if batt:
        w(f'\\noindent Alvik battery during these runs: from {batt[0]:.0f}\\,\\% to {batt[-1]:.0f}\\,\\% '
          f'({len(batt)} readings at the stops).\\par')

    # ------------------------------------------------------------ 5. medidas del sistema
    try:
        meas = db.execute(f'SELECT * FROM measurements WHERE session_id IN ({q}) ORDER BY id', sids).fetchall()
    except sqlite3.OperationalError:
        meas = []
    names = {'arduino_rtt': 'Line Arduino round trip (STATUS, USB serial)', 'arduino_loop_hz': 'Line Arduino main loop rate',
             'arduino_loop_max': 'Line Arduino slowest loop pass', 'alvik_rtt': 'Alvik round trip (PING/PONG, Wi-Fi TCP)',
             'alvik_loop_hz': 'Alvik control loop rate', 'alvik_loop_max': 'Alvik slowest loop pass',
             'arm_rtt': 'Robot arm round trip (angles, SSH)', 'camera_fps': 'Camera frame rate', 'alvik_battery': 'Alvik battery'}
    w('\\begin{table}[H]\\centering\\small')
    w('\\caption{System measurements taken by the orchestrator at the start and end of each session (\\texttt{measurements} table), '
      'aggregated over all sessions.}\\label{tab:measurements}')
    w('\\begin{tabular}{@{}lrlll@{}}\\toprule Measurement & Samples & Mean & Min--max & Unit \\\\\\midrule')
    agg = {}
    for m in meas:
        agg.setdefault(m['name'], []).append(m)
    for k in names:
        if k not in agg:
            continue
        g = agg[k]
        n = sum(r['n'] or 1 for r in g)
        mean = sum((r['value'] or 0) * (r['n'] or 1) for r in g) / n
        w(f"{names[k]} & {n} & {mean:.2f} & {min(r['vmin'] for r in g):.2f}--{max(r['vmax'] for r in g):.2f} & {esc(g[0]['unit'])} \\\\")
    if not agg:
        w('\\multicolumn{5}{c}{no measurements yet: run the orchestrator with the latest firmware} \\\\')
    w('\\bottomrule\\end{tabular}\\end{table}')

    # ------------------------------------------------------------ 6. volumen de datos
    n_ev = db.execute(f'SELECT COUNT(*) FROM events WHERE session_id IN ({q})', sids).fetchone()[0]
    by_src = db.execute(f'SELECT source, COUNT(*) n FROM events WHERE session_id IN ({q}) GROUP BY source ORDER BY n DESC',
                        sids).fetchall()
    size_kb = os.path.getsize(a.db) / 1024
    per_cycle = n_ev / len(cyc) if cyc else 0
    w('\\begin{table}[H]\\centering\\small')
    w(f'\\caption{{Data volume in the historian: {n_ev} events ({per_cycle:.0f} per cycle on average), database file '
      f'{size_kb:.0f}\\,kB.}}\\label{{tab:volume}}')
    w('\\begin{tabular}{@{}lr@{}}\\toprule Event source & Events \\\\\\midrule')
    for r in by_src:
        w(f"{esc(r['source'])} & {r['n']} \\\\")
    w('\\bottomrule\\end{tabular}\\end{table}')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(W) + '\n')
    print(f'{OUT}: {len(sess)} sesiones, {len(cyc)} ciclos, {len(marks)} lecturas de marca, {len(meas)} medidas, {n_ev} eventos')
    return 0


if __name__ == '__main__':
    sys.exit(main())
