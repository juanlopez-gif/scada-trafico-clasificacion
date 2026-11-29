/*
  Alvik: sigue la cinta negra y se para sobre la marca azul. Se controla por USB (115200 baudios).

  Ordenes (una letra, con o sin salto de linea):
    g   avanzar siguiendo la linea; se para solo al ver AZUL, al perder la linea o al pasar MAX_RUN_MS
    s   parar ya
    r   una lectura: sensores de linea (izq, centro, der), color (RGB crudo, HSV y etiqueta)
    m   lecturas continuas cada 200 ms (sin mover) hasta recibir s
    +/- subir/bajar la velocidad base (RPM)
    ?   ayuda y parametros
  Seguridad (la cinta negra es la carretera y no se puede salir de ella):
    - Al arrancar NO se mueve: solo con la orden g.
    - Si los tres sensores de linea dejan de ver negro (suma < LINE_MIN), frena al instante: LINEA_PERDIDA.
    - Si se levanta el robot, frena: LEVANTADO.
    - Tiempo maximo de marcha MAX_RUN_MS.
  Los umbrales (LINE_MIN, BLUE_*) se fijan con las medidas reales de la mesa (orden r / m).
  Proyecto SCADA trafico y clasificacion. Libreria Arduino_Alvik 1.1.1.
*/
#include "Arduino_Alvik.h"

Arduino_Alvik alvik;

// ---- parametros (ajustar con las medidas de la mesa) ----
int   LINE_MIN     = 300;     // suma minima de los 3 sensores de linea para considerar que ve negro (PROVISIONAL)
int   BLUE_CONFIRM = 2;       // lecturas seguidas de azul para parar
float BASE_RPM     = 15.0;    // velocidad base (baja)
float KP           = 20.0;    // ganancia del seguidor (error del centroide en -1..1)
const unsigned long MAX_RUN_MS = 60000;
const unsigned long LOOP_MS    = 20;

enum Mode { IDLE, RUN, MONITOR };
Mode mode = IDLE;
unsigned long run_start = 0;
int blue_count = 0;

float centroid(int l, int c, int r) {
  float w = l + c + r;
  if (w <= 0) return 0.0;
  return -((l + 2.0 * c + 3.0 * r) / w) + 2.0;   // -1 (linea a la derecha) .. +1 (a la izquierda), como el ejemplo oficial
}

void leds(bool r, bool g, bool b) {
  alvik.left_led.set_color(r, g, b);
  alvik.right_led.set_color(r, g, b);
}

void stop_robot(const char *why) {
  alvik.brake();
  mode = IDLE;
  blue_count = 0;
  leds(1, 0, 0);
  Serial.print("PARADO ");
  Serial.println(why);
}

// Azul por HSV, no por la etiqueta de la libreria: la cinta azul es oscura (V = 0.09) y la libreria llama
// "black" a todo lo que tenga V < 0.10. Medidas en la mesa (2026-11-28):
//   azul  H 235.6  S 1.00  V 0.09     negro H 0  S 0.00  V 0.00     blanco H ~33  S 0.11  V 1.00
float BLUE_H_MIN = 200.0, BLUE_H_MAX = 260.0, BLUE_S_MIN = 0.5, BLUE_V_MIN = 0.04;

bool is_blue_hsv(float h, float s, float v) {
  return h >= BLUE_H_MIN && h <= BLUE_H_MAX && s >= BLUE_S_MIN && v >= BLUE_V_MIN;
}

bool is_blue_now() {
  float h, s, v;
  alvik.get_color(h, s, v, HSV);
  return is_blue_hsv(h, s, v);
}

void print_reading() {
  int l, c, r, cr, cg, cb;
  float h, s, v;
  alvik.get_line_sensors(l, c, r);
  alvik.get_color_raw(cr, cg, cb);
  alvik.get_color(h, s, v, HSV);
  String label = alvik.get_color_label();
  Serial.printf("LINEA %d %d %d (suma %d) | RGB %d %d %d | HSV %.1f %.2f %.2f | %s | azul=%s\n",
                l, c, r, l + c + r, cr, cg, cb, h, s, v, label.c_str(), is_blue_hsv(h, s, v) ? "SI" : "no");
}

void help() {
  Serial.println("Ordenes: g=avanzar  s=parar  r=lectura  m=lecturas continuas  +/-=velocidad  ?=ayuda");
  Serial.printf("v2 LINE_MIN=%d BLUE_CONFIRM=%d BASE_RPM=%.1f KP=%.1f MAX_RUN_MS=%lu AZUL H%.0f-%.0f S>=%.2f V>=%.2f\n",
                LINE_MIN, BLUE_CONFIRM, BASE_RPM, KP, MAX_RUN_MS, BLUE_H_MIN, BLUE_H_MAX, BLUE_S_MIN, BLUE_V_MIN);
}

void handle(char k) {
  switch (k) {
    case 'g': {
      int l, c, r;
      alvik.get_line_sensors(l, c, r);
      if (l + c + r < LINE_MIN) {          // no arranca fuera de la cinta
        Serial.printf("NO ARRANCO: no veo la linea (suma %d < %d)\n", l + c + r, LINE_MIN);
        return;
      }
      mode = RUN; run_start = millis(); blue_count = 0;
      leds(0, 1, 0);
      Serial.println("AVANZANDO");
      break;
    }
    case 's': if (mode == RUN) stop_robot("ORDEN"); else { mode = IDLE; alvik.brake(); Serial.println("PARADO ORDEN"); } break;
    case 'r': print_reading(); break;
    case 'm': if (mode != RUN) { mode = MONITOR; Serial.println("MONITOR (s para salir)"); } break;
    case '+': BASE_RPM = min(BASE_RPM + 5.0f, 40.0f); Serial.printf("BASE_RPM=%.1f\n", BASE_RPM); break;
    case '-': BASE_RPM = max(BASE_RPM - 5.0f, 5.0f);  Serial.printf("BASE_RPM=%.1f\n", BASE_RPM); break;
    case '?': help(); break;
    default: break;                         // ignora saltos de linea y otros caracteres
  }
}

void setup() {
  Serial.begin(115200);
  unsigned long t0 = millis();
  while (!Serial && millis() - t0 < 3000) delay(10);
  alvik.begin();
  alvik.brake();
  leds(0, 0, 1);
  Serial.println("ALVIK LISTO (alvik_line_stop). No se mueve hasta recibir g.");
  help();
}

void loop() {
  while (Serial.available()) handle((char)Serial.read());

  if (mode == RUN) {
    if (alvik.get_lifted()) { stop_robot("LEVANTADO"); return; }
    if (millis() - run_start > MAX_RUN_MS) { stop_robot("TIEMPO_MAXIMO"); return; }

    // 1) azul: se comprueba primero (la marca azul puede no verse como negro en los sensores de linea)
    if (is_blue_now()) {
      if (++blue_count >= BLUE_CONFIRM) { stop_robot("AZUL"); print_reading(); return; }
    } else {
      blue_count = 0;
    }

    // 2) linea: si ninguno ve negro, frena al instante (no salir de la carretera)
    int l, c, r;
    alvik.get_line_sensors(l, c, r);
    if (l + c + r < LINE_MIN) {
      stop_robot("LINEA_PERDIDA");
      print_reading();
      return;
    }

    // 3) seguidor proporcional
    float u = KP * centroid(l, c, r);
    alvik.set_wheels_speed(BASE_RPM - u, BASE_RPM + u);
  } else if (mode == MONITOR) {
    static unsigned long last = 0;
    if (millis() - last > 200) { print_reading(); last = millis(); }
  }
  delay(LOOP_MS);
}
