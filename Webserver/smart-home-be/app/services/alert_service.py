"""Alert evaluation + creation.

We generate alerts server-side by pulling telemetry from ThingsBoard.
We deduplicate active alerts to avoid spam.

Resolution policy (implemented):
- Create/update active alerts when abnormal conditions are detected.
- Auto-resolve SMOKE and FIRE alerts when telemetry returns to normal.
- MOTION is treated as an event-like alert (active for a short time; here we just create/update).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from google.cloud.firestore_v1.base_client import BaseClient
from loguru import logger

from app.repositories.alert_repository import AlertRepository
from app.services.device_service import DeviceService
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError


# Match ESP32 thresholds in src/main.cpp
SMOKE_WARNING = 300
SMOKE_DANGER = 500
SMOKE_CRITICAL = 700


class AlertService:
    def __init__(self, db: BaseClient):
        self.db = db
        self.repo = AlertRepository(db)
        self.device_service = DeviceService(db)

    def _smoke_severity(self, smoke_level: float) -> Optional[str]:
        if smoke_level >= SMOKE_CRITICAL:
            return "CRITICAL"
        if smoke_level >= SMOKE_DANGER:
            return "DANGER"
        if smoke_level >= SMOKE_WARNING:
            return "WARNING"
        return None

    async def evaluate_room(self, home_id: int, room_id: int, device_id: str) -> None:
        tb = get_thingsboard_service()
        from app.routers.telemetry import transform_telemetry

        try:
            raw = await tb.get_latest_telemetry(device_id)
            telemetry = transform_telemetry(raw).model_dump()
        except ThingsBoardError as e:
            logger.debug(f"Alert eval: failed to fetch telemetry for device {device_id}: {e}")
            return

        # SMOKE
        smoke = telemetry.get("smoke")
        if smoke is not None:
            sev = self._smoke_severity(float(smoke))
            if sev:
                await self.repo.upsert_active_dedup(
                    home_id=home_id,
                    room_id=room_id,
                    device_id=device_id,
                    alert_type="SMOKE",
                    severity=sev,
                    message=f"Smoke level {int(smoke)} in room {room_id}",
                    raw=telemetry,
                    cooldown_seconds=60,
                )
            else:
                # auto-resolve any active smoke alerts for this room
                await self._auto_resolve(home_id, room_id, "SMOKE")

        # FIRE
        fire = telemetry.get("fire")
        if fire is True:
            await self.repo.upsert_active_dedup(
                home_id=home_id,
                room_id=room_id,
                device_id=device_id,
                alert_type="FIRE",
                severity="CRITICAL",
                message=f"Fire detected in room {room_id}",
                raw=telemetry,
                cooldown_seconds=30,
            )
        elif fire is False:
            await self._auto_resolve(home_id, room_id, "FIRE")

        # MOTION (event-ish)
        motion = telemetry.get("motion")
        if motion is True:
            await self.repo.upsert_active_dedup(
                home_id=home_id,
                room_id=room_id,
                device_id=device_id,
                alert_type="MOTION",
                severity="INFO",
                message=f"Motion detected in room {room_id}",
                raw=telemetry,
                cooldown_seconds=15,
            )

    async def _auto_resolve(self, home_id: int, room_id: int, alert_type: str) -> None:
        # Resolve by querying active alert and updating status.
        q = (
            self.db.collection(AlertRepository.COLLECTION)
            .where("home_id", "==", home_id)
            .where("room_id", "==", room_id)
            .where("type", "==", alert_type)
            .where("status", "==", "active")
        )
        for doc in q.stream():
            doc.reference.update({"status": "resolved", "last_updated": datetime.utcnow()})

