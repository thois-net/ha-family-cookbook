# The Family Cookbook — Home Assistant Integration

![The Family Cookbook logo](custom_components/family_cookbook/brand/logo@2x.png)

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
   - **MCP Bearer Token**: Create one in The Family Cookbook under **Settings → AI integrations (MCP)** with **Read** permission.

The integration's bundled icon and logo appear in Home Assistant 2026.3 and later.

## Service: `family_cookbook.cast_recipe`

```yaml
action: family_cookbook.cast_recipe
data:
  entity_id: media_player.kitchen_display
  query: "Oma's pancakes"
```

### Built-in Assist / Gemini Voice Tools (No OAuth Client ID/Secret Needed)

This integration registers a native **The Family Cookbook** LLM API directly with Home Assistant Assist & Gemini using your MCP Bearer Token — you do **not** need Home Assistant's separate OAuth-based MCP Client integration.

1. In Home Assistant, go to **Settings → Voice Assistants**.
2. Open your **Assist** pipeline (e.g. **Google Generative AI / Gemini** or **OpenAI Conversation**).
3. Under **Control Home Assistant / LLM APIs**, enable **The Family Cookbook**.
4. Ask your assistant anything:
   - *"What ingredients do I need for Oma's pancakes?"*
   - *"Show Oma's pancakes on the kitchen display"*
   - *"What's on our meal plan this week?"*
   - *"Save this recipe to my Family Cookbook"* *(requires **Create & edit** token permission)*
