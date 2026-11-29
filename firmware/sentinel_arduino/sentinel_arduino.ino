// SENTINEL protocol v1 firmware for Uno/Nano and classic ESP32 DevKit boards.
// Reported pan/tilt are commanded positions; ordinary hobby servos provide no feedback.
#if defined(ARDUINO_ARCH_ESP32)
#include <ESP32Servo.h>
const uint8_t PAN_PIN = 18, TILT_PIN = 19, BUZZER_PIN = 25, LED_PIN = 2;
#else
#include <Servo.h>
const uint8_t PAN_PIN = 9, TILT_PIN = 10, BUZZER_PIN = 6, LED_PIN = 13;
#endif
#include <Wire.h>
#include <math.h>

Servo pan;
Servo tilt;
const uint8_t COMPASS_ADDRESS = 0x1E;
unsigned long lastHeartbeat = 0;
unsigned long buzzerUntil = 0;
int panPosition = 90;
int tiltPosition = 90;
bool compassPresent = false;
String line;

uint32_t crc32(const String &s) {
  uint32_t c = 0xFFFFFFFF;
  for (unsigned int i = 0; i < s.length(); i++) {
    c ^= (uint8_t)s[i];
    for (uint8_t j = 0; j < 8; j++) c = (c & 1) ? (c >> 1) ^ 0xEDB88320 : (c >> 1);
  }
  return c ^ 0xFFFFFFFF;
}

bool isInteger(const String &s) {
  if (!s.length()) return false;
  unsigned int i = (s[0] == '-' || s[0] == '+') ? 1 : 0;
  if (i == s.length()) return false;
  for (; i < s.length(); i++) if (!isDigit(s[i])) return false;
  return true;
}

void writeCompassRegister(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(COMPASS_ADDRESS);
  Wire.write(reg);
  Wire.write(value);
  Wire.endTransmission();
}

bool readCompassHeading(float &heading) {
  if (!compassPresent) return false;
  Wire.beginTransmission(COMPASS_ADDRESS);
  Wire.write(0x03);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(COMPASS_ADDRESS, (uint8_t)6) != 6) {
    compassPresent = false;
    return false;
  }
  int16_t x = ((int16_t)Wire.read() << 8) | Wire.read();
  int16_t z = ((int16_t)Wire.read() << 8) | Wire.read();
  int16_t y = ((int16_t)Wire.read() << 8) | Wire.read();
  (void)z;
  heading = atan2((float)y, (float)x) * 180.0f / PI;
  if (heading < 0) heading += 360.0f;
  return true;
}

void sendReply(const String &body) {
  char checksum[9];
  sprintf(checksum, "%08lX", (unsigned long)crc32(body));
  Serial.print("!");
  Serial.print(body);
  Serial.print(",");
  Serial.println(checksum);
}

void sendStatus(int sequence) {
  float heading = 0.0f;
  bool hasHeading = readCompassHeading(heading);
  String headingText = hasHeading ? String(heading, 1) : "NA";
  String sensorStatus = hasHeading ? "OK" : "NO_COMPASS";
  String body = "1," + String(sequence) + ",STATUS," + String(panPosition) + "," +
                String(tiltPosition) + "," + headingText + "," + sensorStatus;
  sendReply(body);
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  pan.attach(PAN_PIN);
  tilt.attach(TILT_PIN);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  pan.write(panPosition);
  tilt.write(tiltPosition);

  Wire.beginTransmission(COMPASS_ADDRESS);
  compassPresent = Wire.endTransmission() == 0;
  if (compassPresent) {
    writeCompassRegister(0x00, 0x70);  // 8 samples, 15 Hz, normal measurement.
    writeCompassRegister(0x01, 0x20);  // +/-1.3 gauss range.
    writeCompassRegister(0x02, 0x00);  // Continuous conversion.
  }
  lastHeartbeat = millis();
}

void handle(String s) {
  if (!s.startsWith("$1,")) return;
  int a = s.indexOf(',', 3), b = s.lastIndexOf(',');
  if (a < 0 || b <= a) return;
  String body = s.substring(1, b);
  uint32_t supplied = strtoul(s.substring(b + 1).c_str(), NULL, 16);
  if (crc32(body) != supplied) return;
  String seqText = s.substring(3, a);
  if (!isInteger(seqText)) return;
  int seq = seqText.toInt();
  String cmd = s.substring(a + 1, b);
  bool accepted = false;
  if (cmd == "HB") {
    lastHeartbeat = millis();
    accepted = true;
  } else if (cmd == "STATUS") {
    sendStatus(seq);
    return;
  } else if (cmd == "BUZZER,1") {
    digitalWrite(BUZZER_PIN, HIGH);
    buzzerUntil = millis() + 350;
    accepted = true;
  } else if (cmd == "BUZZER,0") {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerUntil = 0;
    accepted = true;
  } else if (cmd == "STOP") {
    panPosition = 90;
    tiltPosition = 90;
    pan.write(panPosition);
    tilt.write(tiltPosition);
    digitalWrite(BUZZER_PIN, LOW);
    buzzerUntil = 0;
    accepted = true;
  } else if (cmd.startsWith("PAN,")) {
    int split = cmd.indexOf(",TILT,");
    if (split > 4) {
      String panText = cmd.substring(4, split), tiltText = cmd.substring(split + 6);
      if (isInteger(panText) && isInteger(tiltText)) {
        panPosition = constrain(panText.toInt(), 10, 170);
        tiltPosition = constrain(tiltText.toInt(), 10, 170);
        pan.write(panPosition);
        tilt.write(tiltPosition);
        accepted = true;
      }
    }
  }
  String replyBody = "1," + String(seq) + "," + (accepted ? "OK" : "ERR");
  sendReply(replyBody);
  if (accepted) digitalWrite(LED_PIN, HIGH);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      handle(line);
      line = "";
    } else if (line.length() < 100) {
      line += c;
    }
  }
  if (buzzerUntil && (long)(millis() - buzzerUntil) >= 0) {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerUntil = 0;
  }
  if (millis() - lastHeartbeat > 2000) {
    panPosition = 90;
    tiltPosition = 90;
    pan.write(panPosition);
    tilt.write(tiltPosition);
    digitalWrite(BUZZER_PIN, LOW);
    digitalWrite(LED_PIN, LOW);
  }
}
