"""Minimal Gemini (Google AI Studio) client.

Goal: reliably obtain a SINGLE valid JSON object from Gemini.

Even with `responseMimeType=application/json`, LLMs sometimes return wrappers like:
- "Here is the JSON requested:"
- Markdown fences
- Partial / truncated output

This module applies:
1) strict prompt constraints,
2) defensive JSON extraction,
3) a single retry with a harder "ONLY JSON" prompt.

Security note: API key should come from env in production.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

import httpx
from loguru import logger


class GeminiError(Exception):
    pass


def _get_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise GeminiError("GEMINI_API_KEY is not configured")
    return key


def _extract_json_object(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    if not raw:
        raise json.JSONDecodeError("empty", raw, 0)

    # Quick path: already JSON
    try:
        return json.loads(raw)
    except Exception:
        pass

    # Remove common fence wrappers
    cleaned = raw.replace("```json", "").replace("```", "").strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(cleaned[start : end + 1])

    raise json.JSONDecodeError("no-json-object", cleaned, 0)


def _looks_truncated_json(text: str) -> bool:
    """Detect common truncated JSON cases like '{"intent":"close_door' (no closing brace)."""
    raw = (text or "").strip()
    if not raw:
        return False
    # starts JSON but doesn't end it
    if raw.startswith("{") and "}" not in raw:
        return True
    # has a quote opened but not closed (very common truncation)
    if raw.count('"') % 2 == 1:
        return True
    return False


async def _repair_json_with_gemini(api_key: str, model: str, bad_text: str) -> str:
    """Ask Gemini to repair invalid/truncated output into a single valid JSON object."""
    system = (
        "You are a JSON repair tool. You output ONLY a single valid JSON object. "
        "No markdown, no backticks, no explanations. The first char must be '{' and last must be '}'."
    )
    user = (
        "Repair the following into valid JSON. Preserve the same meaning. "
        "If impossible, output: {\"intent\":\"none\",\"target_room_name\":null,\"device\":null,\"state\":null,\"angle\":null}\n\n"
        f"BROKEN_OUTPUT:\n{bad_text}"
    )
    return await _call_gemini(api_key, model, system, user)


def _build_constraints(system_prompt: str) -> str:
    return (
        system_prompt
        + "\n\nCRITICAL OUTPUT RULES (MUST FOLLOW):\n"
        + "- Output MUST be ONE valid JSON object.\n"
        + "- Output MUST start with '{' and end with '}'.\n"
        + "- Output MUST contain ONLY JSON (no prose, no markdown, no code fences, no backticks).\n"
        + "- Do NOT write phrases like 'Here is the JSON'.\n"
        + "- Use double quotes for all keys and string values.\n"
        + "- Use null for unknown fields.\n"
        + "- If unsure, output EXACTLY this JSON:\n"
        + "  {\"intent\":\"none\",\"target_room_name\":null,\"device\":null,\"state\":null,\"angle\":null}\n"
        + "\nVALID OUTPUT EXAMPLE (copy format exactly):\n"
        + "{\"intent\":\"turn_off_light\",\"target_room_name\":\"Bedroom\",\"device\":\"light\",\"state\":\"off\",\"angle\":null}"
    )


async def _call_gemini(api_key: str, model: str, system_text: str, user_text: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"SYSTEM:\n{system_text}\n\nUSER:\n{user_text}"}],
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "topP": 0.1,
            "maxOutputTokens": 512,
            "responseMimeType": "application/json",

        },
    }

    async with httpx.AsyncClient(timeout=40) as client:
        r = await client.post(url, params={"key": api_key}, json=payload)

    if r.status_code != 200:
        logger.error(f"Gemini call failed: {r.status_code} - {r.text}")
        raise GeminiError(f"Gemini call failed: {r.status_code}")

    data = r.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        raise GeminiError(f"Unexpected Gemini response format: {e}")


async def gemini_generate_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    """Call Gemini and return parsed JSON dict.

    Strategy:
    - Call once with strict constraints.
    - If parsing fails, retry once with an even harder instruction.
    """

    api_key = _get_api_key()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    system_1 = _build_constraints(system_prompt)

    text_1 = await _call_gemini(api_key, model, system_1, user_prompt)
    try:
        return _extract_json_object(text_1)
    except Exception as e1:
        logger.warning(f"Gemini JSON parse failed, retrying once. Reason: {e1}")

    system_2 = (
        system_1
        + "\n\nRETRY INSTRUCTION:\nReturn ONLY the JSON object. No backticks. No extra words."
    )
    user_2 = "Return ONLY the JSON object now.\n\n" + user_prompt

    text_2 = await _call_gemini(api_key, model, system_2, user_2)
    try:
        return _extract_json_object(text_2)
    except Exception as e2:
        # Try one repair pass for truncated/invalid JSON.
        if _looks_truncated_json(text_2) or "{" in (text_2 or ""):
            try:
                repaired = await _repair_json_with_gemini(api_key, model, text_2)
                return _extract_json_object(repaired)
            except Exception as e3:
                logger.error(
                    f"Failed to parse JSON from Gemini after retry+repair. Raw: {text_2} | Repair error: {e3}"
                )
        # Final graceful failure: raise GeminiError (caller may choose to degrade to intent=none)
        logger.error(f"Failed to parse JSON from Gemini after retry. Raw: {text_2}")
        raise GeminiError(f"Gemini did not return valid JSON: {e2}. Raw: {text_2[:300]}")

