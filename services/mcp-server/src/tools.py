PLAYER_TOOLS = [
    {
        "name": "get_player_state",
        "description": "Get current player state including HP, armor, fury, sin, position, inventory, and skills",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "get_map",
        "description": "Get current map state with walls, mobs, and items",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "move_player",
        "description": "Move player in a specified direction. 1 cell per turn.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["up", "down", "left", "right"]}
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
                "mob_id": {"type": "integer", "description": "ID of the mob to attack"}
            },
            "required": ["mob_id"]
        }
    },
    {
        "name": "use_skill",
        "description": "Use a powerful skill on target coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_id": {"type": "integer"},
                "target_x": {"type": "integer"},
                "target_y": {"type": "integer"}
            },
            "required": ["skill_id", "target_x", "target_y"]
        }
    },
    {
        "name": "use_item",
        "description": "Use an item from the inventory",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "integer"}
            },
            "required": ["item_id"]
        }
    },
    {
        "name": "defend",
        "description": "Enable defense mode: gain +2 armor",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "skip_turn",
        "description": "Skip this turn and recover 2 HP",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "end_turn",
        "description": "End the player's turn and hand over control to the mobs. MUST be called when action points are depleted (AP = 0).",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    }
]

MOB_TOOLS = [
    {
        "name": "get_mob_state",
        "description": "Get current mob stats, active AP, and position",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "get_map",
        "description": "Get current map state to see walls and locate the player",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "mob_attack",
        "description": "Attack the player if adjacent",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "mob_move",
        "description": "Move exactly 1 cell towards the specified delta coordinates",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_x": {"type": "integer", "description": "Target X coordinate to step into"},
                "target_y": {"type": "integer", "description": "Target Y coordinate to step into"}
            },
            "required": ["target_x", "target_y"]
        }
    },
    {
        "name": "mob_heal",
        "description": "Heal another ally mob by id",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_mob_id": {"type": "integer"}
            },
            "required": ["target_mob_id"]
        }
    },
    {
        "name": "mob_empower",
        "description": "Empower an ally mob to strike harder",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_mob_id": {"type": "integer"}
            },
            "required": ["target_mob_id"]
        }
    }
]

def get_tools(client_type: str = "player"):
    if client_type == "mob":
        return MOB_TOOLS
    return PLAYER_TOOLS