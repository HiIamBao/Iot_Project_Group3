"""Voice control router.

Accepts a speech transcript from the frontend and converts it into a door/servo command.
"""

from __future__ import annotations

import re
from time import monotonic
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import CurrentUser, DatabaseSession
from app.services.room_service import RoomService
from app.services.device_service import DeviceService
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError
from app.services.servo_state import should_send_servo_command

# NOTE: This router handles door (servo) voice control only.
# Dashboard voice control for light/buzzer uses app/routers/voice_device.py (same /voice prefix).
router = APIRouter(prefix="/voice", tags=["Voice"])


class VoiceDoorRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=500)


class VoiceDoorResponse(BaseModel):
    success: bool
    action: Literal["open", "close", "set_angle", "none"]
    angle: Optional[int] = None
    message: str
    transcript: str


_last_transcript: dict[tuple[int, str], float] = {}


def _parse_transcript(transcript: str) -> tuple[str, Optional[int], str]:
    """Return (action, angle, message)."""
    t = transcript.strip().lower()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()

    # optional: set angle
    m = re.search(r"(set|door) (?:to )?([0-9]{1,3}) (?:degree|degrees)?", t)
    if m:
        angle = int(m.group(2))
        angle = max(0, min(180, angle))
        return "set_angle", angle, f"Setting door to {angle}°"

    open_phrases = [
        "open door",
        "open the door",
        "door open",
        "open",
    ]
    close_phrases = [
        "close door",
        "close the door",
        "door closed",
        "door close",
        "close",
        "shut door",
        "shut the door",
        "shut",
    ]

    if any(p in t for p in open_phrases):
        return "open", 90, "Opening door"

    if any(p in t for p in close_phrases):
        return "close", 0, "Closing door"

    return "none", None, "Command not recognized"


@router.post("/rooms/{room_id}/door", response_model=VoiceDoorResponse)
async def voice_control_door(
    room_id: int,
    body: VoiceDoorRequest,
    current_user: CurrentUser,
    db: DatabaseSession,
):
    # Same authorization pattern as other room control endpoints
    room_service = RoomService(db)
    await room_service.verify_home_ownership(room_id, current_user.id)

    action, angle, msg = _parse_transcript(body.transcript)
    if action == "none":
        return VoiceDoorResponse(
            success=False,
            action="none",
            angle=None,
            message=msg,
            transcript=body.transcript,
        )

    # basic rate limit per room+transcript
    key = (room_id, body.transcript.strip().lower())
    now = monotonic()
    last = _last_transcript.get(key)
    if last and (now - last) < 2.0:
        return VoiceDoorResponse(
            success=True,
            action=action,  # treat as accepted but not resent
            angle=angle,
            message="Ignored duplicate voice command",
            transcript=body.transcript,
        )
    _last_transcript[key] = now

    device_service = DeviceService(db)
    device = await device_service.get_room_device(room_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No device linked to this room")

    # Dedup servo commands to prevent jitter/spam
    if angle is not None and not should_send_servo_command(device.device_id, angle, min_interval_seconds=1.0):
        return VoiceDoorResponse(
            success=True,
            action=action,
            angle=angle,
            message="Skipped duplicate servo command",
            transcript=body.transcript,
        )

    tb = get_thingsboard_service()
    try:
        await tb.set_servo(int(angle), device.device_id)
    except ThingsBoardError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    return VoiceDoorResponse(success=True, action=action, angle=angle, message=msg, transcript=body.transcript)

