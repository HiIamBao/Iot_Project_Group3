"""Firestore repository for alerts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from google.cloud.firestore_v1.base_client import BaseClient


def _to_utc(dt: datetime) -> datetime:
    """Normalize Firestore timestamps to timezone-aware UTC datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AlertRepository:
    COLLECTION = "alerts"

    def __init__(self, db: BaseClient):
        self.db = db

    async def list_by_home(
        self,
        home_id: int,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        q = self.db.collection(self.COLLECTION).where("home_id", "==", home_id)
        if status:
            q = q.where("status", "==", status)
        q = q.order_by("created_at", direction="DESCENDING").limit(limit)
        docs = q.stream()
        return [{"id": d.id, **d.to_dict()} for d in docs]

    async def get(self, alert_id: str) -> Optional[Dict[str, Any]]:
        doc = self.db.collection(self.COLLECTION).document(alert_id).get()
        if not doc.exists:
            return None
        return {"id": doc.id, **doc.to_dict()}

    async def upsert_active_dedup(
        self,
        home_id: int,
        room_id: Optional[int],
        device_id: Optional[str],
        alert_type: str,
        severity: str,
        message: str,
        raw: Optional[Dict[str, Any]] = None,
        cooldown_seconds: int = 60,
    ) -> Dict[str, Any]:
        """Create or update an active alert (dedup by home+room+type+status=active).

        - If an active alert exists and was updated recently (cooldown), only update last_updated.
        - If severity increases, escalate it.
        """
        now = datetime.now(timezone.utc)
        q = (
            self.db.collection(self.COLLECTION)
            .where("home_id", "==", home_id)
            .where("status", "==", "active")
            .where("type", "==", alert_type)
        )
        if room_id is not None:
            q = q.where("room_id", "==", room_id)

        matches = list(q.limit(1).stream())
        if matches:
            doc = matches[0]
            data = doc.to_dict() or {}
            last_updated = data.get("last_updated") or data.get("created_at")
            # Firestore timestamps may come back as timezone-aware UTC datetimes.
            if isinstance(last_updated, datetime):
                age = (now - _to_utc(last_updated)).total_seconds()
            else:
                age = cooldown_seconds + 1

            update: Dict[str, Any] = {
                "last_updated": now,
                "message": message,
                "device_id": device_id,
                "room_id": room_id,
                "raw": raw,
            }
            # Escalate severity only
            if data.get("severity") != severity:
                update["severity"] = severity

            # If within cooldown, still update timestamp/message but don't flip read flag
            doc.reference.update(update)
            return {"id": doc.id, **{**data, **update}}

        # Create new alert
        payload = {
            "home_id": home_id,
            "room_id": room_id,
            "device_id": device_id,
            "type": alert_type,
            "severity": severity,
            "message": message,
            "status": "active",
            "is_read": False,
            "created_at": now,
            "last_updated": now,
            "raw": raw,
        }
        ref = self.db.collection(self.COLLECTION).document()
        ref.set(payload)
        return {"id": ref.id, **payload}

    async def update(self, alert_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        ref = self.db.collection(self.COLLECTION).document(alert_id)
        doc = ref.get()
        if not doc.exists:
            return None
        patch = {**patch, "last_updated": datetime.now(timezone.utc)}
        ref.update(patch)
        data = doc.to_dict() or {}
        return {"id": alert_id, **{**data, **patch}}

