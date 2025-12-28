"""
Device Control Router

Provides API endpoints for:
- GET /api/device/status: Get current device telemetry
- POST /api/device/control: Send control commands via ThingsBoard RPC
"""

from typing import Any, Optional, Dict
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError

router = APIRouter(prefix="/api/device", tags=["Device Control"])


# ==========================================
# Request/Response Schemas
# ==========================================

class DeviceStatusResponse(BaseModel):
    """Response model for device status"""
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    smoke_level: Optional[int] = None
    smoke_status: Optional[str] = None
    flame_status: Optional[str] = None
    motion_status: Optional[str] = None
    light_status: Optional[str] = None
    buzzer_status: Optional[str] = None
    servo_angle: Optional[int] = None
    last_updated: Optional[str] = None


class ControlRequest(BaseModel):
    """Request model for device control"""
    method: str = Field(..., description="RPC method name: setLight, setBuzzer, setServo, getStatus")
    params: Any = Field(..., description="Parameters for the method (e.g., true, false, 90)")
    device_id: Optional[str] = Field(None, description="Optional device ID, uses default if not provided")


class ControlResponse(BaseModel):
    """Response model for control commands"""
    success: bool
    method: str
    params: Any
    message: str = "Command sent successfully"


class LightControlRequest(BaseModel):
    """Request model for light control shorthand"""
    state: bool = Field(..., description="True = ON, False = OFF")


class BuzzerControlRequest(BaseModel):
    """Request model for buzzer control shorthand"""
    state: bool = Field(..., description="True = ON, False = OFF")


class ServoControlRequest(BaseModel):
    """Request model for servo control shorthand"""
    angle: int = Field(..., ge=0, le=180, description="Servo angle (0-180)")


# ==========================================
# Helper Functions
# ==========================================

def parse_telemetry_value(raw_value: str) -> Any:
    """Parse telemetry value from string to appropriate type"""
    if raw_value.lower() in ('true', 'false'):
        return raw_value.lower() == 'true'
    try:
        if '.' in raw_value:
            return float(raw_value)
        return int(raw_value)
    except ValueError:
        return raw_value


def extract_latest_value(telemetry_data: dict, key: str) -> Any:
    """Extract the latest value for a telemetry key"""
    values = telemetry_data.get(key, [])
    if values and len(values) > 0:
        return parse_telemetry_value(str(values[0].get('value', '')))
    return None


# ==========================================
# Endpoints
# ==========================================

@router.get("/status", response_model=DeviceStatusResponse)
async def get_device_status(device_id: Optional[str] = None):
    """
    Get current device status/telemetry.
    
    Returns the latest sensor readings:
    - temperature, humidity (environment)
    - smoke_level, smoke_status, flame_status (fire detection)
    - motion_status (security)
    - light_status, buzzer_status, servo_angle (actuators)
    """
    tb_service = get_thingsboard_service()
    
    try:
        # Fetch all telemetry keys
        keys = "temperature,humidity,smoke_level,smoke_status,flame_status,motion_status,light_status,buzzer_status,servo_angle"
        raw_data = await tb_service.get_latest_telemetry(device_id, keys=keys)
        
        # Parse telemetry into response
        response = DeviceStatusResponse(
            temperature=extract_latest_value(raw_data, 'temperature'),
            humidity=extract_latest_value(raw_data, 'humidity'),
            smoke_level=extract_latest_value(raw_data, 'smoke_level'),
            smoke_status=extract_latest_value(raw_data, 'smoke_status'),
            flame_status=extract_latest_value(raw_data, 'flame_status'),
            motion_status=extract_latest_value(raw_data, 'motion_status'),
            light_status=extract_latest_value(raw_data, 'light_status'),
            buzzer_status=extract_latest_value(raw_data, 'buzzer_status'),
            servo_angle=extract_latest_value(raw_data, 'servo_angle'),
        )
        
        return response
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to fetch device status: {str(e)}"
        )


@router.post("/control", response_model=ControlResponse)
async def control_device(request: ControlRequest):
    """
    Send a control command to the device via ThingsBoard RPC.
    
    Supported methods:
    - setLight (params: boolean)
    - setBuzzer (params: boolean)
    - setServo (params: integer 0-180)
    - getStatus (params: null)
    """
    tb_service = get_thingsboard_service()
    
    try:
        result = await tb_service.send_rpc_command(
            method=request.method,
            params=request.params,
            device_id=request.device_id
        )
        
        return ControlResponse(
            success=True,
            method=request.method,
            params=request.params,
            message="Command sent successfully"
        )
        
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to send command: {str(e)}"
        )


# ==========================================
# Shorthand Endpoints for Common Controls
# ==========================================

@router.post("/light", response_model=ControlResponse)
async def control_light(request: LightControlRequest, device_id: Optional[str] = None):
    """Turn light on or off"""
    tb_service = get_thingsboard_service()
    
    try:
        await tb_service.set_light(request.state, device_id)
        return ControlResponse(
            success=True,
            method="setLight",
            params=request.state,
            message=f"Light turned {'ON' if request.state else 'OFF'}"
        )
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )


@router.post("/buzzer", response_model=ControlResponse)
async def control_buzzer(request: BuzzerControlRequest, device_id: Optional[str] = None):
    """Turn buzzer on or off"""
    tb_service = get_thingsboard_service()
    
    try:
        await tb_service.set_buzzer(request.state, device_id)
        return ControlResponse(
            success=True,
            method="setBuzzer",
            params=request.state,
            message=f"Buzzer turned {'ON' if request.state else 'OFF'}"
        )
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )


@router.post("/servo", response_model=ControlResponse)
async def control_servo(request: ServoControlRequest, device_id: Optional[str] = None):
    """Set servo angle (door control)"""
    tb_service = get_thingsboard_service()
    
    try:
        await tb_service.set_servo(request.angle, device_id)
        return ControlResponse(
            success=True,
            method="setServo",
            params=request.angle,
            message=f"Servo set to {request.angle}°"
        )
    except ThingsBoardError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )
