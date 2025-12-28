# IoT Smart Home Project

## Project Overview
This project is a comprehensive IoT Smart Home solution featuring a React frontend, FastAPI backend, and PostgreSQL database, integrated with ThingsBoard for device telemetry.

## Directory Structure
- `smart-home-fe`: Frontend application (React + Vite + MUI)
- `smart-home-be`: Backend application (FastAPI + SQLAlchemy)

## Prerequisites
- Node.js (v18+)
- Python (v3.10+)
- Docker & Docker Compose

---

## 🚀 Getting Started

### 1. Docker Services (Database & ThingsBoard)
Start the core infrastructure services first.

```bash
# Navigate to project root
cd "d:\IOT Project"

# Start services
docker-compose up -d
```
This will start:
- PostgreSQL (Port 5432)
- ThingsBoard (Port 8080)
- PGAdmin (Port 5050 - optional)

### 2. Backend Setup (FastAPI)

```bash
# Navigate to backend directory
cd "d:\IOT Project\smart-home-be"

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\avtivate
# Linux/Mac:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the server
python main.py
```
The backend API will be available at `http://localhost:8000`.
API Documentation (Swagger UI): `http://localhost:8000/docs`

### 3. Frontend Setup (React)

```bash
# Navigate to frontend directory
cd "d:\IOT Project\smart-home-fe"

# Install dependencies
npm install

# Run development server
npm run dev
```
The frontend application will be available at `http://localhost:3000`.

## 🔑 Default Credentials

**App Login (Seed Data):**
- Email: `admin@example.com`
- Password: `password123` (or as configured in seed script)

**ThingsBoard:**
- URL: `http://localhost:8080`
- User: `tenant@thingsboard.org`
- Password: `tenant`

## 🛠️ Common Commands

**Backend Migration:**
```bash
alembic upgrade head
```

**Frontend Build:**
```bash
npm run build
```

---

## 🔌 ThingsBoard Integration Plan

This plan outlines how the Web Server (FastAPI) and Web UI (React) in the `Webserver` folder will integrate with ThingsBoard to interact with the ESP32 device.

### 1. System Architecture

The system follows a 3-tier architecture:

1.  **Device Layer (ESP32)**
    *   Connects to **ThingsBoard MQTT Broker** (running on port `1883`).
    *   **Telemetry**: Publishes sensor data (`temperature`, `humidity`, `smoke_level`, `motion`, etc.) to `v1/devices/me/telemetry`.
    *   **Control**: Subscribes to RPC commands (`v1/devices/me/rpc/request/+`) to receive actions like `setLight`, `setBuzzer`, `setServo`.

2.  **Platform Layer (ThingsBoard)**
    *   Acts as the central message broker and device manager.
    *   Stores telemetry data.
    *   Provides REST API for the Backend to query data and send commands.

3.  **Application Layer**
    *   **Backend (`smart-home-be`)**: Acts as a bridge between the User and ThingsBoard.
        *   Authenticates with ThingsBoard API using a Tenant/User account.
        *   Exposes endpoints for the Frontend.
    *   **Frontend (`smart-home-fe`)**: Provides the user interface.
        *   Displays real-time status (Temp, Humidity, Alerts).
        *   Sends control commands (Toggle Light, Open Door).

### 2. Integration Data Flow

#### A. Monitoring Flow (Data Retrieval)
1.  **ESP32** reads sensors -> Publishes to **ThingsBoard** (MQTT).
2.  **Frontend** polls (or uses WebSocket) **Backend** `/api/telemetry` endpoint.
3.  **Backend** calls **ThingsBoard API** (`/api/plugins/telemetry/...`) to get latest values.
4.  **Backend** returns JSON data to **Frontend**.
5.  **Frontend** updates the UI (Charts, Status Badges).

#### B. Control Flow (Action Execution)
1.  User clicks "Turn On Light" in **Frontend**.
2.  **Frontend** sends POST to **Backend** `/api/control/light`.
3.  **Backend** validates request (User permissions).
4.  **Backend** sends RPC command to **ThingsBoard API** (`/api/plugins/rpc/oneway/{deviceId}`).
    *   Payload: `{"method": "setLight", "params": true}`
5.  **ThingsBoard** forwards message to **ESP32** (MQTT).
6.  **ESP32** executes `setLight(true)` and toggles the relay.

### 3. Implementation Plan

#### Step 1: Backend Configuration (`smart-home-be`)
*   **Action**: Create/Update `.env` file.
*   **Variables Needed**:
    ```ini
    # ThingsBoard Settings
    TB_BASE_URL=http://localhost:8080
    TB_USERNAME=tenant@thingsboard.org
    TB_PASSWORD=tenant
    TB_DEVICE_ID=YOUR_ESP32_DEVICE_UUID  # From ThingsBoard Device Details
    ```

#### Step 2: Backend Service Implementation
*   **Action**: Create `app/services/thingsboard_service.py`.
*   **Responsibilities**:
    *   `login()`: Authenticate and get JWT token from ThingsBoard.
    *   `get_telemetry(device_id)`: Fetch `temperature`, `humidity`, `smoke_level`, etc.
    *   `send_rpc(device_id, method, params)`: Send commands to ESP32.

#### Step 3: Backend API Endpoints
*   **Action**: Update `app/main.py` or new router.
*   **New Endpoints**:
    *   `GET /api/device/status`: Returns consolidated status of the home.
    *   `POST /api/device/control`: Generic endpoint for RPC commands.

#### Step 4: Frontend Dashboard (`smart-home-fe`)
*   **Action**: Create new Dashboard Component.
*   **Features**:
    *   **Sensor Cards**: Display Temperature, Humidity, Smoke Level.
    *   **Control Panel**:
        *   Switch for Light.
        *   Switch for Buzzer.
        *   Slider/Buttons for Servo (Door).
    *   **Alerts**: Visual indicator for Smoke/Fire/Motion detection.

### 4. Required RPC Methods (ESP32 Contract)
Based on `src/main.cpp`, the ESP32 expects these RPC method names:

| Method Name | Params | Description |
| :--- | :--- | :--- |
| `setLight` | `boolean` | Turn light ON/OFF |
| `setBuzzer` | `boolean` | Turn buzzer ON/OFF |
| `setServo` | `integer` | Set servo angle (0-180) |
| `getStatus` | `null` | Request immediate telemetry update |

