# The Family Cookbook — Home Assistant Integration

Connect [The Family Cookbook](https://family-cookbook.net) to **Home Assistant** to cast recipes hands-free to any **Google Nest Hub** in your house, track upcoming planned meals, and sync your 7-day grocery list.

## Features

- **Cast any recipe to any Nest Hub (`family_cookbook.cast_recipe`)**: Search by recipe name or ID and launch The Family Cookbook Custom Cast Receiver (`53491970`) directly on any Google Cast display in your home.
- **Voice-ready with Assist / Gemini & Google Home**: Expose a script calling `family_cookbook.cast_recipe` to Assist or Google Home so you can say *"Show Oma's pancakes on the kitchen display"* anywhere in the house.
- **Sensors**:
  - `sensor.family_cookbook_recipes` — total accessible recipes
  - `sensor.family_cookbook_next_planned_meal` — next planned meal from your calendar
- **Grocery List (`todo.family_cookbook_grocery_list`)**: Combined ingredients for all planned meals in the next 7 days.

## Installation (Home Assistant Marketplace / HACS)

1. Open **Home Assistant Marketplace (HACS)** → **Integrations** → **⋮** → **Custom repositories**.
2. Add `https://github.com/thois-net/ha-family-cookbook` with category **Integration**.
3. Install **The Family Cookbook** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration → The Family Cookbook**.
5. Enter:
   - **Family Cookbook URL**: `https://cookbook.thois.net`
   - **MCP Bearer Token**: Create one in The Family Cookbook under **Settings → AI integrations (MCP)** with **Read** permission.
   - **Google Cast App ID**: `53491970` (default).

## Service: `family_cookbook.cast_recipe`

```yaml
action: family_cookbook.cast_recipe
data:
  entity_id: media_player.kitchen_display
  query: "Oma's pancakes"
```

### Tip: Pair with Home Assistant's Built-in MCP Client
For full conversational cooking Q&A and saving new recipes via Assist/Gemini in Home Assistant, you can also add Home Assistant's built-in **Model Context Protocol (MCP)** integration pointing to `https://cookbook.thois.net/api/mcp` with your MCP Bearer Token.
