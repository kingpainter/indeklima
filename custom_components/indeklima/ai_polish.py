# VERSION: 4.5.14
"""Optional AI polish of House Voice texts.

Off unless the user picks an ai_task entity in the options flow. The AI only rewrites the wording.
A rewrite is used only when it passes the contract rules and keeps every number of the original.
On error, timeout or a rejected rewrite, the original text is used. Statuses, speakers and timing never change here.
"""
from __future__ import annotations

import asyncio
import logging
import re
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

AI_DOMAIN = "ai_task"
AI_SERVICE = "generate_data"
AI_TASK_NAME = "house_voice_polish"
AI_TIMEOUT_SECONDS = 15
AI_BUDGET_SECONDS = 20  # total for all texts in one briefing or test
_CACHE_SIZE = 128
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_CACHE: OrderedDict[tuple[str, str, str], str] = OrderedDict()


def _numbers(text: str) -> set[str]:
    """Every number in the text, with a decimal comma read as a decimal point."""
    return {match.replace(",", ".") for match in _NUMBER.findall(text)}


def _instructions(text: str, lang: str) -> str:
    return (
        f"Rewrite the sentence below so it sounds natural when spoken aloud, in the language with code '{lang}'. "
        "Keep every number, unit and room name exactly as written. Use one sentence. "
        "Do not add facts, advice or greetings. Do not use emojis, markup or line breaks. "
        "Reply with the sentence only.\n\n"
        f"Sentence: {text}"
    )


async def _ask(hass: HomeAssistant, entity_id: str, text: str, lang: str) -> Any:
    response = await hass.services.async_call(
        AI_DOMAIN,
        AI_SERVICE,
        {"task_name": AI_TASK_NAME, "instructions": _instructions(text, lang), "entity_id": entity_id},
        blocking=True,
        return_response=True,
    )
    return response.get("data") if isinstance(response, dict) else None


def _accepted(candidate: str, original: str, max_length: int, validate: Callable[[str], list[str]]) -> str | None:
    """The cleaned candidate if it may be spoken instead of the original, otherwise None."""
    cleaned = " ".join(candidate.split())
    if not cleaned or len(cleaned) > max_length:
        return None
    if validate(cleaned):
        return None
    if _numbers(cleaned) != _numbers(original):
        return None
    return cleaned


def _remember(key: tuple[str, str, str], value: str) -> None:
    _CACHE[key] = value
    _CACHE.move_to_end(key)
    while len(_CACHE) > _CACHE_SIZE:
        _CACHE.popitem(last=False)


async def _polish_one(
    hass: HomeAssistant,
    entity_id: str,
    text: str,
    lang: str,
    max_length: int,
    validate: Callable[[str], list[str]],
    timeout: float,
) -> str:
    key = (entity_id, lang, text)
    if key in _CACHE:
        return _CACHE[key]
    try:
        raw = await asyncio.wait_for(_ask(hass, entity_id, text, lang), timeout)
    except Exception as err:  # noqa: BLE001 -- the AI must never stop a briefing
        _LOGGER.warning("AI polish failed, using the original text: %s", err)
        return text
    cleaned = _accepted(raw, text, max_length, validate) if isinstance(raw, str) else None
    if cleaned is None:
        _LOGGER.info("AI polish rejected, using the original text")
        cleaned = text
    _remember(key, cleaned)
    return cleaned


async def async_polish_texts(
    hass: HomeAssistant,
    entity_id: str | None,
    texts: list[str],
    lang: str,
    max_length: int,
    validate: Callable[[str], list[str]],
) -> list[str]:
    """Return the texts, each one polished by the chosen AI task entity when that is allowed. Never raises."""
    if not entity_id or not hass.services.has_service(AI_DOMAIN, AI_SERVICE):
        return list(texts)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + AI_BUDGET_SECONDS
    results: list[str] = []
    for text in texts:
        remaining = deadline - loop.time()
        if remaining <= 0:
            results.append(text)  # the budget is spent: keep the original, do not wait
            continue
        results.append(await _polish_one(hass, entity_id, text, lang, max_length, validate, min(AI_TIMEOUT_SECONDS, remaining)))
    return results
