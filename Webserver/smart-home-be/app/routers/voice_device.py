"""Voice device command endpoint for Dashboard voice control."""

from __future__ import annotations

import re
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.dependencies import CurrentUser, DatabaseSession
from app.services.home_service import HomeService
from app.services.room_service import RoomService
from app.services.device_service import DeviceService
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError

router = APIRouter(prefix="/voice", tags=["Voice"])


class VoiceDeviceRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=500)


class VoiceDeviceResponse(BaseModel):
    success: bool
    device: Literal["light", "buzzer"] | None = None
    state: Literal["on", "off"] | None = None
    room_id: int | None = None
    room_name: str | None = None
    message: str


_last_cmd: dict[tuple[int, int, str], float] = {}


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _parse(transcript: str):
    t = _norm(transcript)

    # state
    state = None
    if any(p in t for p in ["turn on", "switch on"]):
        state = "on"
    if any(p in t for p in ["turn off", "switch off"]):
        state = "off"

    if not state:
        return None

    # device
    device = None
    if "light" in t:
        device = "light"
    if "buzzer" in t or "bell" in t:
        device = "buzzer"

    if not device:
        return None

    # room phrase: "in {room}"
    m = re.search(r" in (.+)$", t)
    if not m:
        return None
    room_phrase = _norm(m.group(1))

    return device, state, room_phrase


def _room_key(name: str) -> str:
    # remove spaces to allow "livingroom" == "living room"
    return _norm(name).replace(" ", "")


@router.post("/homes/{home_id}/device-command", response_model=VoiceDeviceResponse)
async def voice_device_command(
    home_id: int,
    body: VoiceDeviceRequest,
    current_user: CurrentUser,
    db: DatabaseSession,
    limit: int = Query(200, ge=1, le=1000),
):
    # authz
    home_service = HomeService(db)
    await home_service.verify_ownership(home_id, current_user.id)

    parsed = _parse(body.transcript)
    if not parsed:
        return VoiceDeviceResponse(success=False, message="Command not recognized")

    device_type, state, room_phrase = parsed

    # resolve room
    room_service = RoomService(db)
    rooms = await room_service.list_home_rooms(home_id, limit=limit)

    target_key = room_phrase.replace(" ", "")
    matches = [r for r in rooms if _room_key(r.name) == target_key or target_key in _room_key(r.name)]

    if not matches:
        return VoiceDeviceResponse(success=False, message="Room not found")

    if len(matches) > 1:
        names = ", ".join(sorted(set(r.name for r in matches))[:5])
        return VoiceDeviceResponse(success=False, message=f"Ambiguous room name. Matches: {names}")

    room = matches[0]

    # anti-spam per user+home+normalized transcript
    key = (current_user.id, home_id, _norm(body.transcript))
    now = monotonic()
    last = _last_cmd.get(key)
    if last and (now - last) < 2.0:
        return VoiceDeviceResponse(
            success=True,
            device=device_type,
            state=state,
            room_id=room.id,
            room_name=room.name,
            message="Ignored duplicate voice command",
        )
    _last_cmd[key] = now

    device_service = DeviceService(db)
    device = await device_service.get_room_device(room.id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No device linked to this room")

    tb = get_thingsboard_service()
    try:
        if device_type == "light":
            await tb.set_light(state == "on", device.device_id)
        else:
            await tb.set_buzzer(state == "on", device.device_id)
    except ThingsBoardError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    return VoiceDeviceResponse(
        success=True,
        device=device_type,
        state=state,
        room_id=room.id,
        room_name=room.name,
        message=f"Turned {state} the {device_type} in {room.name}",
    )

