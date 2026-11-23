const int pumpPin  = 9;
const int valvePin = 10;

void setup() {
  pinMode(pumpPin,  OUTPUT);
  pinMode(valvePin, OUTPUT);

  digitalWrite(pumpPin,  LOW);
  digitalWrite(valvePin, LOW);

  Serial.begin(9600);
  Serial.println("Vacuum controller ready. Commands: p=pick  r=release  o=off");
}

void loop() {
  if (Serial.available() > 0) {
    char c = Serial.read();
    if      (c == 'p') pick();
    else if (c == 'r') releasePart();
    else if (c == 'o') off();
  }
}

void pick() {
  Serial.println("PICK");
  digitalWrite(valvePin, LOW);   // valve closed
  delay(100);
  digitalWrite(pumpPin, HIGH);   // pump ON
}

void releasePart() {
  Serial.println("RELEASE");
  digitalWrite(pumpPin, LOW);    // pump OFF
  delay(100);
  digitalWrite(valvePin, HIGH);  // open valve
  delay(700);                    // break vacuum
  digitalWrite(valvePin, LOW);   // close valve
}

void off() {
  Serial.println("OFF");
  digitalWrite(pumpPin,  LOW);
  digitalWrite(valvePin, LOW);
}
