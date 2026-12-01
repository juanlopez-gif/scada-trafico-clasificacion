"""Versión en inglés del esquema de conexiones (docs/img/conexiones_line_controller.svg) para el informe.
Uso: python docs/report/make_wiring_en.py  -> docs/report/img/wiring_line_controller_en.svg
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'img', 'conexiones_line_controller.svg')
DST = os.path.join(HERE, 'img', 'wiring_line_controller_en.svg')

T = {
    '(ángulo con servo.read())': '(angle from servo.read())',
    '+5V EXTERNA = la misma fuente para servo y vacío (los IR, al 5V del Arduino)':
        '+4.8V EXTERNAL (4 x NiMH AA) = same supply for servo and vacuum (IR sensors on the Arduino 5V)',
    '+5V EXTERNA': '+4.8V EXTERNAL',
    '0° cerrada · 90° abierta': '0° closed · 90° open',
    '1. Todas las GND unidas: Arduino, fuente externa, IR, servo, vacío, LEDs y pulsador. El +5 V externo NO se une al pin 5V del Arduino.':
        '1. All GNDs connected: Arduino, external supply, IR, servo, vacuum, LEDs and button. The external +4.8 V is NOT connected to the Arduino 5V pin.',
    '2. Fuente externa de 5 V, 2 A o más (servo + bomba). IR al 5V del Arduino: en la fuente externa recogían el ruido de bomba y servo. Condensador 470–1000 µF junto al servo.':
        '2. External supply: 4 x 1.2 V NiMH AA cells = 4.8 V (servo + pump + valve). The IR sensors use the Arduino 5V to avoid pump and servo noise.',
    '3. IR y pulsador sin resistencias externas: el Arduino usa INPUT_PULLUP (IR detecta = LOW, pulsado = LOW).':
        '3. IR sensors and button need no external resistors: the Arduino uses INPUT_PULLUP (IR detects = LOW, pressed = LOW).',
    '4 patas: usa 2 en DIAGONAL': '4 pins: use 2 DIAGONAL pins',
    '4. Pulsador de 4 patas: las patas van unidas por parejas por dentro. Usa dos patas en diagonal (naranja): una a D2 y la otra a GND; las otras dos, libres.':
        '4. 4-pin button: pins are joined in pairs inside. Use two diagonal pins (orange): one to D2, the other to GND; the other two stay free.',
    'ALIMENTACIÓN': 'POWER',
    'Abre y cierra la barrera': 'Opens and closes the gate',
    'Barrera abierta → Alvik sigue': 'Gate open → Alvik may go',
    'Barrera cerrada': 'Gate closed',
    'Barrera moviéndose': 'Gate moving',
    'Bomba (D9)': 'Pump (D9)',
    'CABLE DE SEÑAL': 'SIGNAL WIRE',
    'COMPONENTE': 'COMPONENT',
    'Conexiones del Arduino de la línea (line_controller.ino)': 'Line Arduino wiring (line_controller.ino)',
    'Ida: cierra al pasar': 'Outbound: closes after the AGV',
    'Ida: ve el Alvik → abre': 'Outbound: sees the Alvik → opens',
    'Importante': 'Notes',
    'LED amarillo': 'Yellow LED',
    'LED rojo': 'Red LED',
    'LED verde': 'Green LED',
    'Lo pulsa el operario en M1': 'Pressed by the operator at M1',
    'Pulsador "hay pieza"': '"Part loaded" button',
    'QUÉ HACE': 'FUNCTION',
    'Servo SG90 (barrera)': 'Servo SG90 (gate)',
    'Vacío + barrera + semáforo + pulsador en el mismo Arduino UNO R4 WiFi (USB al PC, COM8, 9600 baud)':
        'Vacuum + gate + traffic light + button on one Arduino UNO R4 WiFi (USB to PC, COM8, 9600 baud)',
    'Ventosa del myCobot': 'myCobot suction cup',
    'Vuelta: cierra al pasar': 'Return: closes after the AGV',
    'Vuelta: ve el Alvik → abre': 'Return: sees the Alvik → opens',
    'Válvula (D10)': 'Valve (D10)',
    'amarillo': 'yellow',
    'antes de la barrera, lado M2': 'before the gate, M2 side',
    'azul': 'blue',
    'cable cualquiera': 'any wire',
    'después de la barrera, lado M3': 'after the gate, M3 side',
    'igual que ahora': 'existing wiring',
    'marrón': 'brown',
    'montaje actual, SIN CAMBIOS': 'P30N06LE MOSFETs + 1N4001 diodes',
    'negro': 'black',
    'pata larga (+) hacia la resistencia · pata corta (−) a GND': 'long leg (+) to the resistor · short leg (−) to GND',
    'rojo': 'red',
    'órdenes p / r / o del PC': 'p / r / o commands from the PC',
    '→ mensaje BUTTON PIECE': '→ BUTTON PIECE message',
}

s = open(SRC, encoding='utf-8').read()
for es, en in sorted(T.items(), key=lambda kv: -len(kv[0])):      # primero los textos largos
    s = s.replace('>' + es + '<', '>' + en + '<')
s = s.replace('lang="es"', 'lang="en"')
os.makedirs(os.path.dirname(DST), exist_ok=True)
open(DST, 'w', encoding='utf-8').write(s)
print(DST)
