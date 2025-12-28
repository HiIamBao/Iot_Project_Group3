/*
  ESP32 Smart Home Controller - ThingsBoard Edition
  
  Architecture:
  - ESP32 reads sensor data (DHT22, PIR, MQ-2 Smoke, KY-026 Flame)
  - Controls actuators (Light, Buzzer, Servo)
  - Connects to WiFi and publishes ALL data to ThingsBoard Cloud via MQTT
  - Receives RPC commands from ThingsBoard for device control
  - Web UI (React) controls devices via FastAPI backend -> ThingsBoard REST API -> MQTT -> ESP32

  Wiring:
    DHT22 VCC  -> ESP32 3V3
    DHT22 GND  -> ESP32 GND
    DHT22 DATA -> ESP32 GPIO 4
    PIR OUT    -> ESP32 GPIO 13
    MQ-2 AO    -> ESP32 GPIO 34
    KY-026 DO  -> ESP32 GPIO 35
    Light      -> ESP32 GPIO 2
    Buzzer     -> ESP32 GPIO 32
    Servo      -> ESP32 GPIO 22
*/

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClient.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <ESP32Servo.h>

// ========== WiFi Configuration (CHANGE THESE!) ==========
const char* WIFI_SSID = "Tuyen Bao Tung";        // Replace with your WiFi name
const char* WIFI_PASSWORD = "@tuyenbaotung123"; // Replace with your WiFi password

// ========== ThingsBoard Configuration ==========
const char* TB_SERVER = "thingsboard.cloud";  // ThingsBoard Cloud server
const int TB_PORT = 1883;  // MQTT port
const char* TB_ACCESS_TOKEN = "ui57ebjihwwadxzc8q25";  // Get this from ThingsBoard device page

// ThingsBoard MQTT Topics (fixed by TB protocol)
const char* TB_TELEMETRY_TOPIC = "v1/devices/me/telemetry";
const char* TB_ATTRIBUTES_TOPIC = "v1/devices/me/attributes";
const char* TB_RPC_REQUEST_TOPIC = "v1/devices/me/rpc/request/+";
const char* TB_RPC_RESPONSE_TOPIC = "v1/devices/me/rpc/response/";

// ========== Sensor Configuration ==========
constexpr uint8_t DHT_PIN = 4;
#define DHTTYPE DHT22
constexpr uint32_t TELEMETRY_INTERVAL_MS = 10000; // Send telemetry every 10 seconds
constexpr uint32_t MQTT_RECONNECT_INTERVAL_MS = 5000; // Retry MQTT connection every 5 seconds

// ========== PIR Motion Sensor Configuration ==========
constexpr uint8_t PIR_PIN = 13;
constexpr uint32_t MOTION_DEBOUNCE_MS = 2000;  // 2 seconds debounce
constexpr uint32_t MOTION_TIMEOUT_MS = 10000;  // 10 seconds timeout to reset to NO_MOTION

// ========== Servo Configuration ==========
constexpr uint8_t SERVO_PIN = 22;
constexpr int SERVO_MIN_PULSE = 500;
constexpr int SERVO_MAX_PULSE = 2400;
constexpr int SERVO_DEFAULT_ANGLE = 90;

// ========== Light Bulb Configuration ==========
constexpr uint8_t LIGHT_PIN = 2;

// ========== Buzzer Configuration ==========
constexpr uint8_t BUZZER_PIN = 32;

// ========== MQ-2 Smoke Sensor Configuration ==========
constexpr uint8_t SMOKE_SENSOR_PIN = 34;
constexpr int SMOKE_THRESHOLD_WARNING = 300;
constexpr int SMOKE_THRESHOLD_DANGER = 500;
constexpr int SMOKE_THRESHOLD_CRITICAL = 700;
constexpr uint32_t SMOKE_READ_INTERVAL_MS = 2000;

// ========== Flame Sensor Configuration (KY-026 DO mode) ==========
constexpr uint8_t FLAME_SENSOR_PIN = 35;
constexpr uint32_t FLAME_READ_INTERVAL_MS = 500;
constexpr uint32_t FLAME_DEBOUNCE_MS = 100;

// ========== Global Objects ==========
DHT dht(DHT_PIN, DHTTYPE);
WiFiClient espClient;
PubSubClient tbClient(espClient);
Servo servo;

// Connection state
bool wifiConnected = false;
bool tbConnected = false;
uint32_t lastTbReconnectAttempt = 0;
uint32_t lastTelemetrySendMs = 0;

// Servo state
int currentServoAngle = SERVO_DEFAULT_ANGLE;

// Motion detection variables
bool lastPirState = false;
bool motionDetected = false;
uint32_t lastMotionTime = 0;
uint32_t lastMotionPublishTime = 0;

// Light bulb state
bool lightState = false;

// Buzzer state
bool buzzerState = false;

// Smoke sensor state
int currentSmokeLevel = 0;
String currentSmokeStatus = "NORMAL";
uint32_t lastSmokeReadTime = 0;
bool smokeTriggeredBuzzer = false;

// Flame sensor state
bool flameDetected = false;
bool lastFlameState = false;
uint32_t lastFlameReadTime = 0;
uint32_t flameDetectedTime = 0;
bool flameTriggeredBuzzer = false;

// ========== Function Declarations ==========
void connectToWiFi();
void connectToThingsBoard();
bool reconnectThingsBoard();
void tbCallback(char* topic, byte* payload, unsigned int length);
void publishTelemetry();
void publishStatusUpdate();
void checkMotionSensor();
void checkSmokeSensor();
void checkFlameSensor();
void setLight(bool on);
void setBuzzer(bool on);
void setServoAngle(int angle);

// ========== Setup ==========
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println(F("=========================================="));
  Serial.println(F("ESP32 Smart Home - ThingsBoard Edition"));
  Serial.println(F("=========================================="));

  // Initialize DHT sensor
  Serial.println(F("Initializing DHT22 sensor..."));
  dht.begin();
  delay(2000);

  // Initialize Servo motor
  Serial.println(F("Initializing Servo motor..."));
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  ESP32PWM::allocateTimer(3);
  servo.setPeriodHertz(50);
  servo.attach(SERVO_PIN, SERVO_MIN_PULSE, SERVO_MAX_PULSE);
  servo.write(currentServoAngle);
  Serial.print(F("Servo initialized at angle: "));
  Serial.println(currentServoAngle);

  // Initialize PIR motion sensor
  Serial.println(F("Initializing PIR motion sensor..."));
  pinMode(PIR_PIN, INPUT);
  lastPirState = digitalRead(PIR_PIN);

  // Initialize Light bulb pin
  Serial.println(F("Initializing Light bulb on GPIO 2..."));
  pinMode(LIGHT_PIN, OUTPUT);
  digitalWrite(LIGHT_PIN, LOW);
  lightState = false;

  // Initialize Buzzer pin
  Serial.println(F("Initializing Buzzer on GPIO 32..."));
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  buzzerState = false;

  // Initialize Flame Sensor
  Serial.println(F("Initializing Flame Sensor on GPIO 35..."));
  pinMode(FLAME_SENSOR_PIN, INPUT);

  // Connect to WiFi
  connectToWiFi();

  // Configure ThingsBoard MQTT
  Serial.println(F("\nConfiguring ThingsBoard MQTT..."));
  tbClient.setServer(TB_SERVER, TB_PORT);
  tbClient.setCallback(tbCallback);
  tbClient.setKeepAlive(60);
  tbClient.setSocketTimeout(30);

  Serial.print(F("ThingsBoard Server: "));
  Serial.println(TB_SERVER);

  // Connect to ThingsBoard
  connectToThingsBoard();
}

// ========== Main Loop ==========
void loop() {
  // Check WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    if (wifiConnected) {
      Serial.println(F("WiFi disconnected! Reconnecting..."));
      wifiConnected = false;
      tbConnected = false;
    }
    connectToWiFi();
    delay(5000);
    return;
  }

  // Check ThingsBoard MQTT connection
  if (!tbClient.connected()) {
    if (tbConnected) {
      Serial.println(F("ThingsBoard MQTT disconnected!"));
      tbConnected = false;
    }
    const uint32_t now = millis();
    if (now - lastTbReconnectAttempt >= MQTT_RECONNECT_INTERVAL_MS) {
      lastTbReconnectAttempt = now;
      reconnectThingsBoard();
    }
  } else {
    tbClient.loop();
  }

  // Check sensors
  checkMotionSensor();
  checkSmokeSensor();
  checkFlameSensor();

  // Publish telemetry at regular intervals
  const uint32_t now = millis();
  if (tbClient.connected() && (now - lastTelemetrySendMs >= TELEMETRY_INTERVAL_MS)) {
    lastTelemetrySendMs = now;
    publishTelemetry();
  }

  delay(100);
}

// ========== WiFi Connection ==========
void connectToWiFi() {
  Serial.println();
  Serial.print(F("Connecting to WiFi: "));
  Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    wifiConnected = true;
    Serial.println();
    Serial.println(F("✓ WiFi Connected!"));
    Serial.print(F("ESP32 IP Address: "));
    Serial.println(WiFi.localIP());
  } else {
    Serial.println();
    Serial.println(F("✗ WiFi Connection Failed!"));
  }
}

// ========== ThingsBoard Connection ==========
void connectToThingsBoard() {
  Serial.println(F("\n🔌 Connecting to ThingsBoard..."));
  reconnectThingsBoard();
}

bool reconnectThingsBoard() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println(F("⚠ Cannot connect to ThingsBoard: WiFi not connected"));
    return false;
  }

  Serial.print(F("Attempting ThingsBoard connection to "));
  Serial.print(TB_SERVER);
  Serial.print(F(":"));
  Serial.print(TB_PORT);
  Serial.print(F("..."));

  // ThingsBoard uses Access Token as username, no password
  if (tbClient.connect("ESP32_SmartHome", TB_ACCESS_TOKEN, NULL)) {
    Serial.println(F(" ✓ Connected to ThingsBoard!"));
    tbConnected = true;

    // Subscribe to RPC requests from ThingsBoard
    tbClient.subscribe(TB_RPC_REQUEST_TOPIC);
    Serial.println(F("📡 Subscribed to ThingsBoard RPC requests"));

    // Publish device attributes (static info)
    String attributes = "{";
    attributes += "\"firmware_version\":\"2.0.0\",";
    attributes += "\"device_type\":\"ESP32_SmartHome\",";
    attributes += "\"ip_address\":\"" + WiFi.localIP().toString() + "\",";
    attributes += "\"mac_address\":\"" + WiFi.macAddress() + "\"";
    attributes += "}";
    tbClient.publish(TB_ATTRIBUTES_TOPIC, attributes.c_str());
    Serial.println(F("📤 Published device attributes"));

    // Publish initial status
    publishStatusUpdate();

    return true;
  } else {
    Serial.print(F(" ✗ Failed, rc="));
    Serial.println(tbClient.state());
    tbConnected = false;
    return false;
  }
}

// ========== ThingsBoard RPC Callback ==========
void tbCallback(char* topic, byte* payload, unsigned int length) {
  Serial.print(F("📥 ThingsBoard RPC received on topic: "));
  Serial.println(topic);

  payload[length] = '\0';
  String message = String((char*)payload);
  Serial.print(F("   Payload: "));
  Serial.println(message);

  // Extract request ID from topic
  String topicStr = String(topic);
  int lastSlash = topicStr.lastIndexOf('/');
  String requestId = topicStr.substring(lastSlash + 1);

  // Handle setLight RPC
  if (message.indexOf("\"setLight\"") >= 0 || message.indexOf("\"setValue\"") >= 0) {
    bool newState = message.indexOf("true") >= 0 || message.indexOf(":1") >= 0;
    setLight(newState);

    String response = "{\"success\":true,\"light\":\"" + String(newState ? "ON" : "OFF") + "\"}";
    String responseTopic = String(TB_RPC_RESPONSE_TOPIC) + requestId;
    tbClient.publish(responseTopic.c_str(), response.c_str());
  }
  // Handle setBuzzer RPC
  else if (message.indexOf("\"setBuzzer\"") >= 0) {
    bool newState = message.indexOf("true") >= 0 || message.indexOf(":1") >= 0;
    setBuzzer(newState);

    String response = "{\"success\":true,\"buzzer\":\"" + String(newState ? "ON" : "OFF") + "\"}";
    String responseTopic = String(TB_RPC_RESPONSE_TOPIC) + requestId;
    tbClient.publish(responseTopic.c_str(), response.c_str());
  }
  // Handle setServo RPC
  else if (message.indexOf("\"setServo\"") >= 0 || message.indexOf("\"setAngle\"") >= 0) {
    int angleStart = message.indexOf("\"params\":");
    if (angleStart >= 0) {
      int angle = message.substring(angleStart + 9).toInt();
      setServoAngle(angle);

      String response = "{\"success\":true,\"angle\":" + String(angle) + "}";
      String responseTopic = String(TB_RPC_RESPONSE_TOPIC) + requestId;
      tbClient.publish(responseTopic.c_str(), response.c_str());
    }
  }
  // Handle getStatus RPC
  else if (message.indexOf("\"getStatus\"") >= 0) {
    float temp = dht.readTemperature();
    float hum = dht.readHumidity();
    
    String response = "{";
    response += "\"temperature\":" + String(temp, 1) + ",";
    response += "\"humidity\":" + String(hum, 1) + ",";
    response += "\"smoke_level\":" + String(currentSmokeLevel) + ",";
    response += "\"smoke_status\":\"" + currentSmokeStatus + "\",";
    response += "\"flame_detected\":" + String(flameDetected ? "true" : "false") + ",";
    response += "\"motion_detected\":" + String(motionDetected ? "true" : "false") + ",";
    response += "\"light\":\"" + String(lightState ? "ON" : "OFF") + "\",";
    response += "\"buzzer\":\"" + String(buzzerState ? "ON" : "OFF") + "\",";
    response += "\"servo_angle\":" + String(currentServoAngle);
    response += "}";

    String responseTopic = String(TB_RPC_RESPONSE_TOPIC) + requestId;
    tbClient.publish(responseTopic.c_str(), response.c_str());
  }
}

// ========== Publish Telemetry ==========
void publishTelemetry() {
  if (!tbClient.connected()) return;

  // Read DHT22
  float temperature = dht.readTemperature();
  float humidity = dht.readHumidity();

  if (isnan(temperature) || isnan(humidity)) {
    Serial.println(F("⚠ Failed to read from DHT22 sensor"));
    return;
  }

  // Create telemetry JSON
  String telemetry = "{";
  telemetry += "\"temperature\":" + String(temperature, 1) + ",";
  telemetry += "\"humidity\":" + String(humidity, 1) + ",";
  telemetry += "\"smoke_level\":" + String(currentSmokeLevel) + ",";
  telemetry += "\"smoke_status\":\"" + currentSmokeStatus + "\",";
  telemetry += "\"flame_status\":\"" + String(flameDetected ? "FLAME_DETECTED" : "NO_FLAME") + "\",";
  telemetry += "\"motion_status\":\"" + String(motionDetected ? "MOTION_DETECTED" : "NO_MOTION") + "\",";
  telemetry += "\"light_status\":\"" + String(lightState ? "ON" : "OFF") + "\",";
  telemetry += "\"buzzer_status\":\"" + String(buzzerState ? "ON" : "OFF") + "\",";
  telemetry += "\"servo_angle\":" + String(currentServoAngle);
  telemetry += "}";

  bool success = tbClient.publish(TB_TELEMETRY_TOPIC, telemetry.c_str());

  if (success) {
    Serial.print(F("📤 Telemetry: T="));
    Serial.print(temperature, 1);
    Serial.print(F("°C, H="));
    Serial.print(humidity, 1);
    Serial.print(F("%, Smoke="));
    Serial.print(currentSmokeLevel);
    Serial.print(F(" ("));
    Serial.print(currentSmokeStatus);
    Serial.println(F(")"));
  } else {
    Serial.println(F("✗ Failed to publish telemetry"));
  }
}

// ========== Publish Status Update (for immediate state changes) ==========
void publishStatusUpdate() {
  if (!tbClient.connected()) return;

  String telemetry = "{";
  telemetry += "\"light_status\":\"" + String(lightState ? "ON" : "OFF") + "\",";
  telemetry += "\"buzzer_status\":\"" + String(buzzerState ? "ON" : "OFF") + "\",";
  telemetry += "\"servo_angle\":" + String(currentServoAngle);
  telemetry += "}";

  tbClient.publish(TB_TELEMETRY_TOPIC, telemetry.c_str());
}

// ========== Motion Sensor ==========
void checkMotionSensor() {
  bool currentPirState = digitalRead(PIR_PIN);
  uint32_t currentTime = millis();

  if (currentPirState != lastPirState) {
    lastPirState = currentPirState;

    if (currentPirState) {
      motionDetected = true;
      lastMotionTime = currentTime;

      if (currentTime - lastMotionPublishTime >= MOTION_DEBOUNCE_MS) {
        // Publish motion event immediately
        if (tbClient.connected()) {
          String payload = "{\"motion_status\":\"MOTION_DETECTED\"}";
          tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
        }
        lastMotionPublishTime = currentTime;
        Serial.println(F("🚶 Motion detected!"));
      }
    }
  }

  // Reset motion after timeout
  if (motionDetected && (currentTime - lastMotionTime >= MOTION_TIMEOUT_MS)) {
    motionDetected = false;
    if (tbClient.connected()) {
      String payload = "{\"motion_status\":\"NO_MOTION\"}";
      tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
    }
    Serial.println(F("Motion timeout - reset to no motion"));
  }
}

// ========== Smoke Sensor ==========
void checkSmokeSensor() {
  uint32_t currentTime = millis();

  if (currentTime - lastSmokeReadTime < SMOKE_READ_INTERVAL_MS) return;
  lastSmokeReadTime = currentTime;

  int smokeLevel = analogRead(SMOKE_SENSOR_PIN);
  currentSmokeLevel = smokeLevel;

  String newStatus;
  bool shouldTriggerBuzzer = false;

  if (smokeLevel >= SMOKE_THRESHOLD_CRITICAL) {
    newStatus = "CRITICAL";
    shouldTriggerBuzzer = true;
  } else if (smokeLevel >= SMOKE_THRESHOLD_DANGER) {
    newStatus = "DANGER";
    shouldTriggerBuzzer = true;
  } else if (smokeLevel >= SMOKE_THRESHOLD_WARNING) {
    newStatus = "WARNING";
  } else {
    newStatus = "NORMAL";
  }

  // Handle buzzer auto-trigger
  if (shouldTriggerBuzzer && !smokeTriggeredBuzzer) {
    Serial.println(F("🚨 SMOKE DETECTED! Auto-triggering buzzer!"));
    smokeTriggeredBuzzer = true;
    setBuzzer(true);
  } else if (!shouldTriggerBuzzer && smokeTriggeredBuzzer) {
    Serial.println(F("✓ Smoke level normal. Turning off auto-triggered buzzer."));
    smokeTriggeredBuzzer = false;
    setBuzzer(false);
  }

  // Publish if status changed
  if (newStatus != currentSmokeStatus) {
    currentSmokeStatus = newStatus;
    if (tbClient.connected()) {
      String payload = "{\"smoke_level\":" + String(smokeLevel) + ",\"smoke_status\":\"" + currentSmokeStatus + "\"}";
      tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
    }
  }
}

// ========== Flame Sensor ==========
void checkFlameSensor() {
  uint32_t currentTime = millis();

  if (currentTime - lastFlameReadTime < FLAME_READ_INTERVAL_MS) return;
  lastFlameReadTime = currentTime;

  bool sensorReading = digitalRead(FLAME_SENSOR_PIN);
  bool currentFlameDetected = !sensorReading;  // Inverted: LOW = flame

  // Flame just started
  if (currentFlameDetected && !flameDetected) {
    if (flameDetectedTime == 0) {
      flameDetectedTime = currentTime;
    } else if (currentTime - flameDetectedTime >= FLAME_DEBOUNCE_MS) {
      flameDetected = true;
      Serial.println(F("🔥🔥🔥 FLAME DETECTED! FIRE ALERT! 🔥🔥🔥"));

      if (!flameTriggeredBuzzer && !buzzerState) {
        Serial.println(F("🚨 FLAME ALERT! Auto-triggering buzzer!"));
        flameTriggeredBuzzer = true;
        setBuzzer(true);
      }

      if (tbClient.connected()) {
        String payload = "{\"flame_status\":\"FLAME_DETECTED\"}";
        tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
      }
    }
  }
  // Flame ended
  else if (!currentFlameDetected && flameDetected) {
    flameDetected = false;
    flameDetectedTime = 0;
    Serial.println(F("✓ Flame no longer detected."));

    if (flameTriggeredBuzzer && !smokeTriggeredBuzzer) {
      flameTriggeredBuzzer = false;
      setBuzzer(false);
    } else if (flameTriggeredBuzzer) {
      flameTriggeredBuzzer = false;
    }

    if (tbClient.connected()) {
      String payload = "{\"flame_status\":\"NO_FLAME\"}";
      tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
    }
  }
  else if (!currentFlameDetected) {
    flameDetectedTime = 0;
  }
}

// ========== Actuator Controls ==========
void setLight(bool on) {
  lightState = on;
  digitalWrite(LIGHT_PIN, on ? HIGH : LOW);

  Serial.print(F("💡 Light turned "));
  Serial.println(on ? F("ON") : F("OFF"));

  // Publish state change to ThingsBoard
  if (tbClient.connected()) {
    String payload = "{\"light_status\":\"" + String(on ? "ON" : "OFF") + "\"}";
    tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
  }
}

void setBuzzer(bool on) {
  buzzerState = on;
  digitalWrite(BUZZER_PIN, on ? HIGH : LOW);

  Serial.print(F("🔔 Buzzer turned "));
  Serial.println(on ? F("ON") : F("OFF"));

  // Publish state change to ThingsBoard
  if (tbClient.connected()) {
    String payload = "{\"buzzer_status\":\"" + String(on ? "ON" : "OFF") + "\"}";
    tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
  }
}

void setServoAngle(int angle) {
  angle = constrain(angle, 0, 180);

  if (angle == currentServoAngle) {
    Serial.print(F("Servo already at angle: "));
    Serial.println(angle);
    return;
  }

  Serial.print(F("Moving servo from "));
  Serial.print(currentServoAngle);
  Serial.print(F("° to "));
  Serial.print(angle);
  Serial.println(F("°"));

  currentServoAngle = angle;

  // IMPORTANT:
  // Some servos will "snap back" if they stop receiving a stable PWM signal.
  // To avoid unintended resets to the default position (90°), keep the servo attached
  // and re-assert the target angle a few times over a short period.
  for (int i = 0; i < 5; i++) {
    servo.write(angle);
    delay(20);
  }

  // Publish state change to ThingsBoard
  if (tbClient.connected()) {
    String payload = "{\"servo_angle\":" + String(angle) + "}";
    tbClient.publish(TB_TELEMETRY_TOPIC, payload.c_str());
  }
}
