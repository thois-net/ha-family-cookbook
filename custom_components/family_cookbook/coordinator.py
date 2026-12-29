"""DataUpdateCoordinator for The Family Cookbook."""

from __future__ import annotations

from datetime import date, timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    FamilyCookbookAuthError,
    FamilyCookbookClient,
    FamilyCookbookConnectionError,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = timedelta(minutes=15)


class FamilyCookbookCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls recipe count, upcoming meal plans, and grocery list."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: FamilyCookbookClient,
        cast_app_id: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.cast_app_id = cast_app_id

    async def _async_update_data(self) -> dict[str, Any]:
        today = date.today()
        from_str = today.isoformat()
        to_str = (today + timedelta(days=7)).isoformat()

        try:
            recipes_res = await self.client.list_recipes(limit=1)
            meal_plans = await self.client.list_meal_plans(from_date=from_str, to_date=to_str)
            grocery_items = await self.client.get_grocery_list(from_date=from_str, to_date=to_str)
        except (FamilyCookbookAuthError, FamilyCookbookConnectionError) as err:
            raise UpdateFailed(f"Error communicating with Family Cookbook: {err}") from err

        return {
            "recipe_total": int(recipes_res.get("total", 0)),
            "meal_plans": meal_plans,
            "grocery_items": grocery_items,
        }
