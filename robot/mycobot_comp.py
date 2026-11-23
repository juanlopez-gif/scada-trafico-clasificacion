"""Compensacion de posicionado para el myCobot Pi 280 (proyecto SCADA).

Problema medido (2026-11-22, barrido J4 -30..30 deg, vel 20, tras recalibrar J4):
  - J4 siempre queda por DEBAJO del objetivo.
  - Llegando desde arriba (angulo decreciente): error estable -1.7 .. -2.9 deg (media -2.2).
  - Llegando desde abajo (angulo creciente): error mayor y variable -1.8 .. -6.7 deg.

Estrategia: toda orden a J4 se hace "llegando desde arriba":
  - Si J4 ya esta al menos MIN_DESCENT_DEG por encima del objetivo compensado,
    baja directamente a objetivo + OFFSET_DEG.
  - Si no (viene desde abajo o esta muy cerca), primero sube a objetivo + APPROACH_DEG
    y despues baja a objetivo + OFFSET_DEG.
Las demas articulaciones se mandan sin cambios.

Historial:
  v1/v2 (servo J4 con ganancia 8, offset 2.2): fallaban para objetivos positivos (+3.3, +5.6 deg)
  porque con ganancia baja el error cambiaba de signo segun la zona.
  v3 (2026-11-22): tras apretar tornillos, ganancia del servo J4 (direccion 21) 8 -> 16 y
  recalibrar el cero, el error al bajar es estable entre -1.2 y -1.6 deg en todo el recorrido
  -> OFFSET_DEG = 1.4. Requiere que J4 tenga la ganancia 16 (ver docs/robot_setup.md).
  v4: correccion con realimentacion (_correct_j4). Si tras el movimiento |error| > 1 deg,
  reenvia la orden corrigiendo con la lectura real (maximo 2 veces). Motivo: en v3, ir a 30 deg
  desde abajo se quedaba +2.7 deg por encima.

Uso:
    from pymycobot.mycobot import MyCobot
    from mycobot_comp import send_angles_comp, send_angle_comp
    mc = MyCobot('/dev/ttyAMA0', 1000000)
    send_angles_comp(mc, [30, -20, -20, 0, 0, 0], 20)
"""
import time

J4 = 4                 # numero de articulacion (1..6)
OFFSET_DEG = 1.4       # compensacion del error estable al llegar desde arriba (ganancia J4 = 16)
APPROACH_DEG = 15.0    # cuanto se pasa por encima antes de bajar (si viene desde abajo)
MIN_DESCENT_DEG = 5.0  # bajada final minima para salir de la zona muerta del servo
J4_LIMITS = (-165.0, 165.0)  # limites aproximados de J4 en el 280
CORR_TOL_DEG = 1.0     # v4: si |error| final > esto, se corrige con la lectura real
MAX_CORRECTIONS = 2    # v4: intentos de correccion como maximo
MAX_CORR_STEP_DEG = 5.0  # v4: correccion maxima por intento
WAIT_START_S = 0.6     # wait_still: espera antes de empezar a sondear (s)
WAIT_PERIOD_S = 0.4    # wait_still: periodo de sondeo (s)


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def read_angles(mc, tries=5):
    """get_angles() a veces devuelve [] puntualmente; reintenta."""
    for _ in range(tries):
        a = mc.get_angles()
        if a and len(a) == 6:
            return a
        time.sleep(0.2)
    return None


def wait_still(mc, timeout=10.0, tol=0.3, period=None):
    """Espera hasta que dos lecturas seguidas difieran < tol en todas las articulaciones.

    La espera inicial y el periodo salen de WAIT_START_S / WAIT_PERIOD_S (se pueden cambiar desde fuera,
    p. ej. arm_server.py los baja a 0.4 / 0.25 s para acortar el ciclo).
    """
    if period is None:
        period = WAIT_PERIOD_S
    time.sleep(WAIT_START_S)  # dar tiempo a que el movimiento arranque
    t0 = time.time()
    prev = read_angles(mc)
    while time.time() - t0 < timeout:
        time.sleep(period)
        cur = read_angles(mc)
        if prev and cur and max(abs(p - c) for p, c in zip(prev, cur)) < tol:
            return cur
        prev = cur
    return prev


def _needs_approach(mc, j4_final):
    """True si J4 no esta suficientemente por encima del objetivo compensado."""
    cur = read_angles(mc)
    if cur is None:
        return True
    return cur[J4 - 1] < j4_final + MIN_DESCENT_DEG


def _correct_j4(mc, target, cmd, speed, timeout, result):
    """Correccion con realimentacion: lee J4 y, si el error supera CORR_TOL_DEG, reenvia la orden.

    - Por encima del objetivo: baja la orden en el error medido (sigue llegando desde arriba).
    - Por debajo: repite la aproximacion completa desde arriba con la orden ajustada.
    Como mucho MAX_CORRECTIONS intentos. Cada correccion se limita a +-MAX_CORR_STEP_DEG.
    """
    lo, hi = J4_LIMITS
    for _ in range(MAX_CORRECTIONS):
        if not result:
            return result
        err = result[J4 - 1] - target
        if abs(err) <= CORR_TOL_DEG:
            return result
        step = _clamp(err, -MAX_CORR_STEP_DEG, MAX_CORR_STEP_DEG)
        cmd = _clamp(cmd - step, lo, hi)
        if err < 0:  # quedo por debajo: volver a llegar desde arriba
            mc.send_angle(J4, _clamp(cmd + APPROACH_DEG, lo, hi), speed)
            wait_still(mc, timeout)
        mc.send_angle(J4, cmd, speed)
        result = wait_still(mc, timeout)
    return result


def send_angles_comp(mc, angles, speed, timeout=10.0):
    """send_angles con compensacion de J4. Bloquea hasta que el brazo se para."""
    angles = list(angles)
    j4_target = angles[J4 - 1]
    lo, hi = J4_LIMITS
    final = list(angles)
    final[J4 - 1] = _clamp(j4_target + OFFSET_DEG, lo, hi)
    if _needs_approach(mc, final[J4 - 1]):
        approach = list(angles)
        approach[J4 - 1] = _clamp(j4_target + APPROACH_DEG, lo, hi)
        mc.send_angles(approach, speed)
        wait_still(mc, timeout)
    mc.send_angles(final, speed)
    result = wait_still(mc, timeout)
    return _correct_j4(mc, j4_target, final[J4 - 1], speed, timeout, result)


def send_angle_comp(mc, joint, degree, speed, timeout=10.0):
    """send_angle con compensacion si joint == 4; si no, envio normal. Bloquea."""
    if joint != J4:
        mc.send_angle(joint, degree, speed)
        return wait_still(mc, timeout)
    lo, hi = J4_LIMITS
    final = _clamp(degree + OFFSET_DEG, lo, hi)
    if _needs_approach(mc, final):
        mc.send_angle(J4, _clamp(degree + APPROACH_DEG, lo, hi), speed)
        wait_still(mc, timeout)
    mc.send_angle(J4, final, speed)
    result = wait_still(mc, timeout)
    return _correct_j4(mc, degree, final, speed, timeout, result)
