"""Home Assistant Assist / Gemini LLM API for The Family Cookbook."""

from __future__ import annotations

from datetime import date, timedelta
import logging
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.util.json import JsonObjectType

from .cast import async_cast_recipe_to_entity
from .const import DOMAIN
from .coordinator import FamilyCookbookCoordinator

_LOGGER = logging.getLogger(__name__)

LLM_API_ID = "family_cookbook"
LLM_API_NAME = "The Family Cookbook"


def _get_coordinator(hass: HomeAssistant) -> FamilyCookbookCoordinator | None:
    coordinators: list[FamilyCookbookCoordinator] = list(
        hass.data.get(DOMAIN, {}).values()
    )
    return coordinators[0] if coordinators else None


class _SearchRecipesTool(llm.Tool):
    name = "family_cookbook_search_recipes"
    description = (
        "Search or list recipes in The Family Cookbook. "
        "Returns matching recipe titles, IDs, descriptions, and prep/cook times."
    )
    parameters = vol.Schema(
        {
            vol.Optional(
                "query",
                description="Optional search keyword or recipe name (e.g. 'pancakes', 'lasagna').",
            ): str,
            vol.Optional(
                "limit",
                default=10,
                description="Maximum number of recipes to return (1-25).",
            ): int,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        query = (tool_input.tool_args.get("query") or "").strip() or None
        limit = max(1, min(25, int(tool_input.tool_args.get("limit") or 10)))
        result = await coordinator.client.list_recipes(query=query, limit=limit)
        return result


class _GetRecipeTool(llm.Tool):
    name = "family_cookbook_get_recipe"
    description = (
        "Fetch the complete details of a single recipe from The Family Cookbook, "
        "including all ingredients, step-by-step cooking instructions, servings, times, and family story."
    )
    parameters = vol.Schema(
        {
            vol.Required(
                "recipe_id",
                description="The recipe ID returned by family_cookbook_search_recipes.",
            ): str,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        recipe_id = str(tool_input.tool_args["recipe_id"]).strip()
        return await coordinator.client.get_recipe(recipe_id)


class _CastRecipeTool(llm.Tool):
    name = "family_cookbook_cast_recipe"
    description = (
        "Cast a recipe from The Family Cookbook onto a Google Nest Hub or Chromecast display "
        "so the user can follow ingredients and steps hands-free on screen."
    )
    parameters = vol.Schema(
        {
            vol.Required(
                "entity_id",
                description="The media_player entity_id of the Google Nest Hub or Cast display (e.g. 'media_player.kitchen_display').",
            ): str,
            vol.Optional(
                "query",
                description="Recipe name to search and cast (e.g. 'Oma\\'s pancakes').",
            ): str,
            vol.Optional(
                "recipe_id",
                description="Exact recipe ID if already known.",
            ): str,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}

        entity_id = str(tool_input.tool_args["entity_id"]).strip()
        recipe_id = (tool_input.tool_args.get("recipe_id") or "").strip() or None
        query = (tool_input.tool_args.get("query") or "").strip() or None

        if not recipe_id and not query:
            return {"error": "Provide either 'query' or 'recipe_id'."}

        if not recipe_id and query:
            search = await coordinator.client.list_recipes(query=query, limit=10)
            matches = search.get("recipes") or []
            if not matches:
                return {"error": f"No recipe found matching '{query}'."}
            exact = next(
                (r for r in matches if str(r.get("title", "")).lower() == query.lower()),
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
        return {
            "status": "cast_started",
            "entity_id": entity_id,
            "recipe_id": recipe_id,
            "title": recipe.get("title", ""),
        }


class _ListMealPlansTool(llm.Tool):
    name = "family_cookbook_list_meal_plans"
    description = (
        "List planned meals and dinner parties in The Family Cookbook between two dates (YYYY-MM-DD). "
        "Defaults to the next 7 days if dates are omitted."
    )
    parameters = vol.Schema(
        {
            vol.Optional("from_date", description="Start date (YYYY-MM-DD)."): str,
            vol.Optional("to_date", description="End date (YYYY-MM-DD)."): str,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        today = date.today()
        from_date = (tool_input.tool_args.get("from_date") or today.isoformat()).strip()
        to_date = (
            tool_input.tool_args.get("to_date") or (today + timedelta(days=7)).isoformat()
        ).strip()
        plans = await coordinator.client.list_meal_plans(from_date=from_date, to_date=to_date)
        return {"from": from_date, "to": to_date, "meal_plans": plans}


class _GetGroceryListTool(llm.Tool):
    name = "family_cookbook_get_grocery_list"
    description = (
        "Get the combined grocery list for all planned meals between two dates (YYYY-MM-DD). "
        "Defaults to the next 7 days."
    )
    parameters = vol.Schema(
        {
            vol.Optional("from_date", description="Start date (YYYY-MM-DD)."): str,
            vol.Optional("to_date", description="End date (YYYY-MM-DD)."): str,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        today = date.today()
        from_date = (tool_input.tool_args.get("from_date") or today.isoformat()).strip()
        to_date = (
            tool_input.tool_args.get("to_date") or (today + timedelta(days=7)).isoformat()
        ).strip()
        items = await coordinator.client.get_grocery_list(from_date=from_date, to_date=to_date)
        return {"from": from_date, "to": to_date, "items": items}


class _CreateRecipeTool(llm.Tool):
    name = "family_cookbook_create_recipe"
    description = (
        "Save a new private recipe into The Family Cookbook. "
        "Requires an MCP token with 'Create & edit' permission."
    )
    parameters = vol.Schema(
        {
            vol.Required("title", description="Recipe title."): str,
            vol.Optional("description", description="Short description."): str,
            vol.Optional("servings", description="Number of servings."): int,
            vol.Optional("prepMinutes", description="Preparation time in minutes."): int,
            vol.Optional("cookMinutes", description="Cooking time in minutes."): int,
            vol.Required(
                "ingredients",
                description="List of ingredient objects with 'name' and optional 'amount' and 'unit'.",
            ): list,
            vol.Required(
                "steps",
                description="List of step objects with 'instruction' and optional 'timerMinutes'.",
            ): list,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        args: dict[str, Any] = dict(tool_input.tool_args)
        result = await coordinator.client.call_tool("create_recipe", args)
        return result if isinstance(result, dict) else {"result": result}


class _CreateMealPlanTool(llm.Tool):
    name = "family_cookbook_create_meal_plan"
    description = (
        "Schedule a meal or recipe on The Family Cookbook calendar. "
        "Requires an MCP token with 'Create & edit' permission."
    )
    parameters = vol.Schema(
        {
            vol.Required("title", description="Meal title."): str,
            vol.Required("date", description="Date in YYYY-MM-DD format."): str,
            vol.Optional("time", description="Optional time in HH:MM format."): str,
            vol.Optional("recipeId", description="Optional recipe ID to attach."): str,
        }
    )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        coordinator = _get_coordinator(hass)
        if not coordinator:
            return {"error": "The Family Cookbook integration is not configured."}
        args: dict[str, Any] = dict(tool_input.tool_args)
        result = await coordinator.client.call_tool("create_meal_plan", args)
        return result if isinstance(result, dict) else {"result": result}


class FamilyCookbookLLMAPI(llm.API):
    """Exposes The Family Cookbook tools to Home Assistant Assist / Gemini."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass=hass, id=LLM_API_ID, name=LLM_API_NAME)

    async def async_get_api_instance(
        self,
        llm_context: llm.LLMContext,
    ) -> llm.APIInstance:
        cast_displays = [
            f"{state.entity_id} ({state.name})"
            for state in self.hass.states.async_all("media_player")
            if state.state != "unavailable"
        ]
        displays_hint = (
            "Available media_player entities for casting: "
            + ", ".join(cast_displays[:20])
            + "."
            if cast_displays
            else "Use the user's requested media_player entity_id when casting."
        )
        api_prompt = (
            "You have access to the user's personal recipes, meal plans, and grocery list "
            "in The Family Cookbook. Use family_cookbook_search_recipes to find recipes, "
            "family_cookbook_get_recipe to read ingredients and cooking steps, and "
            "family_cookbook_cast_recipe to display a recipe on a Google Nest Hub or Chromecast. "
            f"{displays_hint}"
        )
        tools: list[llm.Tool] = [
            _SearchRecipesTool(),
            _GetRecipeTool(),
            _CastRecipeTool(),
            _ListMealPlansTool(),
            _GetGroceryListTool(),
            _CreateRecipeTool(),
            _CreateMealPlanTool(),
        ]
        return llm.APIInstance(
            api=self,
            api_prompt=api_prompt,
            llm_context=llm_context,
            tools=tools,
        )
