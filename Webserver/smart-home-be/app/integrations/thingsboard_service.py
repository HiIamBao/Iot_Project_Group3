"""
ThingsBoard Integration Service

This service handles communication with ThingsBoard IoT platform:
- Authentication (JWT token management)
- Fetching device telemetry data
- Sending RPC commands to devices
"""

import httpx
from datetime import datetime
from loguru import logger
from typing import Dict, Any, Optional, List
from app.core.config import get_settings

settings = get_settings()


class ThingsBoardError(Exception):
    """Custom exception for ThingsBoard API errors"""
    pass


class ThingsBoardService:
    """
    Service for interacting with ThingsBoard REST API.
    
    Usage:
        tb_service = get_thingsboard_service()
        telemetry = await tb_service.get_latest_telemetry(device_id)
        await tb_service.send_rpc_command(device_id, "setLight", True)
    """
    
    def __init__(self):
        self.base_url = settings.thingsboard_url.rstrip('/')
        self.username = settings.thingsboard_username
        self.password = settings.thingsboard_password
        self.default_device_id = settings.thingsboard_device_id
        self._token: Optional[str] = None
        self._token_expires_at: float = 0
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client"""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=settings.thingsboard_timeout)
        return self._client
    
    async def close(self):
        """Close the HTTP client"""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def _ensure_authenticated(self) -> None:
        """Ensure we have a valid token, login if needed"""
        now = datetime.now().timestamp()
        margin = settings.thingsboard_token_refresh_margin
        
        if not self._token or now >= (self._token_expires_at - margin):
            await self._login()
    
    async def _login(self) -> None:
        """Authenticate with ThingsBoard and get JWT token"""
        client = await self._get_client()
        
        try:
            response = await client.post(
                f"{self.base_url}/api/auth/login",
                json={"username": self.username, "password": self.password}
            )
            
            if response.status_code == 200:
                data = response.json()
                self._token = data.get("token")
                # ThingsBoard tokens typically expire in 9000 seconds (2.5 hours)
                # We'll assume 2 hours to be safe
                self._token_expires_at = datetime.now().timestamp() + (2 * 60 * 60)
                logger.info("Successfully authenticated with ThingsBoard")
            else:
                logger.error(f"ThingsBoard login failed: {response.status_code} - {response.text}")
                raise ThingsBoardError(f"Authentication failed: {response.status_code}")
                
        except httpx.RequestError as e:
            logger.error(f"ThingsBoard connection error: {str(e)}")
            raise ThingsBoardError(f"Connection error: {str(e)}")
    
    async def _get_headers(self) -> Dict[str, str]:
        """Get authorization headers"""
        await self._ensure_authenticated()
        return {
            "Content-Type": "application/json",
            "X-Authorization": f"Bearer {self._token}"
        }
    
    async def get_latest_telemetry(
        self, 
        device_id: Optional[str] = None,
        keys: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get latest telemetry values for a device.
        
        Args:
            device_id: ThingsBoard device UUID. Uses default if not provided.
            keys: Comma-separated list of telemetry keys (e.g., "temperature,humidity")
        
        Returns:
            Dict with telemetry data, e.g.:
            {
                "temperature": [{"ts": 1234567890, "value": "25.5"}],
                "humidity": [{"ts": 1234567890, "value": "60"}]
            }
        """
        device_id = device_id or self.default_device_id
        if not device_id:
            raise ThingsBoardError("No device ID provided")
        
        client = await self._get_client()
        headers = await self._get_headers()
        
        url = f"{self.base_url}/api/plugins/telemetry/DEVICE/{device_id}/values/timeseries"
        if keys:
            url += f"?keys={keys}"
        
        try:
            response = await client.get(url, headers=headers)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to fetch telemetry: {response.status_code} - {response.text}")
                raise ThingsBoardError(f"Failed to fetch telemetry: {response.status_code}")
                
        except httpx.RequestError as e:
            logger.error(f"Telemetry request error: {str(e)}")
            raise ThingsBoardError(f"Request error: {str(e)}")
    
    async def get_telemetry_history(
        self,
        device_id: Optional[str] = None,
        keys: str = "temperature",
        start_ts: Optional[int] = None,
        end_ts: Optional[int] = None,
        limit: int = 100
    ) -> Dict[str, List[Dict]]:
        """
        Get historical telemetry data for charting.
        
        Args:
            device_id: ThingsBoard device UUID
            keys: Comma-separated telemetry keys
            start_ts: Start timestamp in milliseconds
            end_ts: End timestamp in milliseconds
            limit: Maximum number of data points
        
        Returns:
            Dict with arrays of historical values
        """
        device_id = device_id or self.default_device_id
        if not device_id:
            raise ThingsBoardError("No device ID provided")
        
        client = await self._get_client()
        headers = await self._get_headers()
        
        # Default to last 24 hours if not specified
        if end_ts is None:
            end_ts = int(datetime.now().timestamp() * 1000)
        if start_ts is None:
            start_ts = end_ts - (24 * 60 * 60 * 1000)  # 24 hours ago
        
        url = (
            f"{self.base_url}/api/plugins/telemetry/DEVICE/{device_id}/values/timeseries"
            f"?keys={keys}&startTs={start_ts}&endTs={end_ts}&limit={limit}"
        )
        
        try:
            response = await client.get(url, headers=headers)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to fetch history: {response.status_code}")
                raise ThingsBoardError(f"Failed to fetch history: {response.status_code}")
                
        except httpx.RequestError as e:
            raise ThingsBoardError(f"Request error: {str(e)}")
    
    async def send_rpc_command(
        self,
        method: str,
        params: Any,
        device_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send a one-way RPC command to a device.
        
        Args:
            method: RPC method name (e.g., "setLight", "setBuzzer", "setServo")
            params: Parameters for the method (e.g., True, False, 90)
            device_id: ThingsBoard device UUID
        
        Returns:
            Success response dict
        """
        device_id = device_id or self.default_device_id
        if not device_id:
            raise ThingsBoardError("No device ID provided")
        
        client = await self._get_client()
        headers = await self._get_headers()
        
        url = f"{self.base_url}/api/plugins/rpc/oneway/{device_id}"
        payload = {
            "method": method,
            "params": params
        }
        
        try:
            response = await client.post(url, json=payload, headers=headers)
            
            if response.status_code == 200:
                logger.info(f"RPC command sent: {method}({params})")
                return {"success": True, "method": method, "params": params}
            else:
                # ThingsBoard can return 409 (Conflict) if the device is not connected/available for RPC
                # or if there is a concurrent/invalid RPC state. Provide a clearer error to the caller.
                logger.error(f"RPC command failed: {response.status_code} - {response.text}")
                if response.status_code == 409:
                    raise ThingsBoardError(
                        "RPC failed: 409 (device not connected or RPC conflict). "
                        "Please ensure the IoT device is online in ThingsBoard."
                    )
                raise ThingsBoardError(f"RPC failed: {response.status_code}")
                
        except httpx.RequestError as e:
            raise ThingsBoardError(f"Request error: {str(e)}")
    
    # Convenience methods for common RPC commands
    async def set_light(self, state: bool, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Turn light on or off"""
        return await self.send_rpc_command("setLight", state, device_id)
    
    async def set_buzzer(self, state: bool, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Turn buzzer on or off"""
        return await self.send_rpc_command("setBuzzer", state, device_id)
    
    async def set_servo(self, angle: int, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Set servo angle (0-180)"""
        angle = max(0, min(180, angle))  # Clamp to valid range
        return await self.send_rpc_command("setServo", angle, device_id)
    
    async def get_device_status(self, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Request current status from device via two-way RPC"""
        return await self.send_rpc_command("getStatus", None, device_id)


# Singleton instance
_service_instance: Optional[ThingsBoardService] = None


def get_thingsboard_service() -> ThingsBoardService:
    """Get the singleton ThingsBoard service instance"""
    global _service_instance
    if _service_instance is None:
        _service_instance = ThingsBoardService()
    return _service_instance
