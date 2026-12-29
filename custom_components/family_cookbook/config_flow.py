"""Config flow for The Family Cookbook integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    FamilyCookbookAuthError,
    FamilyCookbookClient,
    FamilyCookbookConnectionError,
)
from .const import (
    CONF_BASE_URL,
    CONF_CAST_APP_ID,
    CONF_MCP_TOKEN,
    DEFAULT_BASE_URL,
    DEFAULT_CAST_APP_ID,
    DOMAIN,
)


def _build_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_BASE_URL, default=d.get(CONF_BASE_URL, DEFAULT_BASE_URL)): str,
            vol.Required(CONF_MCP_TOKEN, default=d.get(CONF_MCP_TOKEN, "")): str,
            vol.Optional(
                CONF_CAST_APP_ID,
                default=d.get(CONF_CAST_APP_ID, DEFAULT_CAST_APP_ID),
            ): str,
        }
    )


class FamilyCookbookConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for The Family Cookbook."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            base_url = user_input[CONF_BASE_URL].strip().rstrip("/")
            token = user_input[CONF_MCP_TOKEN].strip()
            cast_app_id = (
                user_input.get(CONF_CAST_APP_ID, DEFAULT_CAST_APP_ID).strip()
                or DEFAULT_CAST_APP_ID
            )

            client = FamilyCookbookClient(
                async_get_clientsession(self.hass),
                base_url,
                token,
            )
            try:
                await client.list_recipes(limit=1)
            except FamilyCookbookAuthError:
                errors["base"] = "invalid_auth"
            except FamilyCookbookConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(f"{DOMAIN}:{base_url}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="The Family Cookbook",
                    data={
                        CONF_BASE_URL: base_url,
                        CONF_MCP_TOKEN: token,
                        CONF_CAST_APP_ID: cast_app_id,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> FamilyCookbookOptionsFlow:
        return FamilyCookbookOptionsFlow(config_entry)


class FamilyCookbookOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for updating token or Cast App ID."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        current = {**self._entry.data, **self._entry.options}

        if user_input is not None:
            base_url = user_input[CONF_BASE_URL].strip().rstrip("/")
            token = user_input[CONF_MCP_TOKEN].strip()
            cast_app_id = (
                user_input.get(CONF_CAST_APP_ID, DEFAULT_CAST_APP_ID).strip()
                or DEFAULT_CAST_APP_ID
            )
            client = FamilyCookbookClient(
                async_get_clientsession(self.hass),
                base_url,
                token,
            )
            try:
                await client.list_recipes(limit=1)
            except FamilyCookbookAuthError:
                errors["base"] = "invalid_auth"
            except FamilyCookbookConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_BASE_URL: base_url,
                        CONF_MCP_TOKEN: token,
                        CONF_CAST_APP_ID: cast_app_id,
                    },
                )

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(user_input or current),
            errors=errors,
        )
