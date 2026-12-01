"""Vista HTML de la base de datos del historian (data/scada.db), para revisarla en el navegador.

    python orquestador/db_view.py              # última sesión con ciclos
    python orquestador/db_view.py --sesion 5

Genera data/scada_view.html (carpeta ignorada por git): esquema de cada tabla con su número de filas, las sesiones,
los ciclos y KPI de la sesión, las marcas, las medidas y los eventos de un ciclo de ejemplo.
"""
import argparse
import html
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, '..', 'data', 'scada.db')
OUT = os.path.join(HERE, '..', 'data', 'scada_view.html')

CSS = """
:root{--bg:#f6f7f8;--card:#fff;--ink:#1d2328;--mute:#66707a;--line:#e1e5e9;--head:#e3f1f0;--zebra:#f2f4f5;--ok:#1f7a3a;--bad:#b3261e;--warn:#9a6200}
@media (prefers-color-scheme:dark){:root{--bg:#15191d;--card:#1d2328;--ink:#e6e9ec;--mute:#9aa4ad;--line:#2d343a;--head:#1f3836;--zebra:#222a30;--ok:#6fcf8e;--bad:#ff8a80;--warn:#ffc266}}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif}
main{max-width:1200px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px}p.m{color:var(--mute);margin:0 0 12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow-x:auto;margin-bottom:12px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:5px 9px;text-align:left;white-space:nowrap;border-bottom:1px solid var(--line)}
th{background:var(--head);position:sticky;top:0}tr:nth-child(even) td{background:var(--zebra)}
td.n{text-align:right;font-variant-numeric:tabular-nums}.OK{color:var(--ok);font-weight:600}.ERROR,.NO{color:var(--bad);font-weight:600}.SIN{color:var(--warn);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}.grid .card{padding:10px 12px}.grid b{font-size:15px}
code{font-size:12px;color:var(--mute)}td.wrap{white-space:normal;min-width:280px}
"""


def table(cur, sql, args=(), cls_col=None, wrap=()):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    h = ['<div class="card"><table><tr>' + ''.join(f'<th>{html.escape(c)}</th>' for c in cols) + '</tr>']
    for r in rows:
        tds = []
        for c, v in zip(cols, r):
            if isinstance(v, float):
                v = f'{v:.3f}'.rstrip('0').rstrip('.')
            cls = []
            if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace('.', '', 1).lstrip('-').isdigit()):
                cls.append('n')
            if c == cls_col and v:
                cls.append(str(v))
            if c in wrap:
                cls.append('wrap')
            tds.append(f'<td class="{" ".join(cls)}">{html.escape("" if v is None else str(v))}</td>')
        h.append('<tr>' + ''.join(tds) + '</tr>')
    h.append('</table></div>')
    return '\n'.join(h), len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--sesion', type=int)
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    cur = con.cursor()
    s = a.sesion or cur.execute('select max(session_id) from cycles').fetchone()[0]
    out = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>SCADA historian</title><style>{CSS}</style></head><body><main>',
           f'<h1>SCADA historian · data/scada.db</h1><p class="m">Session {s} in detail. File size '
           f'{os.path.getsize(a.db) / 1024:.0f} kB.</p>']

    out.append('<h2>Tables</h2><div class="grid">')
    for (name,) in cur.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by rowid").fetchall():
        n = con.execute(f'select count(*) from {name}').fetchone()[0]
        cols = ', '.join(c[1] for c in con.execute(f'pragma table_info({name})'))
        out.append(f'<div class="card"><b>{name}</b> · {n} rows<br><code>{html.escape(cols)}</code></div>')
    out.append('</div>')

    out.append('<h2>sessions</h2>')
    out.append(table(cur, 'select id, started_utc, ended_utc, csv_log from sessions order by id')[0])

    out.append(f'<h2>cycles · session {s}</h2>')
    out.append(table(cur, 'select cycle, start_utc, round(cycle_time_s,1) cycle_s, result, declared_color declared, '
                          'detected_color camera, pick_color bin, no_part, grade, picked, gate_wait_s, '
                          'round(dwell_m4_s,1) dwell_m4_s, round(pick_s,1) pick_s, round(detect_s,2) detect_s '
                          'from cycles where session_id=? order by cycle', (s,), cls_col='grade')[0])

    out.append(f'<h2>kpi · session {s} (one row after every cycle)</h2>')
    out.append(table(cur, 'select cycle, round(100*availability,1) "avail %", round(100*performance,1) "perf %", '
                          'round(100*quality,1) "quality %", round(100*oee,1) "OEE %", round(100*accuracy,1) "accuracy %", '
                          'good, completed, round(good_per_hour) "good/h", round(mean_cycle_s,1) mean_cycle_s, '
                          'round(planned_s) planned_s, round(run_s) run_s from kpi where session_id=? order by cycle', (s,))[0])

    out.append(f'<h2>marks · session {s} (Alvik telemetry, grouped by mark)</h2>')
    mcols = [c[1] for c in con.execute('pragma table_info(marks)')]
    exprs = [('h', 'hue'), ('line_l+line_c+line_r', 'line sum'), ('dist_cm', 'dist cm'), ('leg_s', 'leg s'), ('battery', 'battery %')]
    sel = ', '.join(f'round(avg({e}),1) "{n} mean", round(min({e}),1) "{n} min", round(max({e}),1) "{n} max"'
                    for e, n in exprs if all(p in mcols for p in e.split('+')))
    out.append(table(cur, f'select direction, mark, kind, count(*) n, {sel} from marks where session_id=? '
                          f'group by direction, mark, kind order by min(id)', (s,))[0])

    out.append(f'<h2>measurements · session {s}</h2>')
    out.append(table(cur, 'select phase, name, value, unit, n, vmin, vmax from measurements where session_id=? order by id', (s,))[0])

    first = cur.execute('select min(cycle) from cycles where session_id=? and grade="SIN"', (s,)).fetchone()[0] or 1
    out.append(f'<h2>events · session {s}, cycle {first} (every message, as stored)</h2>')
    out.append(table(cur, 'select substr(ts_utc,12,12) time_utc, source, event, detail, duration_s from events '
                          'where session_id=? and cycle=? order by id', (s, first), wrap=('event', 'detail'))[0])
    out.append('</main></body></html>')
    open(OUT, 'w', encoding='utf-8').write('\n'.join(out))
    print(os.path.abspath(OUT))


if __name__ == '__main__':
    main()
