"""
Flask Web Server for ESP32 Smart Home Monitoring
- Receives sensor data from ESP32 via MQTT (HiveMQ Cloud)
- Serves web dashboard for real-time monitoring
- Stores recent sensor readings in memory
- Includes user authentication for security
"""

from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from flask_cors import CORS
from datetime import datetime
from functools import wraps
import json
import hashlib
import secrets
import paho.mqtt.client as mqtt
import ssl
import threading

app = Flask(__name__)
CORS(app)  # Enable CORS for cross-origin requests

# Secret key for session management (CHANGE THIS IN PRODUCTION!)
app.secret_key = secrets.token_hex(32)  # Generates a random secret key

# ========== USER CONFIGURATION ==========
# Store users with hashed passwords
# Format: username -> hashed_password
USERS = {
    "admin": hashlib.sha256("admin123".encode()).hexdigest(),
    # Add more users here: "username": hashlib.sha256("password".encode()).hexdigest(),
}

# API key for ESP32 to send data without web authentication (HTTP endpoint - optional)
ESP32_API_KEY = "your-secret-api-key-change-this"  # CHANGE THIS!

# ========== MQTT CONFIGURATION (Local Broker) ==========
MQTT_BROKER = "192.168.1.80"  # Your computer's local IP
MQTT_PORT = 1883  # Standard MQTT port (non-TLS)
MQTT_USERNAME = ""  # Leave empty if no auth required
MQTT_PASSWORD = ""  # Leave empty if no auth required
MQTT_TOPIC_DATA = "iot_project/esp32/sensor_data"
MQTT_TOPIC_TEMPERATURE = "iot_project/esp32/temperature"
MQTT_TOPIC_HUMIDITY = "iot_project/esp32/humidity"
MQTT_TOPIC_STATUS = "iot_project/esp32/status"
MQTT_TOPIC_SERVO_SET = "iot_project/esp32/servo/set_angle"  # Topic to send angle to ESP32
MQTT_TOPIC_SERVO_CURRENT = "iot_project/esp32/servo/current_angle"  # Topic for ESP32 to report current angle
MQTT_TOPIC_MOTION = "iot_project/esp32/motion"  # Motion detection status from ESP32
MQTT_TOPIC_LIGHT_SET = "iot_project/esp32/light/set"  # Topic to control light
MQTT_TOPIC_LIGHT_STATUS = "iot_project/esp32/light/status"  # Topic for light status feedback
MQTT_TOPIC_BUZZER_SET = "iot_project/esp32/buzzer/set"  # Topic to control buzzer
MQTT_TOPIC_BUZZER_STATUS = "iot_project/esp32/buzzer/status"  # Topic for buzzer status feedback
MQTT_TOPIC_SMOKE_LEVEL = "iot_project/esp32/smoke/level"  # Topic for smoke level
MQTT_TOPIC_SMOKE_STATUS = "iot_project/esp32/smoke/status"  # Topic for smoke status
MQTT_TOPIC_FLAME_STATUS = "iot_project/esp32/flame/status"  # Topic for flame status
MQTT_TOPIC_UI_UPDATE = "iot_project/ui/update"      # Topic to notify UI of updates

# MQTT Client
mqtt_client = None
mqtt_connected = False

# ========== HELPER FUNCTIONS ==========

def hash_password(password):
    """Hash a password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(username, password):
    """Verify username and password"""
    if username in USERS:
        return USERS[username] == hash_password(password)
    return False

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def api_key_required(f):
    """Decorator to require API key for ESP32 endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for API key in header or query parameter
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        if api_key != ESP32_API_KEY:
            return jsonify({"status": "error", "message": "Invalid or missing API key"}), 401
        return f(*args, **kwargs)
    return decorated_function

# Store sensor data in memory (last 100 readings)
sensor_data_store = {
    "current": {
        "temperature": None,
        "humidity": None,
        "device_id": None,
        "timestamp": None,
        "servo_angle": 90,  # Default servo angle
        "motion_status": "NO_MOTION",  # Default motion status
        "motion_timestamp": None,  # Timestamp of last motion detection
        "light_status": "OFF",  # Default light status
        "buzzer_status": "OFF",  # Default buzzer status
        "smoke_level": 0,  # Smoke sensor level (0-4095)
        "smoke_status": "NORMAL",  # NORMAL, WARNING, DANGER, CRITICAL
        "flame_status": "NO_FLAME"  # NO_FLAME, FLAME_DETECTED
    },
    "history": []  # List of recent readings
}

MAX_HISTORY = 100  # Keep last 100 readings

# ========== MQTT FUNCTIONS ==========

def on_mqtt_connect(client, userdata, flags, rc):
    """Callback when MQTT client connects to broker"""
    global mqtt_connected

    if rc == 0:
        print("✓ Connected to MQTT broker successfully!")
        mqtt_connected = True

        # Subscribe to all sensor topics
        client.subscribe(MQTT_TOPIC_DATA)
        client.subscribe(MQTT_TOPIC_TEMPERATURE)
        client.subscribe(MQTT_TOPIC_HUMIDITY)
        client.subscribe(MQTT_TOPIC_STATUS)
        # Subscribe to servo feedback from ESP32
        client.subscribe(MQTT_TOPIC_SERVO_CURRENT)
        # Subscribe to motion detection from ESP32
        client.subscribe(MQTT_TOPIC_MOTION)
        # Subscribe to light status from ESP32
        client.subscribe(MQTT_TOPIC_LIGHT_STATUS)
        # Subscribe to buzzer status from ESP32
        client.subscribe(MQTT_TOPIC_BUZZER_STATUS)
        # Subscribe to smoke sensor data from ESP32
        client.subscribe(MQTT_TOPIC_SMOKE_LEVEL)
        client.subscribe(MQTT_TOPIC_SMOKE_STATUS)
        # Subscribe to flame sensor from ESP32
        client.subscribe(MQTT_TOPIC_FLAME_STATUS)

        print(f"📡 Subscribed to topics:")
        print(f"  - {MQTT_TOPIC_DATA}")
        print(f"  - {MQTT_TOPIC_TEMPERATURE}")
        print(f"  - {MQTT_TOPIC_HUMIDITY}")
        print(f"  - {MQTT_TOPIC_STATUS}")
        print(f"  - {MQTT_TOPIC_SERVO_CURRENT}")
        print(f"  - {MQTT_TOPIC_MOTION}")
        print(f"  - {MQTT_TOPIC_LIGHT_STATUS}")
        print(f"  - {MQTT_TOPIC_BUZZER_STATUS}")
        print(f"  - {MQTT_TOPIC_SMOKE_LEVEL}")
        print(f"  - {MQTT_TOPIC_SMOKE_STATUS}")
        print(f"  - {MQTT_TOPIC_FLAME_STATUS}")
    else:
        print(f"✗ MQTT Connection failed with code {rc}")
        mqtt_connected = False

        error_messages = {
            1: "Incorrect protocol version",
            2: "Invalid client identifier",
            3: "Server unavailable",
            4: "Bad username or password",
            5: "Not authorized"
        }
        print(f"  Error: {error_messages.get(rc, 'Unknown error')}")

def on_mqtt_disconnect(client, userdata, rc):
    """Callback when MQTT client disconnects"""
    global mqtt_connected
    mqtt_connected = False

    if rc != 0:
        print(f"⚠ Unexpected MQTT disconnection. Code: {rc}")
        print("  Will attempt to reconnect...")

def on_mqtt_message(client, userdata, msg):
    """Callback when MQTT message is received"""
    try:
        topic = msg.topic
        payload = msg.payload.decode('utf-8')

        print(f"📥 MQTT Message received:")
        print(f"  Topic: {topic}")
        print(f"  Payload: {payload}")

        # Handle combined sensor data (JSON)
        if topic == MQTT_TOPIC_DATA:
            try:
                data = json.loads(payload)
                process_sensor_data(
                    temperature=data.get('temperature'),
                    humidity=data.get('humidity'),
                    device_id=data.get('device_id', 'ESP32_DHT22')
                )
            except json.JSONDecodeError as e:
                print(f"  ✗ JSON decode error: {e}")

        # Handle individual temperature topic
        elif topic == MQTT_TOPIC_TEMPERATURE:
            try:
                temperature = float(payload)
                # Update only temperature if current data exists
                if sensor_data_store["current"]["humidity"] is not None:
                    process_sensor_data(
                        temperature=temperature,
                        humidity=sensor_data_store["current"]["humidity"],
                        device_id=sensor_data_store["current"]["device_id"]
                    )
            except ValueError as e:
                print(f"  ✗ Temperature parse error: {e}")

        # Handle individual humidity topic
        elif topic == MQTT_TOPIC_HUMIDITY:
            try:
                humidity = float(payload)
                # Update only humidity if current data exists
                if sensor_data_store["current"]["temperature"] is not None:
                    process_sensor_data(
                        temperature=sensor_data_store["current"]["temperature"],
                        humidity=humidity,
                        device_id=sensor_data_store["current"]["device_id"]
                    )
            except ValueError as e:
                print(f"  ✗ Humidity parse error: {e}")

        # Handle status topic
        elif topic == MQTT_TOPIC_STATUS:
            print(f"  Device status: {payload}")

        # Handle servo current angle feedback from ESP32
        elif topic == MQTT_TOPIC_SERVO_CURRENT:
            try:
                angle = int(payload)
                # Validate angle is in valid range
                if 0 <= angle <= 180:
                    sensor_data_store["current"]["servo_angle"] = angle
                    print(f"  Servo angle updated from ESP32: {angle}°")
                else:
                    print(f"  ⚠ Invalid servo angle received: {angle} (ignoring)")
            except ValueError as e:
                print(f"  ✗ Servo angle parse error: {e}")

        # Handle motion detection status
        elif topic == MQTT_TOPIC_MOTION:
            status = payload
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"  Motion status updated: {status} at {timestamp}")
            sensor_data_store["current"]["motion_status"] = status
            # Always update timestamp when motion status changes
            sensor_data_store["current"]["motion_timestamp"] = timestamp
            print(f"  Current sensor data: {sensor_data_store['current']}")
            # Notify UI to update in real-time
            mqtt_client.publish(MQTT_TOPIC_UI_UPDATE, "motion_updated")

        # Handle light status feedback from ESP32
        elif topic == MQTT_TOPIC_LIGHT_STATUS:
            status = payload.upper()
            if status in ["ON", "OFF"]:
                sensor_data_store["current"]["light_status"] = status
                print(f"  Light status updated from ESP32: {status}")
            else:
                print(f"  ⚠ Invalid light status received: {payload} (ignoring)")

        # Handle buzzer status feedback from ESP32
        elif topic == MQTT_TOPIC_BUZZER_STATUS:
            status = payload.upper()
            if status in ["ON", "OFF"]:
                sensor_data_store["current"]["buzzer_status"] = status
                print(f"  Buzzer status updated from ESP32: {status}")
            else:
                print(f"  ⚠ Invalid buzzer status received: {payload} (ignoring)")

        # Handle smoke level from ESP32
        elif topic == MQTT_TOPIC_SMOKE_LEVEL:
            try:
                level = int(payload)
                if 0 <= level <= 4095:
                    sensor_data_store["current"]["smoke_level"] = level
                    print(f"  Smoke level updated: {level}")
                    # Notify UI to update in real-time
                    mqtt_client.publish(MQTT_TOPIC_UI_UPDATE, "smoke_updated")
                else:
                    print(f"  ⚠ Invalid smoke level received: {level} (ignoring)")
            except ValueError as e:
                print(f"  ✗ Smoke level parse error: {e}")

        # Handle smoke status from ESP32
        elif topic == MQTT_TOPIC_SMOKE_STATUS:
            status = payload.upper()
            if status in ["NORMAL", "WARNING", "DANGER", "CRITICAL"]:
                sensor_data_store["current"]["smoke_status"] = status
                print(f"  Smoke status updated: {status}")
                # Notify UI to update in real-time
                mqtt_client.publish(MQTT_TOPIC_UI_UPDATE, "smoke_updated")
            else:
                print(f"  ⚠ Invalid smoke status received: {payload} (ignoring)")

        # Handle flame sensor status from ESP32
        elif topic == MQTT_TOPIC_FLAME_STATUS:
            status = payload.upper()
            if status in ["NO_FLAME", "FLAME_DETECTED"]:
                sensor_data_store["current"]["flame_status"] = status
                print(f"  🔥 Flame status updated: {status}")
                # Notify UI to update in real-time
                mqtt_client.publish(MQTT_TOPIC_UI_UPDATE, "flame_updated")
            else:
                print(f"  ⚠ Invalid flame status received: {payload} (ignoring)")

    except Exception as e:
        print(f"✗ Error processing MQTT message: {e}")

def process_sensor_data(temperature, humidity, device_id="ESP32_DHT22"):
    """Process and store sensor data"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Update current data, preserving servo angle and motion status if they exist
    current_angle = sensor_data_store["current"].get("servo_angle", 90)
    current_motion_status = sensor_data_store["current"].get("motion_status", "NO_MOTION")
    current_motion_timestamp = sensor_data_store["current"].get("motion_timestamp")
    current_light_status = sensor_data_store["current"].get("light_status", "OFF")
    current_buzzer_status = sensor_data_store["current"].get("buzzer_status", "OFF")
    current_smoke_level = sensor_data_store["current"].get("smoke_level", 0)
    current_smoke_status = sensor_data_store["current"].get("smoke_status", "NORMAL")
    current_flame_status = sensor_data_store["current"].get("flame_status", "NO_FLAME")

    sensor_data_store["current"] = {
        "temperature": float(temperature),
        "humidity": float(humidity),
        "device_id": device_id,
        "timestamp": timestamp,
        "servo_angle": current_angle,
        "motion_status": current_motion_status,
        "motion_timestamp": current_motion_timestamp,
        "light_status": current_light_status,
        "buzzer_status": current_buzzer_status,
        "smoke_level": current_smoke_level,
        "smoke_status": current_smoke_status,
        "flame_status": current_flame_status
    }

    # Add to history
    sensor_data_store["history"].append({
        "temperature": float(temperature),
        "humidity": float(humidity),
        "timestamp": timestamp
    })

    # Limit history size
    if len(sensor_data_store["history"]) > MAX_HISTORY:
        sensor_data_store["history"].pop(0)

    print(f"✓ Data stored: Temp={temperature}°C, Humidity={humidity}%")

def init_mqtt():
    """Initialize MQTT client and connect to broker"""
    global mqtt_client

    print("\n" + "=" * 60)
    print("🔌 Initializing MQTT Connection...")
    print("=" * 60)

    mqtt_client = mqtt.Client(client_id="Flask_Server_Client", clean_session=True)
    
    # Only set credentials if username is provided
    if MQTT_USERNAME:
        mqtt_client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

    # Set callbacks
    mqtt_client.on_connect = on_mqtt_connect
    mqtt_client.on_disconnect = on_mqtt_disconnect
    mqtt_client.on_message = on_mqtt_message

    # No TLS for local broker
    # mqtt_client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLSv1_2)
    # mqtt_client.tls_insecure_set(False)

    try:
        print(f"Connecting to {MQTT_BROKER}:{MQTT_PORT}...")
        mqtt_client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)

        # Start MQTT loop in background thread
        mqtt_client.loop_start()

        print("✓ MQTT client started")
        return True

    except Exception as e:
        print(f"✗ MQTT connection error: {e}")
        return False

# ========== AUTHENTICATION ROUTES ==========

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page and authentication handler"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if verify_password(username, password):
            session['username'] = username
            flash(f'Welcome back, {username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password. Please try again.', 'error')

    return render_template('login.html')

@app.route('/logout')
def logout():
    """Logout handler"""
    username = session.get('username', 'User')
    session.pop('username', None)
    flash(f'Goodbye, {username}! You have been logged out.', 'info')
    return redirect(url_for('login'))

# ========== DASHBOARD ROUTES ==========

@app.route('/')
@login_required
def index():
    """Serve the main dashboard page (requires login)"""
    return render_template('index.html', username=session.get('username'))

@app.route('/api/sensor-data', methods=['POST'])
@api_key_required
def receive_sensor_data():
    """
    Endpoint to receive sensor data from ESP32 (HTTP fallback)
    Requires API key in X-API-Key header or api_key parameter
    Note: Primary method is now MQTT. This endpoint is kept for backward compatibility.
    Expected JSON format:
    {
        "temperature": 24.5,
        "humidity": 55.2,
        "device_id": "ESP32_DHT22"
    }
    """
    try:
        data = request.get_json()

        if not data:
            return jsonify({"status": "error", "message": "No JSON data received"}), 400

        # Validate required fields
        if 'temperature' not in data or 'humidity' not in data:
            return jsonify({"status": "error", "message": "Missing temperature or humidity"}), 400

        # Process data using shared function
        process_sensor_data(
            temperature=data['temperature'],
            humidity=data['humidity'],
            device_id=data.get('device_id', 'ESP32_DHT22')
        )

        timestamp = sensor_data_store["current"]["timestamp"]

        return jsonify({
            "status": "success",
            "message": "Data received successfully (HTTP)",
            "timestamp": timestamp
        }), 200

    except Exception as e:
        print(f"Error processing HTTP data: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/current-data', methods=['GET'])
@login_required
def get_current_data():
    """
    Endpoint to get current sensor data (for web dashboard)
    Returns the most recent reading
    Requires user to be logged in
    """
    # Check if we have any data at all (temperature, motion, or servo)
    has_data = (
        sensor_data_store["current"]["temperature"] is not None or
        sensor_data_store["current"]["motion_status"] != "NO_MOTION" or
        sensor_data_store["current"]["servo_angle"] != 90
    )
    
    if not has_data and sensor_data_store["current"]["temperature"] is None:
        return jsonify({
            "status": "no_data",
            "message": "No data received yet from ESP32"
        }), 200

    return jsonify({
        "status": "success",
        "data": sensor_data_store["current"]
    }), 200

@app.route('/api/history', methods=['GET'])
@login_required
def get_history():
    """
    Endpoint to get historical sensor data
    Optional query parameter: limit (default: 50)
    Requires user to be logged in
    """
    limit = request.args.get('limit', 50, type=int)
    history = sensor_data_store["history"][-limit:]

    return jsonify({
        "status": "success",
        "count": len(history),
        "data": history
    }), 200

@app.route('/api/stats', methods=['GET'])
@login_required
def get_stats():
    """
    Endpoint to get statistics (min, max, avg)
    Requires user to be logged in
    """
    history = sensor_data_store["history"]

    if not history:
        return jsonify({
            "status": "no_data",
            "message": "No historical data available"
        }), 200

    temps = [reading['temperature'] for reading in history]
    humids = [reading['humidity'] for reading in history]

    stats = {
        "temperature": {
            "min": round(min(temps), 1),
            "max": round(max(temps), 1),
            "avg": round(sum(temps) / len(temps), 1)
        },
        "humidity": {
            "min": round(min(humids), 1),
            "max": round(max(humids), 1),
            "avg": round(sum(humids) / len(humids), 1)
        },
        "total_readings": len(history)
    }

    return jsonify({
        "status": "success",
        "data": stats
    }), 200

@app.route('/api/servo', methods=['GET'])
@login_required
def set_servo_angle():
    """
    Endpoint to control the servo motor
    Requires user to be logged in
    """
    angle = request.args.get('angle', type=int)

    if angle is None or not (0 <= angle <= 180):
        return jsonify({"status": "error", "message": "Invalid angle. Must be between 0 and 180."}), 400

    if not mqtt_connected:
        return jsonify({"status": "error", "message": "MQTT not connected. Cannot send command."}), 503

    try:
        # Update local state immediately (optimistic update)
        sensor_data_store["current"]["servo_angle"] = angle
        print(f"Servo angle updated locally to: {angle}°")

        # Publish the command to the ESP32
        topic = "iot_project/esp32/servo/set_angle"
        mqtt_client.publish(topic, str(angle), qos=1)
        print(f"📤 Published to {topic}: {angle}")
        
        # Also publish as retained to current_angle topic so ESP32 can sync on reconnect
        mqtt_client.publish(MQTT_TOPIC_SERVO_CURRENT, str(angle), qos=1, retain=True)
        print(f"📤 Published retained angle to {MQTT_TOPIC_SERVO_CURRENT}: {angle}")

        return jsonify({"status": "success", "message": f"Servo command sent: {angle}°", "angle": angle}), 200
    except Exception as e:
        print(f"✗ Error publishing servo command: {e}")
        return jsonify({"status": "error", "message": "Failed to send command via MQTT"}), 500

@app.route('/api/servo/current', methods=['GET'])
@login_required
def get_servo_angle():
    """Get the current servo angle"""
    return jsonify({
        "status": "success",
        "angle": sensor_data_store["current"]["servo_angle"]
    }), 200

@app.route('/api/light', methods=['GET'])
@login_required
def control_light():
    """
    Endpoint to control the light bulb
    Query params: state=on|off|toggle
    Requires user to be logged in
    """
    state = request.args.get('state', '').lower()

    if state not in ['on', 'off', 'toggle']:
        return jsonify({"status": "error", "message": "Invalid state. Use 'on', 'off', or 'toggle'."}), 400

    if not mqtt_connected:
        return jsonify({"status": "error", "message": "MQTT not connected. Cannot send command."}), 503

    try:
        # Handle toggle
        if state == 'toggle':
            current_state = sensor_data_store["current"]["light_status"]
            state = 'off' if current_state == 'ON' else 'on'
        
        # Update local state immediately (optimistic update)
        new_status = state.upper()
        sensor_data_store["current"]["light_status"] = new_status
        print(f"💡 Light status updated locally to: {new_status}")

        # Publish the command to the ESP32
        mqtt_client.publish(MQTT_TOPIC_LIGHT_SET, state, qos=1)
        print(f"📤 Published to {MQTT_TOPIC_LIGHT_SET}: {state}")

        return jsonify({"status": "success", "message": f"Light turned {state}", "light_status": new_status}), 200
    except Exception as e:
        print(f"✗ Error publishing light command: {e}")
        return jsonify({"status": "error", "message": "Failed to send command via MQTT"}), 500

@app.route('/api/light/current', methods=['GET'])
@login_required
def get_light_status():
    """Get the current light status"""
    return jsonify({
        "status": "success",
        "light_status": sensor_data_store["current"]["light_status"]
    }), 200

@app.route('/api/buzzer', methods=['GET'])
@login_required
def control_buzzer():
    """
    Endpoint to control the buzzer
    Query params: state=on|off|toggle
    Requires user to be logged in
    """
    state = request.args.get('state', '').lower()

    if state not in ['on', 'off', 'toggle']:
        return jsonify({"status": "error", "message": "Invalid state. Use 'on', 'off', or 'toggle'."}), 400

    if not mqtt_connected:
        return jsonify({"status": "error", "message": "MQTT not connected. Cannot send command."}), 503

    try:
        # Handle toggle
        if state == 'toggle':
            current_state = sensor_data_store["current"]["buzzer_status"]
            state = 'off' if current_state == 'ON' else 'on'
        
        # Update local state immediately (optimistic update)
        new_status = state.upper()
        sensor_data_store["current"]["buzzer_status"] = new_status
        print(f"🔔 Buzzer status updated locally to: {new_status}")

        # Publish the command to the ESP32
        mqtt_client.publish(MQTT_TOPIC_BUZZER_SET, state, qos=1)
        print(f"📤 Published to {MQTT_TOPIC_BUZZER_SET}: {state}")

        return jsonify({"status": "success", "message": f"Buzzer turned {state}", "buzzer_status": new_status}), 200
    except Exception as e:
        print(f"✗ Error publishing buzzer command: {e}")
        return jsonify({"status": "error", "message": "Failed to send command via MQTT"}), 500

@app.route('/api/buzzer/current', methods=['GET'])
@login_required
def get_buzzer_status():
    """Get the current buzzer status"""
    return jsonify({
        "status": "success",
        "buzzer_status": sensor_data_store["current"]["buzzer_status"]
    }), 200

@app.route('/api/smoke', methods=['GET'])
@login_required
def get_smoke_data():
    """Get the current smoke sensor data"""
    return jsonify({
        "status": "success",
        "smoke_level": sensor_data_store["current"]["smoke_level"],
        "smoke_status": sensor_data_store["current"]["smoke_status"],
        "thresholds": {
            "warning": 300,
            "danger": 500,
            "critical": 700
        }
    }), 200

if __name__ == '__main__':
    print("=" * 70)
    print("🌐 Smart Home Monitoring Server Starting (MQTT + Authentication)...")
    print("=" * 70)
    print("0.0.0.0:5000")
    print("🌐 Dashboard: http://localhost:5000")
    print("🔐 Login Page: http://localhost:5000/login")
    print("\n🔑 Default Login Credentials:")
    print("   Username: admin")
    print("   Password: admin123")
    print("   ⚠️  CHANGE THESE IN PRODUCTION!")
    print("\n📡 MQTT Configuration:")
    print(f"   Broker: {MQTT_BROKER}")
    print(f"   Port: {MQTT_PORT} (TLS/SSL)")
    print(f"   Username: {MQTT_USERNAME}")
    print(f"   Topics: {MQTT_TOPIC_DATA}")
    print("\n📡 HTTP API Endpoint (fallback):")
    print("   http://localhost:5000/api/sensor-data")
    print(f"   API Key: {ESP32_API_KEY}")
    print("=" * 70)
    print()

    # Initialize MQTT connection
    if init_mqtt():
        print("✓ MQTT initialized successfully")
    else:
        print("⚠ MQTT initialization failed - will retry in background")

    print("\n🚀 Starting Flask web server...")
    print("=" * 70)
    print()

    try:
        # Run server on all interfaces (0.0.0.0)
        app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down...")
        if mqtt_client:
            mqtt_client.loop_stop()
            mqtt_client.disconnect()
        print("✓ MQTT disconnected")
        print("Goodbye!")

