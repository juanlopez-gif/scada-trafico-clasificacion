/*
  Controlador de la linea (Arduino UNO R4 WiFi, USB al PC, 9600 baudios).
  Sustituye a vacuum_controller.ino: mismo vacio + cruce (barrera con servo, 2 sensores IR, semaforo) + pulsador "hay pieza".
  Todo sin esperas bloqueantes (maquinas de estado con millis) para que el vacio y la barrera funcionen a la vez.

  CONEXIONES
    D9  bomba (a la etapa de potencia)        ALTO = encendida
    D10 valvula (a la etapa de potencia)      ALTO = abierta (rompe el vacio)
    D3  servo SG90, cable amarillo            rojo a fuente de 5 V aparte, marron a GND comun
    D4  IR-A E18-D80NK, cable negro           lado M2 (antes de la barrera a la ida). Marron +5 V, azul GND
    D5  IR-B E18-D80NK, cable negro           lado M3. Salida NPN: INPUT_PULLUP, LOW = detecta
    D6/D7/D8 semaforo rojo/amarillo/verde     cada LED con resistencia de 220-330 ohm a GND
    D2  pulsador "hay pieza"                  a GND (INPUT_PULLUP)

  ORDENES DEL PC
    p        -> PICK      valvula cerrada, 100 ms, bomba encendida (como vacuum_controller)
    r        -> RELEASE   bomba apagada, 100 ms, valvula abierta 700 ms, valvula cerrada
    o        -> OFF       bomba apagada y valvula cerrada
    STATUS   -> STATUS barrier=.. angle=.. ira=0/1 irb=0/1 light=R/Y/G pump=0/1 valve=0/1 closer=A/B/- glitch_a=N glitch_b=N
                blink=0/1 loop_hz=N (pasadas del bucle por segundo) loop_max_us=N (pasada mas lenta del ultimo segundo)
    BOPEN / BCLOSE       abrir / cerrar la barrera a mano (pruebas)
    ANGLES <c> <a>       fija los angulos cerrada/abierta (0-180) sin volver a subir el programa; solo con la barrera
                         cerrada. NO se guardan: al reiniciar vuelven a CLOSED_ANGLE/OPEN_ANGLE (apuntar los buenos aqui)
    ZERO                 pone a cero los contadores glitch_a / glitch_b
    BLINK ON / BLINK OFF alarma "ciclo sin pieza": los tres LEDs parpadean a la vez hasta BLINK OFF (tapa al semaforo,
                         la barrera sigue funcionando)
    ?        -> ayuda
    (p, r y o son letras sueltas sin salto de linea; el resto, lineas terminadas en \n)

  EVENTOS (los manda solo, una linea cada uno)
    READY line_controller ...              al arrancar
    IR A 1 / IR A 0 / IR B 1 / IR B 0      cambios de los sensores (1 = detecta)
    BARRIER OPENING by=A|B|CMD             semaforo AMARILLO
    BARRIER OPEN angle=<grados>            semaforo VERDE (el PC deja seguir al Alvik)
    BARRIER CLOSING by=A|B|CMD             semaforo AMARILLO
    BARRIER CLOSED angle=<grados>          semaforo ROJO
    BUTTON PIECE                           el operador pulsa "hay pieza"
    LIGHT R / LIGHT Y / LIGHT G            cambio del semaforo (se ve en el PC aunque no haya LEDs conectados)
    LIGHT BLINK / LIGHT BLINK OFF          empieza / acaba la alarma de parpadeo (al acabar se anuncia LIGHT R/Y/G)

  DIAGNOSTICO DE ALIMENTACION (primera prueba sin condensadores)
    glitch_a / glitch_b cuentan los cambios de un IR mas cortos que IR_DEBOUNCE_MS, que el antirrebote descarta.
    Si suben al arrancar la bomba o mover el servo, la fuente cae y conviene poner los condensadores.

  LOGICA DE LA BARRERA (decidida con el usuario el 2026-11-28; no depende del PC ni de la WiFi)
    - Cerrada y un IR detecta el Alvik -> se abre. El IR del OTRO lado sera el que la cierre.
      Ida: abre IR-A, cierra IR-B. Vuelta: abre IR-B, cierra IR-A.
    - Abierta: se cierra CLOSE_DELAY_MS (1 s) despues de que el IR del otro lado detecte el Alvik, sin esperar a que deje de
      verlo (cambio pedido por el usuario el 2026-11-29; antes: cuando dejaba de verlo 300 ms).
    - Cerrandose: si el IR del lado por el que se abrio detecta algo, vuelve a abrirse (seguridad). El IR de cierre no la reabre,
      porque sigue viendo el Alvik mientras se cierra. Con cierre manual (BCLOSE) la reabre cualquier IR.
    - Angulo = angulo ORDENADO al servo (servo.read(); el SG90 no da su posicion real). Se da por abierta cuando el angulo
      ordenado llega a OPEN_ANGLE y pasa SETTLE_MS (tiempo de movimiento del servo).
*/
#include <Servo.h>

// ---- pines ----
const int PIN_PUMP = 9, PIN_VALVE = 10, PIN_SERVO = 3;
const int PIN_IR_A = 4, PIN_IR_B = 5;
const int PIN_RED = 6, PIN_YELLOW = 7, PIN_GREEN = 8;
const int PIN_BUTTON = 2;

// ---- parametros (ajustar al montar la barrera) ----
int CLOSED_ANGLE = 0;                      // barrera bajada
int OPEN_ANGLE = 90;                       // barrera subida
const unsigned long STEP_MS = 10;          // 1 grado cada 10 ms -> 90 grados en ~0.9 s (fase amarilla visible)
const unsigned long SETTLE_MS = 250;       // margen para que el servo llegue al angulo ordenado
const unsigned long IR_DEBOUNCE_MS = 50;   // estado estable del IR antes de aceptarlo
const unsigned long CLOSE_DELAY_MS = 1000; // cierre: este tiempo despues de que el IR de cierre detecte el Alvik
const unsigned long BUTTON_DEBOUNCE_MS = 50;

Servo barrier;
unsigned long loop_hz = 0, loop_max_us = 0;  // medida del bucle principal (STATUS loop_hz= loop_max_us=)

// ---------- vacio ----------
enum VacStep { VAC_IDLE, VAC_PICK_WAIT, VAC_REL_WAIT, VAC_REL_OPEN };
VacStep vac = VAC_IDLE;
unsigned long vac_t = 0;

void vac_pick() {
  Serial.println("PICK");
  digitalWrite(PIN_VALVE, LOW);            // valvula cerrada
  vac = VAC_PICK_WAIT; vac_t = millis();   // 100 ms y bomba encendida
}
void vac_release() {
  Serial.println("RELEASE");
  digitalWrite(PIN_PUMP, LOW);             // bomba apagada
  vac = VAC_REL_WAIT; vac_t = millis();    // 100 ms, valvula abierta 700 ms, valvula cerrada
}
void vac_off() {
  Serial.println("OFF");
  digitalWrite(PIN_PUMP, LOW);
  digitalWrite(PIN_VALVE, LOW);
  vac = VAC_IDLE;
}
void vac_update() {
  unsigned long el = millis() - vac_t;
  if (vac == VAC_PICK_WAIT && el >= 100) { digitalWrite(PIN_PUMP, HIGH); vac = VAC_IDLE; }
  else if (vac == VAC_REL_WAIT && el >= 100) { digitalWrite(PIN_VALVE, HIGH); vac = VAC_REL_OPEN; vac_t = millis(); }
  else if (vac == VAC_REL_OPEN && el >= 700) { digitalWrite(PIN_VALVE, LOW); vac = VAC_IDLE; }
}

// ---------- entradas con antirrebote ----------
struct Input {
  int pin; bool state; bool raw; bool pending; unsigned long t; unsigned long debounce; unsigned long glitches;
  void begin(int p, unsigned long db) {
    pin = p; debounce = db; pinMode(p, INPUT_PULLUP); raw = state = (digitalRead(p) == LOW); pending = false; glitches = 0; t = millis();
  }
  bool update() {                          // devuelve true si el estado estable ha cambiado (true = activo/detecta)
    bool r = digitalRead(pin) == LOW;
    if (r != raw) {
      raw = r; t = millis();
      if (pending && r == state) glitches++;   // volvio al estado anterior antes de debounce: pulso descartado
      pending = (r != state);
    }
    if (pending && millis() - t >= debounce) { state = r; pending = false; return true; }
    return false;
  }
};
Input irA, irB, button;

// ---------- barrera + semaforo ----------
enum BarState { B_CLOSED, B_OPENING, B_OPEN, B_CLOSING };
const char *BAR_NAMES[] = {"CLOSED", "OPENING", "OPEN", "CLOSING"};
BarState bar = B_CLOSED;
int cmd_angle = 0;                         // angulo ordenado actual
unsigned long step_t = 0, reach_t = 0;
char closer = 0;                           // 'A' o 'B': IR que cerrara la barrera; 0 = sin asignar (apertura manual)
bool closer_seen = false;                  // el IR de cierre ya ha visto el Alvik
unsigned long closer_t = 0;                // cuando el IR de cierre detecto el Alvik

// Alarma "ciclo sin pieza": los tres LEDs parpadean a la vez. La pide el PC con BLINK ON cuando la camara no ve pieza en M4
// y sigue hasta BLINK OFF (nuevo ciclo o fin del sistema), tambien mientras la barrera se mueve: la alarma tapa al semaforo.
// La barrera sigue funcionando igual y su luz se sigue anunciando (LIGHT R/Y/G) para el PC.
const unsigned long BLINK_MS = 400;
bool blink_on = false, blink_lit = false;
unsigned long blink_t = 0;

char light_shown = 0;
void light(char c) {
  if (!blink_on) { digitalWrite(PIN_RED, c == 'R'); digitalWrite(PIN_YELLOW, c == 'Y'); digitalWrite(PIN_GREEN, c == 'G'); }
  if (c != light_shown) { light_shown = c; Serial.print("LIGHT "); Serial.println(c); }
}

char light_now();
void blink_set(bool on) {
  if (on == blink_on) return;
  blink_on = on; blink_lit = false; blink_t = 0;
  if (on) Serial.println("LIGHT BLINK");
  else { Serial.println("LIGHT BLINK OFF"); light_shown = 0; light(light_now()); }   // vuelve la luz de la barrera
}
void blink_update() {
  if (!blink_on || millis() - blink_t < BLINK_MS) return;
  blink_t = millis(); blink_lit = !blink_lit;
  digitalWrite(PIN_RED, blink_lit); digitalWrite(PIN_YELLOW, blink_lit); digitalWrite(PIN_GREEN, blink_lit);
}

// Angulo que devuelve servo.read() tras servo.write(a). La libreria guarda microsegundos y read() los convierte de vuelta
// con division entera, asi que casi siempre devuelve uno menos (p. ej. write(85) -> read() = 84; solo 0, 45, 90, 135 y 180 son exactos).
// Comparar con este valor evita que la barrera se quede en OPENING para siempre al cambiar los angulos.
int read_of(int a) {
  long us = map(constrain(a, 0, 180), 0, 180, MIN_PULSE_WIDTH, MAX_PULSE_WIDTH);
  return map(us, MIN_PULSE_WIDTH, MAX_PULSE_WIDTH, 0, 180);
}
char light_now() { return bar == B_CLOSED ? 'R' : bar == B_OPEN ? 'G' : 'Y'; }

void start_opening(char by) {
  bar = B_OPENING; reach_t = 0; light('Y');
  closer = by == 'A' ? 'B' : by == 'B' ? 'A' : 0;
  closer_seen = false;
  Serial.print("BARRIER OPENING by="); Serial.println(by == 0 ? "CMD" : (by == 'A' ? "A" : "B"));
}
void start_closing(const char *by) {
  bar = B_CLOSING; reach_t = 0; light('Y');
  Serial.print("BARRIER CLOSING by="); Serial.println(by);
}

void barrier_update() {
  // 1) mover el servo hacia el objetivo, 1 grado cada STEP_MS
  int target = (bar == B_OPENING || bar == B_OPEN) ? OPEN_ANGLE : CLOSED_ANGLE;
  if (cmd_angle != target && millis() - step_t >= STEP_MS) {
    step_t = millis();
    cmd_angle += (target > cmd_angle) ? 1 : -1;
    barrier.write(cmd_angle);
  }
  // 2) fin de movimiento: angulo ordenado (servo.read) en el objetivo + SETTLE_MS
  if ((bar == B_OPENING || bar == B_CLOSING) && cmd_angle == target && barrier.read() == read_of(target)) {
    if (reach_t == 0) reach_t = millis();
    if (millis() - reach_t >= SETTLE_MS) {
      bar = (bar == B_OPENING) ? B_OPEN : B_CLOSED;
      light(light_now());
      Serial.print(bar == B_OPEN ? "BARRIER OPEN angle=" : "BARRIER CLOSED angle=");
      Serial.println(barrier.read());
    }
  }
  // 3) seguridad: cerrandose y algo delante del IR del lado de apertura (o de cualquiera si el cierre fue manual) -> reabrir
  bool opener_det = closer == 'A' ? irB.state : closer == 'B' ? irA.state : (irA.state || irB.state);
  if (bar == B_CLOSING && opener_det) {
    char keep = closer;
    start_opening(0);
    closer = keep; closer_seen = false;      // vuelve a esperar a que el IR de cierre vea pasar el Alvik
    Serial.println("BARRIER REOPEN obstaculo");
  }
  // 4) abriendose o abierta: el IR del otro lado detecta el Alvik -> CLOSE_DELAY_MS despues, cerrar
  if ((bar == B_OPENING || bar == B_OPEN) && closer) {
    bool det = (closer == 'A') ? irA.state : irB.state;
    if (det && !closer_seen) { closer_seen = true; closer_t = millis(); }
    if (bar == B_OPEN && closer_seen && millis() - closer_t >= CLOSE_DELAY_MS) start_closing(closer == 'A' ? "A" : "B");
  }
}

void on_ir(char which, bool det) {
  Serial.print("IR "); Serial.print(which); Serial.println(det ? " 1" : " 0");
  if (det && bar == B_CLOSED) start_opening(which);    // cerrada y llega el Alvik por este lado
}

// ---------- comunicacion ----------
String buf;

void status() {
  Serial.print("STATUS barrier="); Serial.print(BAR_NAMES[bar]);
  Serial.print(" angle="); Serial.print(barrier.read());
  Serial.print(" ira="); Serial.print(irA.state ? 1 : 0);
  Serial.print(" irb="); Serial.print(irB.state ? 1 : 0);
  Serial.print(" light="); Serial.print(light_now());
  Serial.print(" pump="); Serial.print(digitalRead(PIN_PUMP) == HIGH ? 1 : 0);
  Serial.print(" valve="); Serial.print(digitalRead(PIN_VALVE) == HIGH ? 1 : 0);
  Serial.print(" closer="); Serial.print(closer ? closer : '-');
  Serial.print(" glitch_a="); Serial.print(irA.glitches);
  Serial.print(" glitch_b="); Serial.print(irB.glitches);
  Serial.print(" blink="); Serial.print(blink_on ? 1 : 0);
  Serial.print(" loop_hz="); Serial.print(loop_hz);
  Serial.print(" loop_max_us="); Serial.println(loop_max_us);
}

void help() {
  Serial.println("Ordenes: p=pick r=release o=off (letras) | STATUS, BOPEN, BCLOSE, ANGLES <c> <a>, ZERO, BLINK ON/OFF, ? (lineas)");
  Serial.print("Angulos cerrada/abierta: "); Serial.print(CLOSED_ANGLE); Serial.print("/"); Serial.println(OPEN_ANGLE);
}

void handle_line(String line) {
  line.trim(); line.toUpperCase();
  if (line.length() == 0) return;
  if (line == "STATUS") status();
  else if (line == "BOPEN") { if (bar == B_CLOSED || bar == B_CLOSING) start_opening(0); else Serial.println("BARRIER ya abierta"); }
  else if (line == "BCLOSE") { if (bar == B_OPEN || bar == B_OPENING) start_closing("CMD"); else Serial.println("BARRIER ya cerrada"); }
  else if (line == "?") help();
  else if (line == "ZERO") { irA.glitches = irB.glitches = 0; Serial.println("ZERO OK"); }
  else if (line == "BLINK ON") blink_set(true);
  else if (line == "BLINK OFF") blink_set(false);
  else if (line.startsWith("ANGLES ")) {
    String rest = line.substring(7); rest.trim();
    int sp = rest.indexOf(' ');
    int c = sp > 0 ? rest.substring(0, sp).toInt() : -1;
    int a = sp > 0 ? rest.substring(sp + 1).toInt() : -1;
    if (bar != B_CLOSED) Serial.println("ERROR ANGLES solo con la barrera cerrada");
    else if (sp <= 0 || c < 0 || c > 180 || a < 0 || a > 180 || c == a) Serial.println("ERROR ANGLES uso: ANGLES <cerrada> <abierta> (0-180, distintos)");
    else {
      CLOSED_ANGLE = c; OPEN_ANGLE = a;
      bar = B_CLOSING; reach_t = 0;      // va despacio al nuevo angulo de cerrada y avisa con BARRIER CLOSED
      Serial.print("ANGLES OK cerrada="); Serial.print(c); Serial.print(" abierta="); Serial.println(a);
      light('Y');
    }
  }
  else { Serial.print("ERROR UNKNOWN "); Serial.println(line); }
}

void read_serial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (buf.length() == 0 && (c == 'p' || c == 'r' || c == 'o')) {   // vacio: letras sueltas, compatibles con vacuum_controller
      if (c == 'p') vac_pick(); else if (c == 'r') vac_release(); else vac_off();
    } else if (c == '?' && buf.length() == 0) help();
    else if (c == '\n' || c == '\r') { handle_line(buf); buf = ""; }
    else if (buf.length() < 40) buf += c;
  }
}

void setup() {
  pinMode(PIN_PUMP, OUTPUT);  digitalWrite(PIN_PUMP, LOW);
  pinMode(PIN_VALVE, OUTPUT); digitalWrite(PIN_VALVE, LOW);
  pinMode(PIN_RED, OUTPUT); pinMode(PIN_YELLOW, OUTPUT); pinMode(PIN_GREEN, OUTPUT);
  digitalWrite(PIN_RED, HIGH); digitalWrite(PIN_YELLOW, LOW); digitalWrite(PIN_GREEN, LOW);
  irA.begin(PIN_IR_A, IR_DEBOUNCE_MS);
  irB.begin(PIN_IR_B, IR_DEBOUNCE_MS);
  button.begin(PIN_BUTTON, BUTTON_DEBOUNCE_MS);
  cmd_angle = CLOSED_ANGLE;
  barrier.attach(PIN_SERVO);
  barrier.write(cmd_angle);
  Serial.begin(9600);
  Serial.println("READY line_controller (vacio + barrera + semaforo + pulsador). Ordenes: p r o | STATUS BOPEN BCLOSE ANGLES ZERO ?");
  light('R');
}

// Medida del bucle principal (para la documentacion): pasadas por segundo y la pasada mas lenta del ultimo segundo.
unsigned long loop_n = 0, loop_win_t = 0, loop_last_us = 0, loop_win_max_us = 0;
void loop_measure() {
  unsigned long now_us = micros();
  if (loop_last_us) { unsigned long dt = now_us - loop_last_us; if (dt > loop_win_max_us) loop_win_max_us = dt; }
  loop_last_us = now_us;
  loop_n++;
  if (millis() - loop_win_t >= 1000) {
    loop_hz = loop_n; loop_max_us = loop_win_max_us;
    loop_n = 0; loop_win_max_us = 0; loop_win_t = millis();
  }
}

void loop() {
  loop_measure();
  read_serial();
  vac_update();
  if (irA.update()) on_ir('A', irA.state);
  if (irB.update()) on_ir('B', irB.state);
  if (button.update() && button.state) Serial.println("BUTTON PIECE");
  barrier_update();
  blink_update();
}
