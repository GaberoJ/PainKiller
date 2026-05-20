tools_schema = [
    {
        "name": "get_player_state",
        "description": "Get current player state including HP, position, and inventory",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "move_player",
        "description": "Move player in a direction",
        "inputSchema": {
            "type": "object",
            "properties": {
                "direction": {
                    "type": "string",
                    "enum": ["up", "down", "left", "right"],
                    "description": "Direction to move"
                }
            },
            "required": ["direction"]
        }
    },
    {
        "name": "attack_mob",
        "description": "Attack a mob by its ID",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mob_id": {
                    "type": "integer",
                    "description": "ID of the mob to attack"
                }
            },
            "required": ["mob_id"]
        }
    },
    {
        "name": "pick_item",
        "description": "Pick up an item by its ID",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {
                    "type": "integer",
                    "description": "ID of the item to pick up"
                }
            },
            "required": ["item_id"]
        }
    },
    {
        "name": "get_map",
        "description": "Get current map state with rooms, mobs, and items",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
]

def get_tools():
    return tools_schema