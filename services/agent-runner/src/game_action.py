from typing import Literal, Optional
from gigachat.models import Function

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class GameAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "move_player",
        "attack_mob",
        "use_skill",
        "use_item",
        "defend",
        "skip_turn",
    ] = Field(
        description=(
            "Choose exactly one action for this turn.\n\n"

            "Priority for offense:\n"
            "- First consider use_skill.\n"
            "- Then consider attack_mob.\n"
            "- Move only if neither skill nor attack gives better value.\n\n"

            "If all enemies are defeated:\n"
            "- Collect remaining items.\n"
            "- Move toward the exit.\n"

            "move_player(direction):\n"
            "- Move exactly one tile.\n"
            "- Use when movement creates future combat value, reaches a useful item"
            "or progresses toward the level exit.\n"
            "- Never move into walls, blocked cells, or off-map positions.\n\n"

            "attack_mob(mob_id):\n"
            "- Perform a basic melee attack on an adjacent enemy.\n"
            "- Use when no ready skill is clearly better, or when melee is the best immediate choice.\n"
            "- Prefer enemies with low HP, high threat, or those blocking movement.\n\n"

            "use_skill(skill_id, target_x, target_y):\n"
            "- Cast a special ability.\n"
            "- This is often the best action when it is READY and affordable.\n"
            "- Strongly prefer skills that deal meaningful damage, hit multiple enemies, "
            "or create a strong tactical advantage.\n"
            "- If the skill can win the turn without movement, do not move instead.\n\n"

            "use_item(item_id):\n"
            "- Consume an item from inventory.\n"
            "- Prefer healing items only when injured.\n"
            "- Prefer powerful buffs or emergency consumables.\n"
            "- Do not waste consumables without immediate value.\n\n"

            "defend()\n"
            "- Increase survivability this turn.\n"
            "- Use when incoming damage is likely and no stronger proactive action exists.\n\n"

            "skip_turn():\n"
            "- Recover 2 HP.\n"
            "- Use only when no meaningful attack, skill, item, defense, or movement action "
            "would improve the situation."
        )
    )

    direction: Optional[Literal["up", "down", "left", "right"]] = Field(
        default=None,
        description=(
            "Required only when action='move_player'.\n"
            "Coordinate system:\n"
            "- up = (x, y-1)\n"
            "- down = (x, y+1)\n"
            "- left = (x-1, y)\n"
            "- right = (x+1, y)\n"
            "Choose a direction that improves tactical position.\n"
            "Avoid walls, blocked cells, dead ends, and recently failed moves.\n"
        )
    )

    mob_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='attack_mob'.\n"
            "ID of the adjacent enemy to attack.\n"
            "Prefer targets that:\n"
            "- can be killed soon,\n"
            "- deal high damage,\n"
            "- threaten survival,\n"
            "- block movement or objectives."
        )
    )

    skill_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='use_skill'.\n"
            "ID of the READY skill with the highest tactical value.\n"
            "Prefer skills that can:\n"
            "- damage or kill enemies,\n"
            "- hit multiple enemies,\n"
            "- create a strong advantage,\n"
            "- avoid unnecessary movement.\n"
            "Never choose a skill on cooldown.\n"
            "Never choose a skill that costs more Fury than available."
        )
    )

    target_x: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='use_skill'.\n"
            "Target X coordinate.\n"
            "Choose the target that maximizes the effect of the skill.\n"
            "If the skill does not require a target position, use -1."
        )
    )

    target_y: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='use_skill'.\n"
            "Target Y coordinate.\n"
            "Choose the target that maximizes the effect of the skill.\n"
            "If the skill does not require a target position, use -1."
        )
    )

    item_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='use_item'.\n"
            "ID of an item from inventory.\n"
            "Prefer healing items when HP is low.\n"
            "Prefer strong buffs before difficult fights.\n"
            "Avoid wasting rare consumables."
        )
    )

    @model_validator(mode="after")
    def validate_action_requirements(self):
        if self.action == "move_player" and self.direction is None:
            raise ValueError("move_player requires direction")

        if self.action == "attack_mob" and self.mob_id is None:
            raise ValueError("attack_mob requires mob_id")

        if self.action == "use_skill":
            if self.skill_id is None:
                raise ValueError("use_skill requires skill_id")
            if self.target_x is None:
                raise ValueError("use_skill requires target_x")
            if self.target_y is None:
                raise ValueError("use_skill requires target_y")

        if self.action == "use_item" and self.item_id is None:
            raise ValueError("use_item requires item_id")

        return self


class MobAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["attack", "move", "heal", "empower"] = Field(
        description=(
            "Choose exactly one action for this turn.\n\n"

            "attack():\n"
            "- Perform a melee attack against the player.\n"
            "- Strongly prefer attacking when the player is adjacent.\n"
            "- Attacking is usually the highest-value action because it directly advances victory.\n"
            "- Do not move instead if an attack is already available.\n"
            "- Do not heal or buff if the player can be damaged immediately.\n\n"

            "move(direction):\n"
            "- Move exactly one tile.\n"
            "- Use only when attack is not possible or movement creates a better tactical position.\n"
            "- Prefer moving closer to the player.\n"
            "- Prefer paths that reduce distance to the player.\n"
            "- Avoid walls, blocked cells, invalid positions, and recently failed moves.\n"
            "- Do not move randomly.\n"
            "- Do not move away from the player unless survival or tactical positioning clearly benefits.\n\n"

            "empower(mob_id):\n"
            "- Apply a beneficial buff to self or an ally.\n"
            "- Prefer buffs that significantly increase damage, durability, mobility, or utility.\n"
            "- Prefer empowering allies that can immediately threaten the player.\n"
            "- Avoid using empower repeatedly when the target already has sufficient buffs."

            "heal(mob_id):\n"
            "- Restore health to self or an ally.\n"
            "- Prefer healing when HP is low or a valuable ally is in danger.\n"
            "- Prefer the most injured important target.\n"
            "- Do not waste healing when the benefit is small.\n"
            "- Do not heal if attacking would provide a stronger immediate advantage.\n\n"
        )
    )

    direction: Optional[Literal["up", "down", "left", "right"]] = Field(
        default=None,
        description=(
            "Required only when action='move'.\n"
            "Move exactly one tile in the chosen direction.\n"
            "Choose a direction that improves tactical position.\n"
            "Prefer reducing distance to the player.\n"
            "Avoid walls, blocked cells, invalid positions, dead ends, and recently failed moves.\n"
            "Do not move randomly."
        ),
    )

    target_mob_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='heal' or action='empower'.\n"
            "ID of the mob that receives the effect.\n\n"

            "For heal:\n"
            "- Prefer the most injured ally.\n"
            "- Prefer high-value allies.\n"
            "- Use self if self-preservation is most important.\n\n"

            "For empower:\n"
            "- Prefer allies that can attack soon.\n"
            "- Prefer allies with high damage output.\n"
            "- Use self when self-buffing provides the greatest immediate value."
        ),
    )

    @model_validator(mode="after")
    def validate_action_requirements(self):
        if self.action == "move" and self.direction is None:
            raise ValueError("move requires direction")

        if self.action in {"heal", "empower"} and self.target_mob_id is None:
            raise ValueError(f"{self.action} requires target_mob_id")

        return self
    

def get_player_functions() -> list[Function]:
    return [
        Function(
            name="game_action",
            description=(
                "Choose exactly one valid player action. "
                "Return arguments for the action."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": GameAction.model_fields["action"].description,
                        "enum": [
                            "move_player",
                            "attack_mob",
                            "use_skill",
                            "use_item",
                            "defend",
                            "skip_turn",
                        ],
                    },
                    "direction": {
                        "type": "string",
                        "description": GameAction.model_fields["direction"].description,
                        "enum": ["up", "down", "left", "right"],
                    },
                    "mob_id": {
                        "type": "integer",
                        "description": GameAction.model_fields["mob_id"].description,
                    },
                    "skill_id": {
                        "type": "integer",
                        "description": GameAction.model_fields["skill_id"].description,
                    },
                    "target_x": {
                        "type": "integer",
                        "description": GameAction.model_fields["target_x"].description,
                    },
                    "target_y": {
                        "type": "integer",
                        "description": GameAction.model_fields["target_y"].description,
                    },
                    "item_id": {
                        "type": "integer",
                        "description": GameAction.model_fields["item_id"].description,
                    },
                },
                "required": ["action"],
            },
        )
    ]


def get_mob_functions() -> list[Function]:
    return [
        Function(
            name="game_action",
            description=(
                "Choose exactly one valid mob action. "
                "Return arguments for the action."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": MobAction.model_fields["action"].description,
                        "enum": [
                            "attack",
                            "move",
                            "heal",
                            "empower",
                        ],
                    },
                    "direction": {
                        "type": "string",
                        "description": MobAction.model_fields["direction"].description,
                        "enum": ["up", "down", "left", "right"],
                    },
                    "target_mob_id": {
                        "type": "integer",
                        "description": MobAction.model_fields["target_mob_id"].description,
                    },
                },
                "required": ["action"],
            },
        )
    ]