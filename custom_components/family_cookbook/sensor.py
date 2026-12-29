"""Sensor platform for The Family Cookbook."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FamilyCookbookCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Family Cookbook sensors."""
    coordinator: FamilyCookbookCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FamilyCookbookRecipeCountSensor(coordinator, entry.entry_id),
            FamilyCookbookNextMealSensor(coordinator, entry.entry_id),
        ]
    )


class FamilyCookbookRecipeCountSensor(
    CoordinatorEntity[FamilyCookbookCoordinator], SensorEntity
):
    """Total number of recipes accessible in The Family Cookbook."""

    _attr_has_entity_name = True
    _attr_name = "Recipes"
    _attr_icon = "mdi:book-open-variant"

    def __init__(self, coordinator: FamilyCookbookCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_recipe_count"

    @property
    def native_value(self) -> int:
        return int((self.coordinator.data or {}).get("recipe_total", 0))


class FamilyCookbookNextMealSensor(
    CoordinatorEntity[FamilyCookbookCoordinator], SensorEntity
):
    """Next upcoming planned meal from The Family Cookbook meal calendar."""

    _attr_has_entity_name = True
    _attr_name = "Next planned meal"
    _attr_icon = "mdi:silverware-fork-knife"

    def __init__(self, coordinator: FamilyCookbookCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_next_meal"

    @property
    def _next_event(self) -> dict[str, Any] | None:
        plans = (self.coordinator.data or {}).get("meal_plans") or []
        return plans[0] if plans else None

    @property
    def native_value(self) -> str:
        event = self._next_event
        if not event:
            return "None"
        return str(event.get("title") or "Planned meal")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        event = self._next_event
        if not event:
            return {}
        return {
            "event_id": event.get("id"),
            "date": event.get("date"),
            "meal_type": event.get("mealType"),
            "recipes": [
                {
                    "id": item.get("recipeId") or (item.get("recipe") or {}).get("id"),
                    "title": (item.get("recipe") or {}).get("title"),
                }
                for item in (event.get("recipes") or [])
                if isinstance(item, dict)
            ],
        }
