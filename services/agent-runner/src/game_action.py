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
            "Priority for offense:\n"
            "- First consider use_skill.\n"
            "- Then consider attack_mob.\n"
            "- Move only if neither skill nor attack gives better value.\n\n"

            "If all enemies are defeated:\n"
            "- Collect remaining items.\n"
            "- Move toward the exit.\n"

            "move_player(direction):\n"
            "Move exactly one tile.\n"
            "Use when movement creates future combat value, reaches a useful item"
            "or progresses toward the level exit.\n\n"

            "attack_mob(mob_id):\n"
            "Perform a basic melee attack on an adjacent enemy.\n"
            "Use when no ready skill is clearly better, or when melee is the best immediate choice.\n\n"

            "use_skill(skill_id, target_x, target_y):\n"
            "This is often the best action when it is READY and affordable.\n"
            "Strongly prefer skills that deal meaningful damage, hit multiple enemies, "
            "or create a strong tactical advantage.\n"
            "If the skill can win the turn without movement, do not move instead.\n\n"

            "use_item(item_id):\n"
            "Consume an item from inventory.\n"
            "Do not waste consumables without immediate value.\n\n"

            "defend()\n"
            "Increase survivability this turn.\n"
            "Use when incoming damage is likely and no stronger proactive action exists.\n\n"

            "skip_turn():\n"
            "Recover 2 HP.\n"
            "Use only when no meaningful attack, skill, item, defense, or movement action "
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
            "Avoid invalid directions and recently failed moves."
        )
    )

    mob_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='attack_mob'.\n"
            "ID of the adjacent enemy to attack.\n"
            "Prefer enemies with low HP, high threat, or those blocking movement."
        )
    )

    skill_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='use_skill'.\n"
            "ID of the READY skill with the highest tactical value.\n"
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
            "Prefer strong buffs before difficult fights."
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
            "Priority: attack > move > empower > heal\n\n"

            "attack():\n"
            "Perform a melee attack against the player.\n"
            "Attack when the player is adjacent.\n"
            "Attacking is usually the highest-value action because it directly advances victory.\n"
            "Do not move instead if an attack is already available.\n\n"

            "move(direction):\n"
            "Move exactly one tile.\n"
            "Do not move away from the player unless survival or tactical positioning clearly benefits.\n\n"

            "empower(mob_id):\n"
            "Apply a beneficial buff to self or an ally.\n"
            "Avoid using empower repeatedly when the target already has sufficient buffs.\n\n"

            "heal(mob_id):\n"
            "Restore health to self or an ally.\n"
            "Prefer healing when HP is low or a valuable ally is in danger.\n"
            "Do not waste healing when the benefit is small."
        )
    )

    direction: Optional[Literal["up", "down", "left", "right"]] = Field(
        default=None,
        description=(
            "Required only when action='move'.\n"
            "Coordinate system:\n"
            "- up = (x, y-1)\n"
            "- down = (x, y+1)\n"
            "- left = (x-1, y)\n"
            "- right = (x+1, y)\n"
            "Prefer paths that reduce distance to the player.\n"
            "Avoid invalid directions and recently failed moves."
        ),
    )

    target_mob_id: Optional[int] = Field(
        default=None,
        description=(
            "Required only when action='heal' or action='empower'.\n"
            "ID of the mob that receives the effect.\n\n"

            "For heal:\n"
            "Prefer the most injured important target.\n"
            "Use self if self-preservation is most important.\n\n"

            "For empower:\n"
            "Prefer empowering allies that can immediately threaten the player."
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