"""Background loop that evaluates alert conditions for all rooms/devices.

Runs at a low frequency to avoid excessive polling.
Reuses ThingsBoard telemetry pull via AlertService.
"""

from __future__ import annotations

import asyncio
from loguru import logger
from google.cloud.firestore_v1.base_client import BaseClient

from app.services.alert_service import AlertService
from app.services.room_service import RoomService
from app.services.device_service import DeviceService


ALERT_EVALUATION_INTERVAL = 10  # seconds


async def run_alert_evaluation_loop(db: BaseClient):
    logger.info(f"Starting alert evaluation loop (interval: {ALERT_EVALUATION_INTERVAL}s)")

    alert_service = AlertService(db)
    room_service = RoomService(db)
    device_service = DeviceService(db)

    while True:
        try:
            # Evaluate all rooms. (Optimization later: only homes with devices, parallel fetch, etc.)
            rooms = await room_service.list_all_rooms()
            for room in rooms:
                device = await device_service.get_room_device(room.id)
                if not device:
                    continue
                await alert_service.evaluate_room(room.home_id, room.id, device.device_id)
        except Exception as e:
            logger.error(f"Error in alert evaluation loop: {e}")

        await asyncio.sleep(ALERT_EVALUATION_INTERVAL)

