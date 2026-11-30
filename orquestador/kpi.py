"""KPI de la línea calculados en el PC (nivel 2 de ISA-95) a partir de los ciclos registrados.

Un ciclo empieza cuando el operador lo inicia en M1 y termina cuando el Alvik vuelve a M1 y gira (o cuando se aborta).

OEE = disponibilidad x rendimiento x calidad, definido así para esta célula:
  - Tiempo planificado: desde el inicio del primer ciclo hasta el final del último (incluye la espera en M1 entre ciclos:
    carga de la pieza por el operador, y el tiempo de los ciclos abortados).
  - Tiempo de marcha: suma de las duraciones de los ciclos completados.
  - Disponibilidad = tiempo de marcha / tiempo planificado.
  - Rendimiento = (tiempo de ciclo ideal x ciclos completados) / tiempo de marcha (máximo 1). Tiempo ideal por defecto
    55 s: el mejor ciclo completo con pick medido en la línea real fue de ~58 s con 3 s de espera en el cruce.
  - Calidad = ciclos buenos / ciclos completados. Bueno = pieza clasificada correctamente según el color real declarado por
    el operador (OK) o, si no se declaró, pieza recogida y dejada en un contenedor. Malo = clasificación errónea, pieza no
    detectada teniendo color declarado, o ciclo sin pieza.
Otros: exactitud de clasificación (solo ciclos con color declarado), piezas buenas por hora, tiempo medio de ciclo,
espera media en el cruce y tiempo medio parado en M4.
"""

IDEAL_CYCLE_S = 55.0


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def is_good(c):
    if c['result'] != 'OK':
        return False
    if c['grade'] == 'OK':
        return True
    if c['grade'] in ('ERROR', 'NO'):
        return False
    return bool(c['picked'])            # sin color declarado (o sin cámara): cuenta si la pieza se recogió


def compute(cycles, ideal_cycle_s=IDEAL_CYCLE_S):
    """cycles: lista de dict con start, end (epoch s), cycle_time_s, result ('OK'/'ABORTADO'), grade
    ('OK'/'ERROR'/'NO'/'SIN'/None), picked (bool), gate_wait_s (lista), dwell_m4_s, pick_s.
    Devuelve un dict con los KPI (fracciones entre 0 y 1; None si aún no hay datos)."""
    done = [c for c in cycles if c['result'] == 'OK']
    k = {'cycles': len(cycles), 'completed': len(done), 'aborted': len(cycles) - len(done),
         'availability': None, 'performance': None, 'quality': None, 'oee': None, 'accuracy': None,
         'good': sum(1 for c in done if is_good(c)), 'good_per_hour': None, 'mean_cycle_s': None,
         'mean_gate_wait_s': None, 'mean_dwell_m4_s': None, 'ideal_cycle_s': ideal_cycle_s,
         'planned_s': None, 'run_s': None}
    if not cycles:
        return k
    planned = max(c['end'] for c in cycles) - min(c['start'] for c in cycles)
    run = sum(c['cycle_time_s'] for c in done)
    k['planned_s'], k['run_s'] = round(planned, 1), round(run, 1)
    if planned > 0:
        k['availability'] = min(1.0, run / planned)
        k['good_per_hour'] = k['good'] / planned * 3600
    if run > 0:
        k['performance'] = min(1.0, ideal_cycle_s * len(done) / run)
    if done:
        k['quality'] = k['good'] / len(done)
        k['mean_cycle_s'] = run / len(done)
    if None not in (k['availability'], k['performance'], k['quality']):
        k['oee'] = k['availability'] * k['performance'] * k['quality']
    graded = [c for c in done if c['grade'] in ('OK', 'ERROR', 'NO')]
    if graded:
        k['accuracy'] = sum(1 for c in graded if c['grade'] == 'OK') / len(graded)
    k['mean_gate_wait_s'] = _mean([w for c in done for w in c.get('gate_wait_s', [])])
    k['mean_dwell_m4_s'] = _mean([c.get('dwell_m4_s') for c in done])
    for key in ('availability', 'performance', 'quality', 'oee', 'accuracy', 'good_per_hour', 'mean_cycle_s',
                'mean_gate_wait_s', 'mean_dwell_m4_s'):
        if k[key] is not None:
            k[key] = round(k[key], 4)
    return k


def cycle_from_rows(rows, lap, start, end, result='OK'):
    """Resume un ciclo a partir de las filas del registro (Journal) de esa vuelta."""
    mine = [r for r in rows if r['vuelta'] == lap]

    def f(r):
        try:
            return float(r['duracion_s'])
        except (TypeError, ValueError):
            return None

    declared = next((r['detalle'] for r in mine if r['fuente'] == 'OPERADOR' and r['evento'] == 'COLOR REAL'), None)
    detected = next((r['detalle'].split()[0] for r in mine if r['fuente'] == 'CAMARA' and r['evento'] == 'COLOR'), None)
    no_part = any(r['fuente'] == 'CAMARA' and r['evento'] == 'SIN PIEZA' for r in mine)
    grade = next((r['detalle'].split()[0] for r in mine if r['evento'] == 'CLASIFICACION'), None)
    picked = any(r['evento'] == 'PICK COMPLETO' for r in mine)
    pick_color = next((r['detalle'].split()[1] for r in mine if r['fuente'] == 'PC' and r['evento'] == 'PICK'), None)
    return {
        'cycle': lap, 'start': start, 'end': end, 'cycle_time_s': round(end - start, 2), 'result': result,
        'declared_color': declared, 'detected_color': detected, 'pick_color': pick_color, 'no_part': no_part,
        'grade': grade, 'picked': picked,
        'gate_wait_s': [f(r) for r in mine if r['evento'] == 'ORDEN AVANZAR' and f(r) is not None],
        'dwell_m4_s': next((f(r) for r in mine if r['evento'] == 'BRAZO FUERA'), None),
        'pick_s': next((f(r) for r in mine if r['evento'] == 'PICK COMPLETO'), None),
        'detect_s': next((f(r) for r in mine if r['fuente'] == 'CAMARA' and r['evento'] in ('COLOR', 'SIN PIEZA')), None),
    }
