"""Gráficas del informe a partir del historian (data/scada.db).

    python docs/report/make_figures.py          # escribe docs/report/img/fig_*.pdf

Todas salen de la base de datos real: ciclos, KPI, eventos y marcas. Sesión larga = la de más ciclos.
"""
import json
import os
import re
import sqlite3
from datetime import datetime

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, '..', '..', 'data', 'scada.db')
IMG = os.path.join(HERE, 'img')

# paleta (colores con buen contraste y distinguibles para daltonismo)
RED, GREEN, GREY = '#d1495b', '#2e9e5b', '#8a939b'
BLUE, ORANGE, PURPLE, TEAL, GOLD = '#3a6ea5', '#e08a2c', '#7b5ea7', '#2a9d8f', '#c9a227'
INK, MUTE = '#1d2328', '#5f6b75'
GRADE_COLOR = {'OK': GREEN, 'ERROR': RED, 'NO': ORANGE, 'SIN': GOLD}

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.titlesize': 10, 'axes.titleweight': 'bold',
    'axes.edgecolor': '#b9c0c6', 'axes.labelcolor': INK, 'xtick.color': MUTE, 'ytick.color': MUTE,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e9ec',
    'grid.linewidth': 0.7, 'axes.axisbelow': True, 'legend.frameon': False, 'figure.dpi': 150,
})

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
S = con.execute('select session_id, count(*) n from cycles group by session_id order by n desc limit 1').fetchone()[0]
cycles = [dict(r) for r in con.execute('select * from cycles order by session_id, cycle')]
long_ = [c for c in cycles if c['session_id'] == S]
kpi = [dict(r) for r in con.execute('select * from kpi where session_id=? order by cycle', (S,))]
TESTS = [c['cycle'] for c in long_ if c['grade'] != 'OK']


def ts(x):
    return datetime.fromisoformat(x).timestamp()


def save(fig, name):
    fig.savefig(os.path.join(IMG, name), bbox_inches='tight')
    plt.close(fig)
    print(name)


# ------------------------------------------------------------------ 1. clasificación
def real_color(c):
    """Color real de la pieza: el declarado, salvo la prueba de declaración errónea (la cámara y el contenedor lo
    confirman) y los ciclos sin pieza."""
    if c['no_part']:
        return 'none'
    if c['grade'] == 'ERROR':
        return c['pick_color']          # pieza en su contenedor real; ver texto del informe
    return c['declared_color']


cats = ['red', 'green', 'none']
labels = {'red': 'red part', 'green': 'green part', 'none': 'no part'}
M = np.zeros((3, 3), int)
D = np.zeros((3, 3), int)       # declarado vs cámara
for c in cycles:
    cam = c['detected_color'] or 'none'
    M[cats.index(real_color(c)), cats.index(cam)] += 1
    dec = c['declared_color'] if c['declared_color'] in ('red', 'green') else 'none'
    D[cats.index(dec), cats.index(cam)] += 1

fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw={'wspace': 0.55})
for ax, mat, title, ylab in ((axes[0], M, 'Real part vs camera', 'Real part on the AGV'),
                             (axes[1], D, 'Operator declaration vs camera', 'Declared by the operator')):
    ax.grid(False)
    for i in range(3):
        for j in range(3):
            v = mat[i, j]
            col = (GREEN if i == j else RED) if v else '#f3f5f6'
            ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, color=col, alpha=.18 if v else 1, lw=0))
            ax.text(j, i, str(v), ha='center', va='center', fontsize=15, fontweight='bold',
                    color=(GREEN if i == j else RED) if v else '#b9c0c6')
    ax.set_xlim(-.5, 2.5); ax.set_ylim(2.5, -.5)
    ax.set_xticks(range(3)); ax.set_yticks(range(3))
    ax.set_xticklabels(['red', 'green', 'none']); ax.set_yticklabels([labels[k] if ylab.startswith('Real') else
                                                                     {'red': 'red', 'green': 'green', 'none': 'unknown'}[k] for k in cats])
    ax.set_xlabel('Camera reading'); ax.set_ylabel(ylab); ax.set_title(title, loc='left')
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
for j, t in ((1, 'test: green part\ndeclared red'), (2, 'test: no part\ndeclared red')):
    axes[1].text(j, .3, t, ha='center', va='center', fontsize=6.5, color=RED)
save(fig, 'fig_classification.pdf')

# ------------------------------------------------------------------ 2. fracción de la ROI por ciclo
rows = []
for s, cy, det in con.execute("select session_id, cycle, detail from events where source='CAMARA' and event='COLOR' order by id"):
    m = re.search(r'rojo (\d+)%, verde (\d+)%', det or '')
    if m and s in [c['session_id'] for c in cycles]:
        rows.append((s, cy, det.split()[0], int(m.group(1)), int(m.group(2))))
fig, ax = plt.subplots(figsize=(7.2, 2.6))
x = np.arange(len(rows))
red = [r[3] for r in rows]; grn = [r[4] for r in rows]
ax.bar(x, [max(a, b) for a, b in zip(red, grn)], .7, color=[RED if a > b else GREEN for a, b in zip(red, grn)])
ax.axhline(6, color=INK, lw=1, ls='--')
ax.legend(handles=[Patch(color=RED, label='red part: % of the ROI that is red'),
                   Patch(color=GREEN, label='green part: % of the ROI that is green'),
                   plt.Line2D([], [], color=INK, ls='--', label='decision threshold 6 %')], loc='upper left', ncol=3, fontsize=7.5)
ax.set_xticks(x)
ax.set_xticklabels([f'S{r[0]}\n{r[1]}' for r in rows], fontsize=6.5)
ax.set_xlabel('Session and cycle (every cycle with a part). The other color was 0 % in every cycle.')
ax.set_ylabel('% of the ROI')
ax.set_ylim(0, 105); ax.set_xlim(-.7, len(rows) - .3)
ax.set_title('Color fractions seen by the camera at the moment of the decision', loc='left')
save(fig, 'fig_roi_fraction.pdf')

# ------------------------------------------------------------------ 3. tiempo de ciclo de la sesión larga
fig, ax = plt.subplots(figsize=(7.2, 2.7))
cx = [c['cycle'] for c in long_]
ax.bar(cx, [c['cycle_time_s'] for c in long_], color=[GRADE_COLOR[c['grade']] for c in long_], width=.75)
ax.axhline(55, color=INK, lw=1, ls='--')
ax.text(24.6, 55.4, 'ideal cycle 55 s', ha='right', fontsize=7.5)
ax.set_ylim(45, 57); ax.set_xticks(cx); ax.set_xlim(.3, max(cx) + .7)
ax.set_xlabel(f'Cycle (session {S})'); ax.set_ylabel('Cycle time [s]')
names = {'OK': 'correct part, sorted', 'ERROR': 'wrong declaration (test)', 'NO': 'no part, declared red (test)',
         'SIN': 'no part, not declared (test)'}
ax.legend(handles=[Patch(color=GRADE_COLOR[g], label=names[g]) for g in ('OK', 'ERROR', 'SIN', 'NO')],
          loc='upper center', ncol=4, fontsize=7.5, bbox_to_anchor=(.5, -.2))
ax.set_title('Cycle time of every cycle of the long session', loc='left')
save(fig, 'fig_cycle_times.pdf')

# ------------------------------------------------------------------ 4. evolución del OEE
fig, ax = plt.subplots(figsize=(7.2, 2.9))
k = [r['cycle'] for r in kpi]
for key, col, lab, lw in (('oee', INK, 'OEE', 2.2), ('availability', BLUE, 'Availability', 1.3),
                          ('performance', PURPLE, 'Performance', 1.3), ('quality', GREEN, 'Quality', 1.3)):
    ax.plot(k, [100 * r[key] for r in kpi], color=col, lw=lw, marker='o', ms=2.8, label=lab)
for t in TESTS:
    ax.axvspan(t - .5, t + .5, color=RED, alpha=.09, lw=0)
ax.text(np.mean(TESTS), 18, 'test cycles 4-6', ha='center', fontsize=7.5, color=RED)
last = kpi[-1]
ax.annotate(f"OEE {100 * last['oee']:.1f} %", xy=(k[-1], 100 * last['oee']), xytext=(k[-1] - 4.5, 55),
            fontsize=8, fontweight='bold', arrowprops=dict(arrowstyle='->', lw=.8))
ax.set_ylim(12, 104); ax.set_xticks(k); ax.set_xlim(.5, k[-1] + .5)
ax.set_xlabel(f'Cycle (session {S})'); ax.set_ylabel('% (cumulative over the session)')
ax.legend(loc='lower right', ncol=4, fontsize=8)
ax.set_title('OEE and its three factors, recalculated after every cycle', loc='left')
save(fig, 'fig_oee.pdf')

# ------------------------------------------------------------------ 5. cronograma de cada ciclo
ev = {}
for r in con.execute("select cycle, ts_utc, source, event, detail from events where session_id=? order by id", (S,)):
    ev.setdefault(r['cycle'], []).append((ts(r['ts_utc']), r['source'], r['event'], r['detail'] or ''))


def first(lst, src, evn, det_prefix='', after=0):
    for t, s, e, d in lst:
        if t >= after and s == src and e == evn and d.startswith(det_prefix):
            return t
    return None


SEG = [('M1→M2', BLUE), ('gate M2', GOLD), ('M2→M4', BLUE), ('at M4', RED),
       ('M4→M3', BLUE), ('gate M3', GOLD), ('M3→M1', BLUE), ('turn', GREY)]
LEG = [('AGV driving', BLUE), ('waiting at the gate (3 s after the IR)', GOLD),
       ('at M4: camera + pick (the AGV leaves when the part is lifted)', RED), ('turn at M1', GREY)]
fig, ax = plt.subplots(figsize=(7.2, 3.9))
dur = []
for c in long_:
    L = ev.get(c['cycle'], [])
    t0 = first(L, 'ALVIK', 'AVANZA', 'M1 -> M2')
    if t0 is None:
        continue
    p = [t0]
    p.append(first(L, 'ALVIK', 'LLEGA', 'M2', p[-1]))
    p.append(first(L, 'ALVIK', 'AVANZA', 'M2 -> M4', p[-1]))
    p.append(first(L, 'ALVIK', 'LLEGA', 'M4', p[-1]))
    p.append(first(L, 'ALVIK', 'AVANZA', 'M4 -> M3', p[-1]))
    p.append(first(L, 'ALVIK', 'LLEGA', 'M3', p[-1]))
    p.append(first(L, 'ALVIK', 'AVANZA', 'M3 -> M1', p[-1]))
    p.append(first(L, 'ALVIK', 'LLEGA', 'M1', p[-1]))
    p.append(first(L, 'PC', 'VUELTA COMPLETA', '', p[-1]))
    if None in p:
        continue
    d = np.diff(p)
    dur.append((c['cycle'], d))
    left = 0
    for (lab, col), w in zip(SEG, d):
        ax.barh(c['cycle'], w, left=left, color=col, height=.72, edgecolor='white', lw=.4)
        left += w
    ax.text(left + .3, c['cycle'], f'{left:.1f} s', va='center', fontsize=6.5, color=MUTE)
ax.invert_yaxis()
ax.set_yticks([c for c, _ in dur])
ax.set_ylabel(f'Cycle (session {S})'); ax.set_xlabel('Time from the start order at M1 [s]')
ax.set_xlim(0, 62)
ax.grid(axis='y', visible=False)
ax.legend(handles=[Patch(color=col, label=lab) for lab, col in LEG], loc='upper center', bbox_to_anchor=(.5, -.11),
          ncol=2, fontsize=7.5)
mean = np.mean([d for c, d in dur if c not in TESTS], axis=0)
edges = np.concatenate([[0], np.cumsum(mean)])
keep = ('M1→M2', 'M2→M4', 'at M4', 'M4→M3', 'M3→M1')
sec = ax.secondary_xaxis('top')
sec.set_xticks([(a + b) / 2 for (lab, _), a, b in zip(SEG, edges[:-1], edges[1:]) if lab in keep], list(keep), fontsize=7)
sec.tick_params(length=0, pad=1)
ax.set_title('Where the time goes: every step of every cycle', loc='left', pad=16)
save(fig, 'fig_cycle_steps.pdf')
DUR = {c: d for c, d in dur}

# ------------------------------------------------------------------ 6. repetibilidad de los tiempos
def gate_times():
    op, cl, dl = [], [], []
    rows = list(con.execute("select ts_utc, event from events where session_id=? and source='ARDUINO' order by id", (S,)))
    last_open = last_close = last_irclose = None
    for r in rows:
        t, e = ts(r['ts_utc']), r['event']
        if e.startswith('BARRIER OPENING'):
            last_open = t
        elif e.startswith('BARRIER OPEN ') and last_open:
            op.append(t - last_open); last_open = None
        elif e.startswith('BARRIER CLOSING'):
            last_close = t
            if last_irclose:
                dl.append(t - last_irclose); last_irclose = None
        elif e.startswith('BARRIER CLOSED') and last_close:
            cl.append(t - last_close); last_close = None
        elif e in ('IR B 1', 'IR A 1'):
            last_irclose = t        # el último IR antes de CLOSING es el que cierra
    return op, cl, dl


op, cl, dl = gate_times()
waits = [w for c in long_ for w in json.loads(c['gate_wait_s'] or '[]')]
cam = [c['detect_s'] for c in long_ if not c['no_part'] and c['detect_s']]
data = [('Camera\ndecision', cam, RED, 'target < 8 s'), ('Gate\nopening', op, BLUE, ''), ('Gate\nclosing', cl, BLUE, ''),
        ('IR to closing\n(target 1 s)', dl, PURPLE, ''), ('IR to move order\n(target 3 s)', waits, GOLD, '')]
fig, axes = plt.subplots(1, len(data), figsize=(7.2, 2.6), gridspec_kw={'wspace': .9})
rng = np.random.default_rng(1)
for ax, (lab, v, col, _) in zip(axes, data):
    v = np.array(v)
    ax.boxplot(v, widths=.5, showfliers=False, medianprops=dict(color=INK), boxprops=dict(color=MUTE),
               whiskerprops=dict(color=MUTE), capprops=dict(color=MUTE))
    ax.scatter(1 + rng.uniform(-.17, .17, len(v)), v, s=9, color=col, alpha=.75, lw=0, zorder=3)
    ax.set_xticks([]); ax.set_title(lab, fontsize=8, fontweight='normal')
    ax.text(.5, -.1, f'n={len(v)}\n{v.mean():.2f} ± {v.std():.2f} s', transform=ax.transAxes, ha='center', va='top',
            fontsize=7, color=INK)
    pad = max(.02, (v.max() - v.min()) * .25)
    ax.set_ylim(v.min() - pad, v.max() + pad)
    ax.tick_params(labelsize=7)
axes[0].set_ylabel('seconds')
fig.suptitle(f'Repeatability of the timed steps (session {S})', x=.07, ha='left', fontsize=10, fontweight='bold', y=1.06)
save(fig, 'fig_timing.pdf')

# ------------------------------------------------------------------ números para el texto
part = [c['cycle_time_s'] for c in long_ if not c['no_part']]
print('stats', dict(cycles=len(long_), part=len(part), part_mean=round(np.mean(part), 2), part_sd=round(np.std(part), 2),
                    cam_mean=round(np.mean(cam), 2), cam_sd=round(np.std(cam), 2),
                    open=round(np.mean(op), 3), close=round(np.mean(cl), 3), delay=round(np.mean(dl), 3),
                    wait=round(np.mean(waits), 3), n_open=len(op)))
seg_mean = np.mean([d for c, d in dur if c not in TESTS], axis=0)
print('segments', {lab: round(float(m), 2) for (lab, _), m in zip(SEG, seg_mean)}, 'sum', round(float(seg_mean.sum()), 2))
print('M real vs cam', M.tolist(), 'D declared vs cam', D.tolist())
