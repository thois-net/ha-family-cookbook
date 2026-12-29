"""The Family Cookbook Home Assistant integration."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, llm
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FamilyCookbookClient
from .cast import async_cast_recipe_to_entity
from .const import (
    ATTR_ENTITY_ID,
    ATTR_QUERY,
    ATTR_RECIPE_ID,
    CONF_BASE_URL,
    CONF_CAST_APP_ID,
    CONF_MCP_TOKEN,
    DEFAULT_CAST_APP_ID,
    DOMAIN,
    SERVICE_CAST_RECIPE,
    SERVICE_REFRESH,
)
from .coordinator import FamilyCookbookCoordinator
from .llm_api import FamilyCookbookLLMAPI

_LOGGER = logging.getLogger(__name__)
_LLM_UNREGISTER_KEY = f"{DOMAIN}_llm_unregister"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.TODO]

CAST_RECIPE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Optional(ATTR_QUERY): cv.string,
        vol.Optional(ATTR_RECIPE_ID): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up The Family Cookbook from a config entry."""
    cfg = {**entry.data, **entry.options}
    client = FamilyCookbookClient(
        async_get_clientsession(hass),
        cfg[CONF_BASE_URL],
        cfg[CONF_MCP_TOKEN],
    )
    cast_app_id = cfg.get(CONF_CAST_APP_ID) or DEFAULT_CAST_APP_ID

    coordinator = FamilyCookbookCoordinator(hass, client, cast_app_id)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_register_services(hass)
    _async_register_llm_api(hass)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if not hass.data.get(DOMAIN):
            hass.services.async_remove(DOMAIN, SERVICE_CAST_RECIPE)
            hass.services.async_remove(DOMAIN, SERVICE_REFRESH)
            unreg = hass.data.pop(_LLM_UNREGISTER_KEY, None)
            if callable(unreg):
                unreg()
    return unload_ok


def _async_register_llm_api(hass: HomeAssistant) -> None:
    """Register the native Assist / Gemini LLM API once."""
    if _LLM_UNREGISTER_KEY in hass.data:
        return
    try:
        hass.data[_LLM_UNREGISTER_KEY] = llm.async_register_api(
            hass, FamilyCookbookLLMAPI(hass)
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Could not register Family Cookbook LLM API: %s", err)


def _async_register_services(hass: HomeAssistant) -> None:
    """Register Family Cookbook services once."""
    if hass.services.has_service(DOMAIN, SERVICE_CAST_RECIPE):
        return

    async def handle_cast_recipe(call: ServiceCall) -> None:
        coordinators: list[FamilyCookbookCoordinator] = list(
            hass.data.get(DOMAIN, {}).values()
        )
        if not coordinators:
            raise HomeAssistantError("The Family Cookbook integration is not configured.")
        coordinator = coordinators[0]

        entity_id: str = call.data[ATTR_ENTITY_ID]
        recipe_id: str | None = call.data.get(ATTR_RECIPE_ID)
        query: str | None = call.data.get(ATTR_QUERY)

        if not recipe_id and not query:
            raise HomeAssistantError("Provide either 'query' or 'recipe_id' to cast a recipe.")

        if not recipe_id and query:
            search = await coordinator.client.list_recipes(query=query.strip(), limit=10)
            matches = search.get("recipes") or []
            if not matches:
                raise HomeAssistantError(f"No recipe found matching '{query}'.")
            exact = next(
                (r for r in matches if str(r.get("title", "")).lower() == query.strip().lower()),
                None,
            )
            chosen = exact or matches[0]
            recipe_id = str(chosen["id"])

        recipe = await coordinator.client.get_recipe(recipe_id)
        await async_cast_recipe_to_entity(
            hass,
            entity_id=entity_id,
            cast_app_id=coordinator.cast_app_id,
            recipe=recipe,
        )
        _LOGGER.info("Cast recipe '%s' to %s", recipe.get("title"), entity_id)

    async def handle_refresh(_call: ServiceCall) -> None:
        for coordinator in hass.data.get(DOMAIN, {}).values():
            await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        SERVICE_CAST_RECIPE,
        handle_cast_recipe,
        schema=CAST_RECIPE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH,
        handle_refresh,
    )
