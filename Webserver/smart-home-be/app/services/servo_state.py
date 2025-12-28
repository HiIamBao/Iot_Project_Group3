"""Servo command de-duplication (backend safeguard).

Purpose:
- Prevent repeated RPC calls that can cause jitter or unintended "resets" when the
  automation engine re-evaluates rules frequently.
- Shared by manual control and automation actions.

This is an in-memory cache (per backend process). If you run multiple workers,
replace with a shared store (Redis/Firestore).
"""

from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Dict, Optional


@dataclass
class _ServoState:
    last_angle: int
    last_sent_at: float


# device_id -> state
_servo_state: Dict[str, _ServoState] = {}


def should_send_servo_command(device_id: str, angle: int, min_interval_seconds: float = 1.0) -> bool:
    """Return True if we should send the servo RPC for this device.

    Rules:
    - Always send if angle changed.
    - If angle is same, only resend if at least min_interval_seconds passed.
    """
    now = monotonic()
    state: Optional[_ServoState] = _servo_state.get(device_id)

    if state is None:
        _servo_state[device_id] = _ServoState(last_angle=angle, last_sent_at=now)
        return True

    if state.last_angle != angle:
        state.last_angle = angle
        state.last_sent_at = now
        return True

    # same angle
    if (now - state.last_sent_at) >= min_interval_seconds:
        state.last_sent_at = now
        return True

    return False

