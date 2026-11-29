"""Esquema (vista superior) de la carretera de cinta negra con la marca azul de parada para el Alvik."""
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, FancyArrowPatch

out = sys.argv[1]
BLACK, BLUE, TABLE = '#1a1a1a', '#1f5fd6', '#ffffff'
ROBOT, SENSOR = '#d9dde3', '#e8590c'

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.2), gridspec_kw={'width_ratios': [1.25, 1]})
fig.patch.set_facecolor('#f1f3f5')

# ---------- Panel 1: vista general ----------
ax = ax1
ax.set_facecolor(TABLE)
ax.set_xlim(0, 100); ax.set_ylim(0, 70); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_edgecolor('#adb5bd')
ax.set_title('Vista superior de la mesa', fontsize=14, weight='bold', pad=10)
W = 4  # ancho de la cinta (esquematico)
# circuito: rectangulo de esquinas redondeadas hecho con la cinta
road = FancyBboxPatch((12, 12), 76, 46, boxstyle='round,pad=0,rounding_size=12', fill=False, lw=W * 4.2, ec=BLACK)
ax.add_patch(road)
# marca azul atravesando la cinta en el tramo inferior
ax.add_patch(Rectangle((60, 12 - W * 0.9), 4, W * 1.8, color=BLUE, zorder=3))
ax.annotate('marca azul\n(parada)', xy=(62, 12 + W), xytext=(70, 25), fontsize=11, color=BLUE, weight='bold',
            arrowprops=dict(arrowstyle='->', color=BLUE, lw=1.5))
# Alvik acercandose por el tramo inferior (va de izquierda a derecha)
ax.add_patch(FancyBboxPatch((36, 12 - 4.5), 10, 9, boxstyle='round,pad=0,rounding_size=2', fc=ROBOT, ec='#495057', lw=1.5, zorder=4))
ax.add_patch(Circle((45, 12), 0.9, color=SENSOR, zorder=5))
ax.text(41, 12, 'Alvik', ha='center', va='center', fontsize=9, weight='bold', zorder=6)
ax.add_patch(FancyArrowPatch((47.5, 12), (57, 12), arrowstyle='-|>', mutation_scale=18, color='#2b8a3e', lw=2, zorder=4))
ax.text(52, 16.5, 'sentido', ha='center', fontsize=9, color='#2b8a3e')
ax.text(50, 45, 'mesa blanca', ha='center', fontsize=12, color='#868e96', style='italic')
ax.annotate('cinta negra\n(carretera)', xy=(88, 40), xytext=(70, 45), fontsize=11,
            arrowprops=dict(arrowstyle='->', color=BLACK, lw=1.5))

# ---------- Panel 2: detalle de la marca ----------
ax = ax2
ax.set_facecolor(TABLE)
ax.set_xlim(0, 30); ax.set_ylim(0, 24); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_edgecolor('#adb5bd')
ax.set_title('Detalle de la marca (a escala aproximada, cm)', fontsize=14, weight='bold', pad=10)
y0, tw = 10, 2.5  # cinta de ~2.5 cm de ancho, solo como referencia
ax.add_patch(Rectangle((0, y0), 30, tw, color=BLACK))
mx, ml = 19, 3.5  # marca de 3-4 cm a lo largo
over = 0.6       # sobresale un poco por cada lado de la cinta
ax.add_patch(Rectangle((mx, y0 - over), ml, tw + 2 * over, color=BLUE, zorder=3))
# cotas
ax.annotate('', xy=(mx, y0 + tw + 2.2), xytext=(mx + ml, y0 + tw + 2.2), arrowprops=dict(arrowstyle='<->', lw=1.3))
ax.text(mx + ml / 2, y0 + tw + 2.7, '3–4 cm a lo largo', ha='center', fontsize=10)
ax.annotate('', xy=(mx + ml + 1.2, y0 - over), xytext=(mx + ml + 1.2, y0 + tw + over), arrowprops=dict(arrowstyle='<->', lw=1.3))
ax.text(mx + ml / 2, y0 - over - 1.0, 'tapa todo el ancho\nde la cinta (y sobresale\nun poco por cada lado)', ha='center', va='top', fontsize=10)
# Alvik (contorno) acercandose, con el sensor en la parte delantera inferior
ax.add_patch(FancyBboxPatch((4, y0 + tw / 2 - 5), 9, 10, boxstyle='round,pad=0,rounding_size=1.5', fill=False, ec='#495057', lw=1.5, ls='--', zorder=4))
ax.add_patch(Circle((12.2, y0 + tw / 2), 0.6, color=SENSOR, zorder=5))
ax.text(8.5, y0 + tw / 2 + 3.3, 'Alvik', ha='center', fontsize=10, weight='bold')
ax.annotate('sensores de línea y color\n(debajo, parte delantera)', xy=(12.2, y0 + tw / 2), xytext=(3, 2.2), fontsize=10,
            color=SENSOR, arrowprops=dict(arrowstyle='->', color=SENSOR, lw=1.3))
ax.add_patch(FancyArrowPatch((14, y0 + tw / 2), (18.3, y0 + tw / 2), arrowstyle='-|>', mutation_scale=16, color='#2b8a3e', lw=2, zorder=4))
ax.text(24.5, 2.6, 'material MATE\n(cinta aislante azul\no papel), no brillante', ha='center', fontsize=10, color=BLUE,
        bbox=dict(boxstyle='round', fc='#e7f0ff', ec=BLUE))

fig.text(0.5, 0.02, 'El Alvik sigue la cinta negra y se para en cuanto el sensor de color ve azul.  '
         'Medidas orientativas; los umbrales se calibran sobre la mesa real.', ha='center', fontsize=10, color='#495057')
plt.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig(out, dpi=150)
print('guardado', out)
