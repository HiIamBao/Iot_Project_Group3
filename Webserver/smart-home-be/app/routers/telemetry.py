"""
Telemetry Router - ThingsBoard IoT Integration

This router provides endpoints for:
- Fetching real-time telemetry data from ThingsBoard
- Fetching historical telemetry for charts
- Controlling devices via RPC commands (light on/off, door control)

All telemetry data comes directly from ThingsBoard - no local storage.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, status, Query
from pydantic import BaseModel, Field

from app.dependencies import DatabaseSession, CurrentUser
from app.services.room_service import RoomService
from app.services.device_service import DeviceService
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError
from app.services.servo_state import should_send_servo_command

router = APIRouter(prefix="/telemetry", tags=["Telemetry"])


# ==========================================
# Response Schemas
# ==========================================

class TelemetryValue(BaseModel):
    """Single telemetry data point"""
    ts: int = Field(..., description="Timestamp in milliseconds")
    value: Any = Field(..., description="Telemetry value")


class CurrentTelemetryResponse(BaseModel):
    """Current telemetry data for a device"""
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    motion: Optional[bool] = None
    door: Optional[str] = None  # 'open' or 'closed'
    light: Optional[str] = None  # 'on' or 'off'
    buzzer: Optional[str] = None  # 'on' or 'off'
    servo_angle: Optional[int] = None  # 0-180 degrees
    fire: Optional[bool] = None
    smoke: Optional[float] = None
    smoke_status: Optional[str] = None  # 'NORMAL', 'WARNING', 'DANGER', 'CRITICAL'
    last_updated: Optional[datetime] = None


class TelemetryHistoryPoint(BaseModel):
    """Single point in telemetry history"""
    timestamp: int
    value: float


class TelemetryHistoryResponse(BaseModel):
    """Historical telemetry data"""
    metric: str
    data: List[TelemetryHistoryPoint]


class RoomWithTelemetryResponse(BaseModel):
    """Room data with current telemetry"""
    id: int
    name: str
    description: Optional[str] = None
    home_id: int
    device: Optional[Dict[str, Any]] = None
    telemetry: Optional[CurrentTelemetryResponse] = None


class LightControlRequest(BaseModel):
    """Request body for light control"""
    state: str = Field(..., pattern="^(on|off)$", description="Light state: 'on' or 'off'")


class LightControlResponse(BaseModel):
    """Response for light control"""
    success: bool
    message: str
    requested_state: str


# ==========================================
# Helper Functions
# ==========================================

def parse_telemetry_value(value: str) -> Any:
    """Parse telemetry value from string to appropriate type"""
    # Try boolean
    if value.lower() in ('true', 'false'):
        return value.lower() == 'true'
    
    # Try integer
    try:
        return int(value)
    except ValueError:
        pass
    
    # Try float
    try:
        return float(value)
    except ValueError:
        pass
    
    # Return as string (for 'on'/'off', 'open'/'closed')
    return value


def transform_telemetry(raw_data: Dict[str, List[Dict]]) -> CurrentTelemetryResponse:
    """
    Transform raw ThingsBoard telemetry to our response format.
    
    ThingsBoard format (from ESP32):
    {
        "temperature": [{"ts": 123456789, "value": "25.5"}],
        "humidity": [{"ts": 123456789, "value": "60"}],
        "smoke_level": [{"ts": 123456789, "value": "150"}],
        "smoke_status": [{"ts": 123456789, "value": "NORMAL"}],
        "flame_status": [{"ts": 123456789, "value": "NO_FLAME"}],
        "light_status": [{"ts": 123456789, "value": "ON"}],
        "buzzer_status": [{"ts": 123456789, "value": "OFF"}],
        "motion_status": [{"ts": 123456789, "value": "NO_MOTION"}],
        "servo_angle": [{"ts": 123456789, "value": "0"}]
    }
    
    Our format:
    {
        "temperature": 25.5,
        "humidity": 60,
        "smoke": 150,
        "smoke_status": "NORMAL",
        "fire": false,
        "light": "on",
        "buzzer": "off",
        "motion": false,
        "servo_angle": 0,
        "door": "closed"
    }
    """
    result = CurrentTelemetryResponse()
    latest_ts = None
    
    for key, values in raw_data.items():
        if not values:
            continue
        
        # Get the latest value (first in array)
        latest = values[0]
        parsed_value = parse_telemetry_value(str(latest.get('value', '')))
        ts = latest.get('ts', 0)
        
        # Track latest timestamp
        if latest_ts is None or ts > latest_ts:
            latest_ts = ts
        
        # Map to our response fields
        key_lower = key.lower()
        
        # Temperature & Humidity
        if key_lower == 'temperature':
            result.temperature = float(parsed_value) if parsed_value else None
        elif key_lower == 'humidity':
            result.humidity = float(parsed_value) if parsed_value else None
        
        # Motion sensor (handle both formats)
        elif key_lower == 'motion':
            result.motion = bool(parsed_value) if parsed_value is not None else None
        elif key_lower == 'motion_status':
            # ESP32 sends "MOTION_DETECTED" or "NO_MOTION"
            result.motion = str(parsed_value).upper() == 'MOTION_DETECTED'
        
        # Door status (handle both formats)
        elif key_lower == 'door':
            result.door = str(parsed_value).lower() if parsed_value else None
        
        # Servo angle - also derive door status from it
        elif key_lower == 'servo_angle':
            try:
                angle = int(parsed_value)
                result.servo_angle = angle
                # Derive door status: 0 = closed, >0 = open
                result.door = 'open' if angle > 0 else 'closed'
            except (ValueError, TypeError):
                pass
        
        # Light control (handle both formats)
        elif key_lower == 'light':
            result.light = str(parsed_value).lower() if parsed_value else None
        elif key_lower == 'light_status':
            # ESP32 sends "ON" or "OFF"
            result.light = 'on' if str(parsed_value).upper() == 'ON' else 'off'
        
        # Buzzer control
        elif key_lower == 'buzzer_status':
            # ESP32 sends "ON" or "OFF"
            result.buzzer = 'on' if str(parsed_value).upper() == 'ON' else 'off'
        
        # Fire/Flame detection (handle both formats)
        elif key_lower == 'fire':
            result.fire = bool(parsed_value) if parsed_value is not None else None
        elif key_lower == 'flame_status':
            # ESP32 sends "FLAME_DETECTED" or "NO_FLAME"
            result.fire = str(parsed_value).upper() == 'FLAME_DETECTED'
        
        # Smoke sensor (handle both formats)
        elif key_lower == 'smoke':
            result.smoke = float(parsed_value) if parsed_value else None
        elif key_lower == 'smoke_level':
            result.smoke = float(parsed_value) if parsed_value else None
        elif key_lower == 'smoke_status':
            # ESP32 sends "NORMAL", "WARNING", "DANGER", "CRITICAL"
            result.smoke_status = str(parsed_value).upper() if parsed_value else None
    
    # Set last updated timestamp
    if latest_ts:
        result.last_updated = datetime.fromtimestamp(latest_ts / 1000)
    
    return result


# ==========================================
# Endpoints
# ==========================================

@router.get("/rooms/{room_id}/current", response_model=CurrentTelemetryResponse)
async def get_room_current_telemetry(
    room_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Get current telemetry data for a room's device.
    
    Returns the latest sensor readings from ThingsBoard:
    - temperature (°C)
    - humidity (%)
    - motion (boolean)
    - door (open/closed)
    - light (on/off)
    - fire (boolean)
    - smoke (raw sensor value)
    
    User must own the home that contains this room.
    """
    # Verify home access (owner OR member)
    room_service = RoomService(db)
    await room_service.verify_home_access(room_id, current_user.id)
    
    # Get device for this room
    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No device linked to this room"
        )
    
    # Fetch telemetry from ThingsBoard
    tb_service = get_thingsboard_service()
    
    try:
        raw_telemetry = await tb_service.get_latest_telemetry(device.device_id)
        telemetry = transform_telemetry(raw_telemetry)
        return telemetry
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to fetch telemetry: {str(e)}"
        )


@router.get("/rooms/{room_id}/history", response_model=TelemetryHistoryResponse)
async def get_room_telemetry_history(
    room_id: int,
    current_user: CurrentUser,
    db: DatabaseSession,
    metric: str = Query(..., description="Metric to fetch: temperature, humidity, smoke"),
    hours: int = Query(24, ge=1, le=168, description="Hours of history (1-168)")
):
    """
    Get historical telemetry data for charting.
    
    - **metric**: Which metric to fetch (temperature, humidity, smoke)
    - **hours**: How many hours of history (default: 24, max: 168 = 7 days)
    
    Returns array of {timestamp, value} points for charting.
    """
    # Verify home access (owner OR member)
    room_service = RoomService(db)
    await room_service.verify_home_access(room_id, current_user.id)
    
    # Get device for this room
    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No device linked to this room"
        )
    
    # Calculate time range
    end_ts = int(datetime.now().timestamp() * 1000)
    start_ts = int((datetime.now() - timedelta(hours=hours)).timestamp() * 1000)
    
    # Fetch from ThingsBoard
    tb_service = get_thingsboard_service()
    
    try:
        raw_history = await tb_service.get_telemetry_history(
            device_id=device.device_id,
            start_ts=start_ts,
            end_ts=end_ts,
            keys=metric,
            limit=500  # Reasonable limit for charting
        )
        
        # Transform to response format
        data_points = []
        if metric in raw_history:
            for point in raw_history[metric]:
                try:
                    value = float(point.get('value', 0))
                    data_points.append(TelemetryHistoryPoint(
                        timestamp=point.get('ts', 0),
                        value=value
                    ))
                except (ValueError, TypeError):
                    continue
        
        # Sort by timestamp (oldest first for charts)
        data_points.sort(key=lambda x: x.timestamp)
        
        return TelemetryHistoryResponse(metric=metric, data=data_points)
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to fetch history: {str(e)}"
        )


@router.post("/rooms/{room_id}/light", response_model=LightControlResponse)
async def control_room_light(
    room_id: int,
    request: LightControlRequest,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Control the light in a room via RPC command.
    
    Sends an RPC command to the ESP32 device through ThingsBoard.
    The device will update its actual state via telemetry.
    
    - **state**: 'on' or 'off'
    """
    # Verify home access (owner OR member)
    room_service = RoomService(db)
    await room_service.verify_home_access(room_id, current_user.id)
    
    # Get device for this room
    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No device linked to this room"
        )
    
    # Send RPC command to ThingsBoard
    tb_service = get_thingsboard_service()
    
    try:
        await tb_service.set_light(request.state == 'on', device.device_id)
        
        return LightControlResponse(
            success=True,
            message=f"Light command sent successfully",
            requested_state=request.state
        )
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to send command: {str(e)}"
        )


# ==========================================
# Buzzer Control Endpoint
# ==========================================

class BuzzerControlRequest(BaseModel):
    """Request body for buzzer control"""
    state: str = Field(..., pattern="^(on|off)$", description="Buzzer state: 'on' or 'off'")


class BuzzerControlResponse(BaseModel):
    """Response for buzzer control"""
    success: bool
    message: str
    requested_state: str


@router.post("/rooms/{room_id}/buzzer", response_model=BuzzerControlResponse)
async def control_room_buzzer(
    room_id: int,
    request: BuzzerControlRequest,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Control the buzzer in a room.
    
    Sends an RPC command to the ESP32 device via ThingsBoard.
    
    - **state**: 'on' or 'off'
    """
    # Verify home access (owner OR member)
    room_service = RoomService(db)
    await room_service.verify_home_access(room_id, current_user.id)
    
    # Get device for this room
    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No device linked to this room"
        )
    
    # Send RPC command to ThingsBoard
    tb_service = get_thingsboard_service()
    
    try:
        await tb_service.set_buzzer(request.state == 'on', device.device_id)
        
        return BuzzerControlResponse(
            success=True,
            message=f"Buzzer command sent successfully",
            requested_state=request.state
        )
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to send command: {str(e)}"
        )


# ==========================================
# Servo Control Endpoint
# ==========================================

class ServoControlRequest(BaseModel):
    """Request body for servo control"""
    angle: int = Field(..., ge=0, le=180, description="Servo angle: 0-180 degrees")


class ServoControlResponse(BaseModel):
    """Response for servo control"""
    success: bool
    message: str
    requested_angle: int


@router.post("/rooms/{room_id}/servo", response_model=ServoControlResponse)
async def control_room_servo(
    room_id: int,
    request: ServoControlRequest,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Control the servo motor (door) in a room.
    
    Sends an RPC command to the ESP32 device via ThingsBoard.
    
    - **angle**: 0-180 degrees (0=closed, 90=half, 180=open)
    """
    # Verify home access (owner OR member)
    room_service = RoomService(db)
    await room_service.verify_home_access(room_id, current_user.id)
    
    # Get device for this room
    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No device linked to this room"
        )
    
    # Send RPC command to ThingsBoard
    tb_service = get_thingsboard_service()
    
    try:
        # Safeguard: avoid spamming the same servo angle repeatedly (UI slider + polling/refresh can
        # sometimes cause duplicate requests).
        if should_send_servo_command(device.device_id, request.angle, min_interval_seconds=1.0):
            await tb_service.set_servo(request.angle, device.device_id)

        return ServoControlResponse(
            success=True,
            message=f"Servo set to {request.angle}°",
            requested_angle=request.angle
        )
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to send command: {str(e)}"
        )


@router.get("/homes/{home_id}/rooms-with-telemetry", response_model=List[RoomWithTelemetryResponse])
async def get_rooms_with_telemetry(
    home_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Get all rooms in a home with their current telemetry data.
    
    This is the main endpoint for the dashboard - returns all rooms
    with their devices and latest sensor readings in a single call.
    
    Optimized for dashboard: fetches telemetry for all devices in parallel.
    """
    from app.services.home_service import HomeService
    import asyncio
    
    # Verify home access (owner OR member)
    from app.services.home_access_control import verify_home_access

    await verify_home_access(home_id, current_user.id, db)
    
    # Get all rooms for this home
    room_service = RoomService(db)
    rooms = await room_service.list_home_rooms(home_id)
    
    # Get devices for all rooms
    device_service = DeviceService(db)
    tb_service = get_thingsboard_service()
    
    async def get_room_with_telemetry(room) -> RoomWithTelemetryResponse:
        """Fetch telemetry for a single room"""
        device = await device_service.get_room_device(room.id)
        telemetry = None
        device_dict = None
        
        if device:
            device_dict = {
                "id": device.id,
                "name": device.name,
                "device_id": device.device_id,
                "device_type": device.device_type,
                "is_active": device.is_active
            }
            
            try:
                raw_telemetry = await tb_service.get_latest_telemetry(device.device_id)
                telemetry = transform_telemetry(raw_telemetry)
            except ThingsBoardError:
                # Device might be offline, continue without telemetry
                pass
        
        return RoomWithTelemetryResponse(
            id=room.id,
            name=room.name,
            description=room.description,
            home_id=room.home_id,
            device=device_dict,
            telemetry=telemetry
        )
    
    # Fetch telemetry for all rooms in parallel
    results = await asyncio.gather(
        *[get_room_with_telemetry(room) for room in rooms],
        return_exceptions=True
    )
    
    # Filter out any exceptions
    valid_results = [r for r in results if isinstance(r, RoomWithTelemetryResponse)]
    
    return valid_results
