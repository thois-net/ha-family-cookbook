"""To-do platform exposing The Family Cookbook 7-day grocery list."""

from __future__ import annotations

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity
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
    """Set up Family Cookbook grocery list to-do entity."""
    coordinator: FamilyCookbookCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([FamilyCookbookGroceryListEntity(coordinator, entry.entry_id)])


class FamilyCookbookGroceryListEntity(
    CoordinatorEntity[FamilyCookbookCoordinator], TodoListEntity
):
    """Synced grocery list for upcoming planned meals (next 7 days)."""

    _attr_has_entity_name = True
    _attr_name = "Grocery list"
    _attr_icon = "mdi:cart-outline"

    def __init__(self, coordinator: FamilyCookbookCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_grocery_list"

    @property
    def todo_items(self) -> list[TodoItem]:
        raw_items = (self.coordinator.data or {}).get("grocery_items") or []
        items: list[TodoItem] = []
        for idx, entry in enumerate(raw_items):
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            amount = str(entry.get("amount") or "").strip()
            unit = str(entry.get("unit") or "").strip()
            prefix = " ".join(p for p in (amount, unit) if p)
            summary = f"{prefix} {name}".strip()
            items.append(
                TodoItem(
                    uid=f"grocery-{idx}-{name.lower()}",
                    summary=summary,
                    status=TodoItemStatus.NEEDS_ACTION,
                )
            )
        return items
