"""LLM-powered voice command endpoint.

Receives transcript + room/device context from frontend, uses Gemini to infer an intent,
validates it against allowed intents + provided context, then executes via ThingsBoard RPC.

Option A (safer): room is REQUIRED. If missing/ambiguous -> success=false, no RPC.
"""

from __future__ import annotations

from loguru import logger
from time import monotonic
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import CurrentUser, DatabaseSession
from app.services.home_service import HomeService
from app.services.device_service import DeviceService
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError
from app.integrations.gemini_client import gemini_generate_json, GeminiError

router = APIRouter(prefix="/voice", tags=["Voice"])

AllowedIntent = Literal[
    "turn_on_light",
    "turn_off_light",
    "turn_on_buzzer",
    "turn_off_buzzer",
    "open_door",
    "close_door",
    "set_door_angle",
    "none",
]


class RoomDeviceCtx(BaseModel):
    device_type: Literal["light", "buzzer", "servo"]
    device_id: Optional[str] = None


class RoomCtx(BaseModel):
    room_id: int
    room_name: str
    devices: List[RoomDeviceCtx]


class LlmCommandRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=500)
    rooms: List[RoomCtx] = Field(..., min_length=1)


class LlmCommandResponse(BaseModel):
    success: bool
    intent: AllowedIntent
    target_room_id: Optional[int] = None
    target_room_name: Optional[str] = None
    device: Optional[Literal["light", "buzzer", "servo"]] = None
    state: Optional[Literal["on", "off"]] = None
    angle: Optional[int] = None
    message: str


_last_llm: dict[tuple[int, int, str], float] = {}


def _has_device(room: RoomCtx, device_type: str) -> bool:
    return any(d.device_type == device_type for d in room.devices)


@router.post("/homes/{home_id}/llm-command", response_model=LlmCommandResponse)
async def llm_command(
    home_id: int,
    body: LlmCommandRequest,
    current_user: CurrentUser,
    db: DatabaseSession,
):
    # authz
    home_service = HomeService(db)
    await home_service.verify_ownership(home_id, current_user.id)

    # basic anti-spam for identical transcript
    key = (current_user.id, home_id, body.transcript.strip().lower())
    now = monotonic()
    last = _last_llm.get(key)
    if last and (now - last) < 2.0:
        return LlmCommandResponse(
            success=False,
            intent="none",
            message="Ignored duplicate command",
        )
    _last_llm[key] = now

    system_prompt = (
        "You are a smart-home command parser. Output JSON only. "
        "You MUST follow the schema exactly and choose intent only from the allowed list. "
        "If you cannot confidently identify a supported command, output intent=none. "
        "Option A: A room is REQUIRED. If the user did not specify a room, output intent=none."
    )

    user_prompt = {
        "allowed_intents": [
            "turn_on_light",
            "turn_off_light",
            "turn_on_buzzer",
            "turn_off_buzzer",
            "open_door",
            "close_door",
            "set_door_angle",
            "none",
        ],
        "allowed_devices": ["light", "buzzer", "servo"],
        "schema": {
            "intent": "<one of allowed_intents>",
            "target_room_name": "<string or null>",
            "device": "<light|buzzer|servo|null>",
            "state": "<on|off|null>",
            "angle": "<0-180|null>",
        },
        "rooms": [
            {
                "room_id": r.room_id,
                "room_name": r.room_name,
                "devices": [d.device_type for d in r.devices],
            }
            for r in body.rooms
        ],
        "transcript": body.transcript,
    }

    try:
        llm_out = await gemini_generate_json(system_prompt, str(user_prompt))
    except GeminiError as e:
        # Don't 503 the whole endpoint for formatting violations; fail safely.
        logger.warning(f"Gemini failed to produce valid JSON intent: {e}")
        return LlmCommandResponse(success=False, intent="none", message="Command not recognized")

    intent = llm_out.get("intent")
    target_room_name = llm_out.get("target_room_name")
    device = llm_out.get("device")
    state = llm_out.get("state")
    angle = llm_out.get("angle")

    if intent not in LlmCommandResponse.model_fields["intent"].annotation.__args__:  # type: ignore
        return LlmCommandResponse(success=False, intent="none", message="Command not recognized")

    if intent == "none":
        return LlmCommandResponse(success=False, intent="none", message="Command not recognized")

    # Option A: require room
    if not target_room_name or not str(target_room_name).strip():
        return LlmCommandResponse(success=False, intent="none", message="Which room?")

    # resolve room by name against provided context
    norm = lambda s: "".join(str(s).lower().split())
    target_key = norm(target_room_name)
    matches = [r for r in body.rooms if target_key == norm(r.room_name)]
    if not matches:
        # try contains match
        matches = [r for r in body.rooms if target_key in norm(r.room_name)]

    if not matches:
        return LlmCommandResponse(success=False, intent="none", message="Room not found")

    if len(matches) > 1:
        names = ", ".join(sorted(set(r.room_name for r in matches))[:5])
        return LlmCommandResponse(success=False, intent="none", message=f"Ambiguous room name. Matches: {names}")

    room = matches[0]

    # derive actual device+action from intent
    tb = get_thingsboard_service()
    device_service = DeviceService(db)
    linked = await device_service.get_room_device(room.room_id)
    if not linked:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No device linked to this room")

    # Execute
    try:
        if intent in ("turn_on_light", "turn_off_light"):
            if not _has_device(room, "light"):
                return LlmCommandResponse(success=False, intent="none", message="Room has no light device")
            desired = intent == "turn_on_light"
            await tb.set_light(desired, linked.device_id)
            return LlmCommandResponse(
                success=True,
                intent=intent,
                target_room_id=room.room_id,
                target_room_name=room.room_name,
                device="light",
                state="on" if desired else "off",
                message=f"Turned {'on' if desired else 'off'} the light in {room.room_name}",
            )

        if intent in ("turn_on_buzzer", "turn_off_buzzer"):
            if not _has_device(room, "buzzer"):
                return LlmCommandResponse(success=False, intent="none", message="Room has no buzzer device")
            desired = intent == "turn_on_buzzer"
            await tb.set_buzzer(desired, linked.device_id)
            return LlmCommandResponse(
                success=True,
                intent=intent,
                target_room_id=room.room_id,
                target_room_name=room.room_name,
                device="buzzer",
                state="on" if desired else "off",
                message=f"Turned {'on' if desired else 'off'} the buzzer in {room.room_name}",
            )

        # door/servo
        if intent in ("open_door", "close_door", "set_door_angle"):
            if not _has_device(room, "servo"):
                return LlmCommandResponse(success=False, intent="none", message="Room has no door/servo device")

            if intent == "open_door":
                a = 180
            elif intent == "close_door":
                a = 0
            else:
                try:
                    a = int(angle)
                except Exception:
                    return LlmCommandResponse(success=False, intent="none", message="Invalid angle")
                a = max(0, min(180, a))

            await tb.set_servo(a, linked.device_id)
            return LlmCommandResponse(
                success=True,
                intent=intent,
                target_room_id=room.room_id,
                target_room_name=room.room_name,
                device="servo",
                angle=a,
                message=f"Set door to {a}° in {room.room_name}",
            )

    except ThingsBoardError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    return LlmCommandResponse(success=False, intent="none", message="Command not recognized")

