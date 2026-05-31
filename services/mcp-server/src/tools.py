tools_schema = [
    {
        "name": "get_player_state",
        "description": "Get current player state including HP, armor, fury, sin, position, inventory, and skills",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_map",
        "description": "Get current map state with walls, mobs, and items",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "move_player",
        "description": "Move player in a specified direction. 1 cell per turn.",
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
        "description": "Attack a mob in an adjacent cell with a basic attack",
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
        "name": "use_skill",
        "description": "Use a powerful skill on target coordinates. Can be AOE (area of effect)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_id": {
                    "type": "integer",
                    "description": "ID of the skill to use"
                },
                "target_x": {
                    "type": "integer",
                    "description": "X coordinate of the target (-1 if no target needed)"
                },
                "target_y": {
                    "type": "integer",
                    "description": "Y coordinate of the target (-1 if no target needed)"
                }
            },
            "required": ["skill_id", "target_x", "target_y"]
        }
    },
    {
        "name": "use_item",
        "description": "Use an item from the inventory (e.g., health potion)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {
                    "type": "integer",
                    "description": "ID of the item to use"
                }
            },
            "required": ["item_id"]
        }
    },
    {
        "name": "defend",
        "description": "Enable defense mode: gain +2 armor until the next enemy turn",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "skip_turn",
        "description": "Skip this turn and recover 2 HP",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
]

def get_tools():
    return tools_schema