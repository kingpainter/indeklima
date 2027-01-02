# VERSION: 4.5.10
"""Coverage tests for panel.py: sidebar panel, static paths and the Lovelace cards resource."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.indeklima.const import DOMAIN, __version__
from custom_components.indeklima.panel import (
    CARDS_FILENAME,
    CARDS_URL,
    FRONTEND_URL,
    ICONS_FILENAME,
    ICONS_URL,
    LOGO_FILENAME,
    LOGO_URL,
    PANEL_FILENAME,
    PANEL_STYLES_FILENAME,
    PANEL_STYLES_URL,
    PANEL_URL,
    _async_register_lovelace_resource,
    async_register_panel,
    async_unregister_cards_resource,
    async_unregister_panel,
)

CARDS_RESOURCE_URL = f"{CARDS_URL}?v={__version__}&m=1"


# ── Helpers ───────────────────────────────────────────────────────────────────


def _hass(
    tmp_path: Path,
    lovelace_resources: Any = None,
    lovelace: Any = None,
) -> MagicMock:
    hass = MagicMock()
    hass.data = {}
    if lovelace_resources is not None:
        hass.data["lovelace_resources"] = lovelace_resources
    if lovelace is not None:
        hass.data["lovelace"] = lovelace
    hass.config.path = lambda *parts: os.path.join(str(tmp_path), *parts)
    hass.http.async_register_static_paths = AsyncMock()
    return hass


def _frontend_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "custom_components" / DOMAIN / "frontend"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _write_files(tmp_path: Path, *names: str) -> None:
    folder = _frontend_dir(tmp_path)
    for name in names:
        (folder / name).write_text("// test", encoding="utf-8")


def _resources(items: list[dict[str, Any]] | None = None, loaded: bool = True) -> MagicMock:
    resources = MagicMock()
    resources.loaded = loaded
    resources.async_items = MagicMock(return_value=items or [])
    resources.async_create_item = AsyncMock()
    resources.async_update_item = AsyncMock()
    resources.async_delete_item = AsyncMock()
    return resources


def _static_urls(hass: MagicMock) -> list[str]:
    paths = hass.http.async_register_static_paths.call_args[0][0]
    return [path.url_path for path in paths]


# ── async_register_panel ──────────────────────────────────────────────────────


async def test_registers_all_static_paths_panel_and_lovelace_resource(tmp_path):
    _write_files(tmp_path, PANEL_FILENAME, CARDS_FILENAME, LOGO_FILENAME, ICONS_FILENAME, PANEL_STYLES_FILENAME)
    (_frontend_dir(tmp_path) / "cards").mkdir()
    resources = _resources()
    hass = _hass(tmp_path, lovelace_resources=resources)

    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as reg:
        await async_register_panel(hass)

    assert _static_urls(hass) == [PANEL_URL, CARDS_URL, LOGO_URL, ICONS_URL, PANEL_STYLES_URL, f"{FRONTEND_URL}/cards"]
    kwargs = reg.call_args.kwargs
    assert kwargs["module_url"].startswith(f"{PANEL_URL}?v={__version__}&m=")
    assert kwargs["require_admin"] is True
    assert hass.data[DOMAIN]["_panel_registered"] is True

    created = resources.async_create_item.call_args[0][0]
    assert created["res_type"] == "module"
    assert created["url"].startswith(f"{CARDS_URL}?v={__version__}&m=")


async def test_skips_registration_when_already_registered(tmp_path):
    hass = _hass(tmp_path)
    hass.data[DOMAIN] = {"_panel_registered": True}

    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as reg:
        await async_register_panel(hass)

    reg.assert_not_awaited()
    hass.http.async_register_static_paths.assert_not_awaited()


async def test_missing_panel_and_cards_files_still_register_panel(tmp_path):
    hass = _hass(tmp_path)

    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as reg:
        await async_register_panel(hass)

    assert _static_urls(hass) == [PANEL_URL]
    assert reg.call_args.kwargs["module_url"].endswith("&m=0")
    assert hass.data[DOMAIN]["_panel_registered"] is True


async def test_logo_and_icons_are_optional(tmp_path):
    _write_files(tmp_path, PANEL_FILENAME, CARDS_FILENAME)
    (_frontend_dir(tmp_path) / "cards").mkdir()
    hass = _hass(tmp_path)

    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()):
        await async_register_panel(hass)

    assert _static_urls(hass) == [PANEL_URL, CARDS_URL, f"{FRONTEND_URL}/cards"]


async def test_no_lovelace_available_skips_resource_without_error(tmp_path):
    _write_files(tmp_path, PANEL_FILENAME, CARDS_FILENAME)
    hass = _hass(tmp_path)

    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as reg:
        await async_register_panel(hass)

    reg.assert_awaited_once()
    assert hass.data[DOMAIN]["_panel_registered"] is True


# ── _async_register_lovelace_resource ─────────────────────────────────────────


async def test_lovelace_resource_created_when_none_exists(tmp_path):
    resources = _resources()
    hass = _hass(tmp_path, lovelace_resources=resources)

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    resources.async_create_item.assert_awaited_once_with(
        {"res_type": "module", "url": CARDS_RESOURCE_URL}
    )
    resources.async_update_item.assert_not_awaited()


async def test_lovelace_resource_updated_when_url_changed(tmp_path):
    resources = _resources(items=[{"id": "r1", "url": f"{CARDS_URL}?v=2.0.0&m=1"}])
    hass = _hass(tmp_path, lovelace_resources=resources)

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    resources.async_update_item.assert_awaited_once_with(
        "r1", {"res_type": "module", "url": CARDS_RESOURCE_URL}
    )
    resources.async_create_item.assert_not_awaited()


async def test_lovelace_resource_untouched_when_already_up_to_date(tmp_path):
    resources = _resources(items=[{"id": "r1", "url": CARDS_RESOURCE_URL}])
    hass = _hass(tmp_path, lovelace_resources=resources)

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    resources.async_update_item.assert_not_awaited()
    resources.async_create_item.assert_not_awaited()


async def test_lovelace_resources_taken_from_lovelace_object(tmp_path):
    resources = _resources()
    hass = _hass(tmp_path, lovelace=SimpleNamespace(resources=resources))

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    resources.async_create_item.assert_awaited_once()


async def test_lovelace_without_resources_store_logs_and_returns(tmp_path):
    hass = _hass(tmp_path, lovelace=SimpleNamespace())

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    # Nothing to write to: the function must simply return without raising.
    assert "lovelace_resources" not in hass.data


async def test_lovelace_missing_entirely_logs_and_returns(tmp_path):
    hass = _hass(tmp_path)

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    assert hass.data == {}


async def test_waits_for_unloaded_resources_then_continues(tmp_path):
    resources = _resources(loaded=False)
    hass = _hass(tmp_path, lovelace_resources=resources)

    with patch("asyncio.sleep", new=AsyncMock()) as sleep:
        await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    assert sleep.await_count == 10
    resources.async_create_item.assert_awaited_once()


async def test_resource_errors_are_logged_not_raised(tmp_path):
    resources = _resources()
    resources.async_items = MagicMock(side_effect=RuntimeError("boom"))
    hass = _hass(tmp_path, lovelace_resources=resources)

    await _async_register_lovelace_resource(hass, url=CARDS_RESOURCE_URL, url_base=CARDS_URL)

    resources.async_create_item.assert_not_awaited()


# ── async_unregister_panel ────────────────────────────────────────────────────


def test_unregister_removes_panel_and_clears_flag(tmp_path):
    hass = _hass(tmp_path)
    hass.data[DOMAIN] = {"_panel_registered": True}

    with patch("homeassistant.components.frontend.async_remove_panel") as remove:
        async_unregister_panel(hass)

    remove.assert_called_once_with(hass, DOMAIN)
    assert hass.data[DOMAIN]["_panel_registered"] is False


def test_unregister_without_registration_only_clears_flag(tmp_path):
    hass = _hass(tmp_path)

    with patch("homeassistant.components.frontend.async_remove_panel") as remove:
        async_unregister_panel(hass)

    remove.assert_not_called()
    assert hass.data[DOMAIN]["_panel_registered"] is False


# ── async_unregister_cards_resource ───────────────────────────────────────────


async def test_unregister_cards_does_nothing_without_lovelace(tmp_path):
    hass = _hass(tmp_path)
    await async_unregister_cards_resource(hass)
    assert hass.data == {}


async def test_unregister_cards_does_nothing_without_resources_store(tmp_path):
    hass = _hass(tmp_path, lovelace=SimpleNamespace())
    await async_unregister_cards_resource(hass)


async def test_unregister_cards_skips_when_resources_not_loaded(tmp_path):
    resources = _resources(
        items=[{"id": "a", "url": CARDS_RESOURCE_URL}], loaded=False
    )
    hass = _hass(tmp_path, lovelace_resources=resources)

    await async_unregister_cards_resource(hass)

    resources.async_delete_item.assert_not_awaited()


async def test_unregister_cards_deletes_only_indeklima_resources(tmp_path):
    resources = _resources(
        items=[
            {"id": "a", "url": CARDS_RESOURCE_URL},
            {"id": "b", "url": "/local/other-card.js"},
        ]
    )
    hass = _hass(tmp_path, lovelace_resources=resources)

    await async_unregister_cards_resource(hass)

    resources.async_delete_item.assert_awaited_once_with("a")


async def test_unregister_cards_errors_are_swallowed(tmp_path):
    resources = _resources()
    resources.async_items = MagicMock(side_effect=RuntimeError("boom"))
    hass = _hass(tmp_path, lovelace_resources=resources)

    await async_unregister_cards_resource(hass)

    resources.async_delete_item.assert_not_awaited()
