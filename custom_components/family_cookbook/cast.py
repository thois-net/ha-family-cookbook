"""Google Cast custom receiver controller for The Family Cookbook."""

from __future__ import annotations

import logging
import threading
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import CAST_RECIPE_NAMESPACE

_LOGGER = logging.getLogger(__name__)


def build_cast_recipe_payload(recipe: dict[str, Any]) -> dict[str, Any]:
    """Build the LOAD_RECIPE payload expected by /cast-receiver."""
    raw_ingredients = recipe.get("ingredients") or []
    ingredients = []
    for idx, ing in enumerate(raw_ingredients):
        if isinstance(ing, str):
            text = ing
        elif isinstance(ing, dict):
            parts = [
                str(ing.get("amount") or "").strip(),
                str(ing.get("unit") or "").strip(),
                str(ing.get("name") or "").strip(),
            ]
            text = " ".join(p for p in parts if p)
            notes = str(ing.get("notes") or "").strip()
            if notes:
                text = f"{text} ({notes})"
        else:
            continue
        if text:
            ingredients.append({"id": f"ing-{idx}", "text": text})

    raw_steps = recipe.get("steps") or []
    steps = []
    for idx, step in enumerate(raw_steps):
        if isinstance(step, dict):
            instruction = str(step.get("instruction") or "").strip()
            step_num = int(step.get("stepNumber") or (idx + 1))
        else:
            instruction = str(step).strip()
            step_num = idx + 1
        if instruction:
            steps.append({"stepNumber": step_num, "instruction": instruction})

    source = recipe.get("source") if isinstance(recipe.get("source"), dict) else {}
    attribution = (
        source.get("attributionText")
        or source.get("authorName")
        or source.get("siteName")
        or "Family Original"
    )

    return {
        "type": "LOAD_RECIPE",
        "recipe": {
            "id": str(recipe.get("id") or ""),
            "title": str(recipe.get("title") or "Recipe"),
            "servings": recipe.get("servings") or 4,
            "prepMinutes": recipe.get("prepMinutes") or 0,
            "cookMinutes": recipe.get("cookMinutes") or 0,
            "attribution": str(attribution),
            "ingredients": ingredients,
            "steps": steps,
        },
    }


def _send_cast_sync(
    hass: HomeAssistant,
    entity_id: str,
    cast_app_id: str,
    payload: dict[str, Any],
) -> None:
    """Connect to a Cast device managed by HA's Cast integration and send LOAD_RECIPE."""
    from pychromecast.controllers import BaseController  # noqa: PLC0415

    class _FamilyCookbookController(BaseController):
        def __init__(self) -> None:
            super().__init__(CAST_RECIPE_NAMESPACE, cast_app_id)
            self._ready = threading.Event()

        def receive_message(self, _message: Any, _data: dict[str, Any]) -> bool:
            return True

        def send_recipe(self, recipe_payload: dict[str, Any]) -> None:
            self.send_message(recipe_payload)

    chromecast = _resolve_chromecast(hass, entity_id)
    if chromecast is None:
        raise HomeAssistantError(
            f"Could not find an active Google Cast device for '{entity_id}'. "
            "Make sure it is online and configured in the Home Assistant Google Cast integration."
        )

    controller = _FamilyCookbookController()
    chromecast.register_handler(controller)

    launched = threading.Event()

    def _on_launch(success: bool, _response: Any) -> None:
        if success:
            launched.set()

    chromecast.wait(timeout=10)
    chromecast.start_app(cast_app_id, callback_function=_on_launch)
    if not launched.wait(timeout=15):
        _LOGGER.warning(
            "Timed out waiting for Cast app %s launch confirmation on %s; attempting send anyway",
            cast_app_id,
            entity_id,
        )

    controller.send_recipe(payload)


def _resolve_chromecast(hass: HomeAssistant, entity_id: str) -> Any | None:
    """Find the underlying pychromecast.Chromecast object from Home Assistant's Cast component."""
    ent_reg = er.async_get(hass)
    entry = ent_reg.async_get(entity_id)
    unique_id = entry.unique_id if entry else None

    # Access HA's media_player component entities to locate the CastMediaPlayerEntity
    component = hass.data.get("entity_components", {}).get("media_player")
    if component is not None:
        entity = component.get_entity(entity_id)
        if entity is not None:
            cast_obj = getattr(entity, "_chromecast", None)
            if cast_obj is not None:
                return cast_obj

    # Fallback: check cast runtime data by unique_id / uuid
    cast_data = hass.data.get("cast")
    if isinstance(cast_data, dict) and unique_id:
        for val in cast_data.values():
            if hasattr(val, "uuid") and str(val.uuid) == str(unique_id):
                return val

    return None


async def async_cast_recipe_to_entity(
    hass: HomeAssistant,
    entity_id: str,
    cast_app_id: str,
    recipe: dict[str, Any],
) -> None:
    """Cast a Family Cookbook recipe to a Google Nest Hub media_player entity."""
    payload = build_cast_recipe_payload(recipe)
    await hass.async_add_executor_job(
        _send_cast_sync,
        hass,
        entity_id,
        cast_app_id,
        payload,
    )
