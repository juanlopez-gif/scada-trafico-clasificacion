/*
  Alvik AGV por WiFi (proyecto SCADA trafico y clasificacion).

  Control de bajo nivel en el robot: WiFi, sensores, ruedas, LEDs y maquina de estados.
  El PC (alvik/supervisor.py) manda UNA orden cada vez y espera a que el robot confirme que la ha terminado,
  igual que el esquema cmd/status del proyecto agv_alvik_microros, pero sobre TCP (sin ROS).

  Conexion: WiFi (arduino_secrets.h) -> servidor TCP en el puerto 5000, nombre mDNS "alvik.local".
  Mensajes de texto, una linea cada uno (terminada en \n).

  Ordenes (PC -> robot)                  Respuestas (robot -> PC)
    PING                                   PONG
    STATUS                                 STATUS state=... line=l,c,r hsv=h,s,v blue=0/1 batt=..% rpm=.. ... loop_hz=N loop_max_ms=N
    FOLLOW [cm] [n] seguir la linea        ACK FOLLOW  ...  [PASSED BLUE k]...  DETECTED BLUE  -> IDLE
                  (ignora el azul en los primeros [cm], por defecto BLUE_IGNORE_CM, para salir de la marca de salida;
                   cruza sin pararse las [n] primeras marcas azules, por defecto 0, avisando con
                   PASSED BLUE k hsv=h,s,v line=l,c,r dist=cm (lectura en la marca), y para en la siguiente avisando antes
                   con INFO parada hsv=.. line=.. dist=... Tras cruzar una marca vuelve a ignorar el azul BLUE_IGNORE_CM para no contarla dos veces)
    MOVE <cm>     avanzar/retroceder cm    ACK MOVE    ...  MOVE COMPLETE  -> IDLE
    TURN <grados> girar en el sitio (+izq) ACK TURN    ...  TURN COMPLETE  -> IDLE
    ROTATE_180                             ACK ROTATE_180 . ROTATE_180 COMPLETE -> IDLE
    SPEED <rpm>   velocidad de FOLLOW      SPEED <rpm>
    STOP                                   STOPPED CMD -> IDLE
  Mensajes espontaneos: READY ip=..., HB state=... batt=...% (cada 1 s), STOPPED <motivo>, ERROR <texto>, IDLE.
  Motivos de parada: CMD, LINE_LOST, LIFTED, TIMEOUT, NO_LINK.

  SEGURIDAD (la cinta negra es la carretera y no se puede salir de ella):
    - No se mueve hasta recibir una orden.
    - FOLLOW y MOVE hacia delante frenan al instante si los 3 sensores de linea dejan de ver negro (LINE_LOST).
      FOLLOW no arranca fuera de la cinta.
    - Si lo levantan: LIFTED. Tiempo maximo por orden: TIMEOUT.
    - Si la orden vino por WiFi y el PC deja de hablar mas de LINK_TIMEOUT_MS (el supervisor manda PING cada 1 s)
      o se cae la conexion: NO_LINK.
  Por USB (115200) acepta las mismas ordenes en lineas y las letras sueltas g (FOLLOW), s (STOP), r (STATUS).
  Umbrales medidos en la mesa el 2026-11-28 (ver docs/BITACORA.md).
*/
#include <WiFi.h>
#include <ESPmDNS.h>
#include "Arduino_Alvik.h"
#include "arduino_secrets.h"   // SECRET_SSID, SECRET_PASS (no se sube a GitHub)

Arduino_Alvik alvik;
WiFiServer server(5000);
WiFiClient client;

// ---- parametros ----
const int   LINE_MIN = 300;              // suma de los 3 sensores: blanco ~146, negro ~1990
// v4 (2026-11-28): margen ampliado tras 10 vueltas: azul medido H 206-240, S >= 0.82, V 0.04-0.10 (V justo en el umbral
// antiguo 0.04 en 11/60 llegadas). Negro: V = 0.00, blanco: S ~0.11.
const float BLUE_H_MIN = 195.0, BLUE_H_MAX = 265.0, BLUE_S_MIN = 0.5, BLUE_V_MIN = 0.02;
const int   BLUE_CONFIRM = 2;
float       BASE_RPM = 25.0;               // v2: 15 -> 25 RPM (pedido por el usuario)
const float KP_PER_RPM = 1.33;             // ganancia proporcional a la velocidad (20 a 15 RPM funciono bien)
const float BLUE_IGNORE_CM = 3.0;          // distancia en la que FOLLOW ignora el azul al arrancar
// v3: las marcas azules (2-3 cm) reflejan el IR de los sensores de linea como si fueran blanco (suma ~199) y los
// sensores de linea las pisan ANTES que el sensor de color. Si la linea desaparece de golpe yendo centrado, se cruza
// la marca recto y despacio como maximo COAST_MAX_CM buscando el azul; si iba desviado (|e| > COAST_MAX_E) es una
// salida de verdad y frena al instante.
const float COAST_MAX_CM = 4.0, COAST_MAX_E = 0.5, COAST_RPM = 15.0;
const unsigned long FOLLOW_TIMEOUT_MS = 60000, MOTION_TIMEOUT_MS = 15000;
const unsigned long LINK_TIMEOUT_MS = 3000, LOOP_MS = 20, HB_MS = 1000;

enum State { IDLE, FOLLOW, MOVE, TURN };
const char *STATE_NAMES[] = {"IDLE", "FOLLOW", "MOVE", "TURN"};
State state = IDLE;
String motion_name;             // "TURN" / "ROTATE_180" / "MOVE"
bool motion_forward = false;    // MOVE hacia delante: vigilar la linea
bool from_wifi = false;         // la orden en curso vino por WiFi (vigilar el enlace)
unsigned long t_start = 0, min_motion_ms = 0, last_rx = 0, last_hb = 0;
int blue_count = 0;
float follow_ignore_cm = BLUE_IGNORE_CM;   // FOLLOW en curso: ignorar azul hasta recorrer esto
float ignore_from_cm = 0;                  // ... contado desde aqui (0 al arrancar; posicion de la ultima marca cruzada)
int pass_left = 0, passed = 0;             // marcas que quedan por cruzar sin parar / marcas ya cruzadas
float start_wl = 0, start_wr = 0;          // posicion de las ruedas al empezar FOLLOW (grados)
bool coasting = false; float coast_start_cm = 0, last_e = 0;
bool wifi_up = false;
String serial_buf, net_buf;

// ---------- utilidades ----------
void send(const String &msg) {
  Serial.println(msg);
  if (client && client.connected()) client.print(msg + "\n");
}

void leds(bool r, bool g, bool b) {
  alvik.left_led.set_color(r, g, b);
  alvik.right_led.set_color(r, g, b);
}

bool is_blue_now(float *ph = nullptr, float *ps = nullptr, float *pv = nullptr) {
  float h, s, v;
  alvik.get_color(h, s, v, HSV);
  if (ph) { *ph = h; *ps = s; *pv = v; }
  return h >= BLUE_H_MIN && h <= BLUE_H_MAX && s >= BLUE_S_MIN && v >= BLUE_V_MIN;
}

int line_sum(int *pl = nullptr, int *pc = nullptr, int *pr = nullptr) {
  int l, c, r;
  alvik.get_line_sensors(l, c, r);
  if (pl) { *pl = l; *pc = c; *pr = r; }
  return l + c + r;
}

float travelled_cm() {                     // distancia recorrida desde que empezo FOLLOW (media de las dos ruedas)
  float wl, wr;
  alvik.get_wheels_position(wl, wr, DEG);
  float deg = ((wl - start_wl) + (wr - start_wr)) / 2.0;
  return fabs(deg) / 360.0 * PI * WHEEL_DIAMETER_MM / 10.0;
}

// Lectura en una marca (al confirmar el azul): " hsv=h,s,v line=l,c,r dist=cm" (dist = cm desde el inicio del FOLLOW)
String mark_reading(float h, float s, float v) {
  int l, c, r;
  line_sum(&l, &c, &r);
  char buf[96];
  snprintf(buf, sizeof(buf), " hsv=%.1f,%.2f,%.2f line=%d,%d,%d dist=%.1f", h, s, v, l, c, r, travelled_cm());
  return String(buf);
}

float centroid(int l, int c, int r) {
  float w = l + c + r;
  if (w <= 0) return 0.0;
  return -((l + 2.0 * c + 3.0 * r) / w) + 2.0;   // como el ejemplo oficial line_follower
}

void send_status();
unsigned long loop_hz = 0, loop_max_ms = 0;   // medida del bucle de control (STATUS loop_hz= loop_max_ms=)

void go_idle() {
  state = IDLE;
  leds(0, wifi_up, !wifi_up);
  send("IDLE");
}

void stop_robot(const char *why) {
  alvik.brake();
  bool was_moving = state != IDLE;
  state = IDLE;
  blue_count = 0;
  leds(1, 0, 0);
  if (strcmp(why, "CMD") != 0) send_status();   // lectura de sensores en el momento de la parada (diagnostico)
  send(String("STOPPED ") + why);
  if (was_moving || strcmp(why, "CMD") == 0) send("IDLE");
}

void send_status() {
  int l, c, r; float h, s, v;
  line_sum(&l, &c, &r);
  bool blue = is_blue_now(&h, &s, &v);
  char buf[260];
  snprintf(buf, sizeof(buf), "STATUS state=%s line=%d,%d,%d hsv=%.1f,%.2f,%.2f blue=%d batt=%d%% rpm=%.0f ignore_cm=%.1f blue_v_min=%.2f wifi=%s loop_hz=%lu loop_max_ms=%lu",
           STATE_NAMES[state], l, c, r, h, s, v, blue ? 1 : 0, alvik.get_battery_charge(), BASE_RPM, BLUE_IGNORE_CM, BLUE_V_MIN,
           wifi_up ? WiFi.localIP().toString().c_str() : "no", loop_hz, loop_max_ms);
  send(buf);
}

// ---------- ordenes ----------
void start_motion(State st, const String &name, unsigned long min_ms, bool forward) {
  state = st; motion_name = name; t_start = millis(); min_motion_ms = min_ms; motion_forward = forward;
  leds(0, 1, 0);
  send("ACK " + name);
}

void handle_line(String line, bool wifi) {
  line.trim();
  if (line.length() == 0) return;
  if (wifi) last_rx = millis();
  String up = line; up.toUpperCase();
  int sp = up.indexOf(' ');
  String cmd = sp < 0 ? up : up.substring(0, sp);
  String arg = sp < 0 ? "" : up.substring(sp + 1);

  if (cmd == "PING") { send("PONG"); return; }
  if (cmd == "STATUS") { send_status(); return; }
  if (cmd == "STOP") { stop_robot("CMD"); return; }
  if (cmd == "SPEED") {
    float v = arg.toFloat();
    if (v < 5 || v > 40) { send("ERROR SPEED fuera de 5..40"); return; }
    BASE_RPM = v; send("SPEED " + String(BASE_RPM, 0)); return;
  }
  bool motion = cmd == "FOLLOW" || cmd == "MOVE" || cmd == "TURN" || cmd == "ROTATE_180";
  if (!motion) { send("ERROR UNKNOWN " + cmd); return; }
  if (state != IDLE) { send("ERROR BUSY " + String(STATE_NAMES[state])); return; }
  from_wifi = wifi;

  if (cmd == "FOLLOW") {
    int s = line_sum();
    if (s < LINE_MIN && !is_blue_now()) { send("ERROR NO_LINE suma=" + String(s)); return; }  // encima de una marca si arranca
    coasting = false; last_e = 0;
    arg.trim();
    int sp2 = arg.indexOf(' ');
    String a1 = sp2 < 0 ? arg : arg.substring(0, sp2);
    String a2 = sp2 < 0 ? "" : arg.substring(sp2 + 1);
    a2.trim();
    follow_ignore_cm = a1.length() ? a1.toFloat() : BLUE_IGNORE_CM;
    if (follow_ignore_cm < 0 || follow_ignore_cm > 20) { send("ERROR FOLLOW ignore_cm fuera de 0..20"); return; }
    pass_left = a2.length() ? a2.toInt() : 0;
    if (pass_left < 0 || pass_left > 5) { send("ERROR FOLLOW marcas a cruzar fuera de 0..5"); return; }
    passed = 0; ignore_from_cm = 0;
    alvik.get_wheels_position(start_wl, start_wr, DEG);
    blue_count = 0;
    start_motion(FOLLOW, "FOLLOW", 0, true);
  } else if (cmd == "MOVE") {
    float cm = arg.toFloat();
    if (cm == 0 || fabs(cm) > 50) { send("ERROR MOVE fuera de -50..50 cm"); return; }
    if (cm > 0 && line_sum() < LINE_MIN) { send("ERROR NO_LINE"); return; }
    alvik.move(cm, CM, false);
    start_motion(MOVE, "MOVE", (unsigned long)(fabs(cm) * 10.0 / MOTOR_CONTROL_MM_S * 1000.0), cm > 0);
  } else {
    float deg = cmd == "ROTATE_180" ? 180.0 : arg.toFloat();
    if (deg == 0 || fabs(deg) > 360) { send("ERROR TURN fuera de -360..360"); return; }
    alvik.rotate(deg, DEG, false);
    start_motion(TURN, cmd, (unsigned long)(fabs(deg) / MOTOR_CONTROL_DEG_S * 1000.0), false);
  }
}

// ---------- entradas ----------
void read_serial() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') { handle_line(serial_buf, false); serial_buf = ""; }
    else if (serial_buf.length() == 0 && (ch == 'g' || ch == 's' || ch == 'r')) {
      handle_line(ch == 'g' ? "FOLLOW" : ch == 's' ? "STOP" : "STATUS", false);
    } else if (serial_buf.length() < 80) serial_buf += ch;
  }
}

void service_wifi() {
  bool up = WiFi.status() == WL_CONNECTED;
  if (up && !wifi_up) {
    wifi_up = true;
    MDNS.begin("alvik");
    server.begin();
    server.setNoDelay(true);
    if (state == IDLE) leds(0, 1, 0);
    Serial.println("WIFI OK ip=" + WiFi.localIP().toString() + " puerto=5000 (alvik.local)");
  } else if (!up && wifi_up) {
    wifi_up = false;
    Serial.println("WIFI CAIDA");
    if (state != IDLE && from_wifi) stop_robot("NO_LINK");
    if (state == IDLE) leds(0, 0, 1);
  }
  if (!wifi_up) return;

  if (server.hasClient()) {
    WiFiClient incoming = server.available();
    if (client && client.connected()) {           // un solo supervisor: se queda el nuevo
      if (state != IDLE && from_wifi) stop_robot("NO_LINK");
      client.stop();
    }
    client = incoming;
    client.setNoDelay(true);
    last_rx = millis();
    net_buf = "";
    send("READY ip=" + WiFi.localIP().toString() + " state=" + STATE_NAMES[state]);
  }
  if (client && !client.connected()) {
    client.stop();
    if (state != IDLE && from_wifi) stop_robot("NO_LINK");
  }
  while (client && client.available()) {
    char ch = (char)client.read();
    if (ch == '\n') { handle_line(net_buf, true); net_buf = ""; }
    else if (ch != '\r' && net_buf.length() < 80) net_buf += ch;
  }
}

// ---------- control ----------
void control() {
  if (state == IDLE) return;
  unsigned long el = millis() - t_start;
  if (alvik.get_lifted()) { stop_robot("LIFTED"); return; }
  if (from_wifi && millis() - last_rx > LINK_TIMEOUT_MS) { stop_robot("NO_LINK"); return; }

  if (state == FOLLOW) {
    if (el > FOLLOW_TIMEOUT_MS) { stop_robot("TIMEOUT"); return; }
    float bh, bs, bv;
    bool blue = is_blue_now(&bh, &bs, &bv);
    if (travelled_cm() - ignore_from_cm < follow_ignore_cm) {  // salir de la marca de salida (o de la cruzada) sin contarla
      blue_count = 0;
    } else if (blue) {
      if (++blue_count >= BLUE_CONFIRM && pass_left > 0) {   // marca intermedia: cruzarla sin parar
        pass_left--; passed++; blue_count = 0;
        ignore_from_cm = travelled_cm(); follow_ignore_cm = BLUE_IGNORE_CM;
        send("PASSED BLUE " + String(passed) + mark_reading(bh, bs, bv));   // telemetria de la marca cruzada
      } else if (blue_count >= BLUE_CONFIRM) {
        alvik.brake();
        if (coasting) send("INFO marca cruzada recto " + String(travelled_cm() - coast_start_cm, 1) + " cm hasta ver azul");
        send("INFO parada" + mark_reading(bh, bs, bv));                     // telemetria en el momento de detectar
        send("DETECTED BLUE");
        coasting = false;
        go_idle();
        return;
      }
    } else {
      blue_count = 0;
    }
    int l, c, r;
    float dist = travelled_cm();
    if (line_sum(&l, &c, &r) >= LINE_MIN) {  // ve la cinta: seguidor proporcional
      if (coasting) send("INFO linea recuperada tras " + String(dist - coast_start_cm, 1) + " cm recto");
      coasting = false;
      last_e = centroid(l, c, r);
      float u = KP_PER_RPM * BASE_RPM * last_e;
      alvik.set_wheels_speed(BASE_RPM - u, BASE_RPM + u);
      return;
    }
    // no ve la cinta: posible marca azul bajo los sensores de linea
    if (!coasting) {
      if (fabs(last_e) > COAST_MAX_E) { stop_robot("LINE_LOST"); return; }   // iba desviado: salida real
      coasting = true;
      coast_start_cm = dist;
    }
    if (dist - coast_start_cm > COAST_MAX_CM) { stop_robot("LINE_LOST"); return; }
    alvik.set_wheels_speed(COAST_RPM, COAST_RPM);   // recto y despacio sobre la marca
    return;
  }

  // MOVE / TURN (movimientos con objetivo de la placa del Alvik)
  if (el > MOTION_TIMEOUT_MS) { stop_robot("TIMEOUT"); return; }
  if (state == MOVE && motion_forward && line_sum() < LINE_MIN) { stop_robot("LINE_LOST"); return; }
  if (el >= min_motion_ms && alvik.is_target_reached()) {
    send(motion_name + " COMPLETE");
    go_idle();
  }
}

void setup() {
  Serial.begin(115200);
  unsigned long t0 = millis();
  while (!Serial && millis() - t0 < 2000) delay(10);
  alvik.begin();
  alvik.brake();
  leds(0, 0, 1);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("alvik");
  WiFi.begin(SECRET_SSID, SECRET_PASS);
  Serial.println(String("ALVIK AGV WiFi listo. Conectando a ") + SECRET_SSID + " ... (no se mueve hasta recibir una orden)");
}

// Pasadas del bucle por segundo y la pasada mas lenta del ultimo segundo (incluye el delay(LOOP_MS)).
unsigned long loop_n = 0, loop_win_t = 0, loop_last_ms = 0, loop_win_max = 0;
void loop_measure() {
  unsigned long now = millis();
  if (loop_last_ms && now - loop_last_ms > loop_win_max) loop_win_max = now - loop_last_ms;
  loop_last_ms = now;
  loop_n++;
  if (now - loop_win_t >= 1000) { loop_hz = loop_n; loop_max_ms = loop_win_max; loop_n = 0; loop_win_max = 0; loop_win_t = now; }
}

void loop() {
  loop_measure();
  read_serial();
  service_wifi();
  control();
  if (millis() - last_hb > HB_MS) {
    last_hb = millis();
    if (client && client.connected())
      client.print(String("HB state=") + STATE_NAMES[state] + " batt=" + alvik.get_battery_charge() + "%\n");
  }
  delay(LOOP_MS);
}
