from typing import Literal, Optional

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

            "move_player:\n"
            "- Move exactly one tile.\n"
            "- Use only when movement improves position, creates future combat value, "
            "or reaches a useful item.\n"
            "- Do not move if a ready skill can already solve the turn.\n"
            "- Never move into walls, blocked cells, or off-map positions.\n\n"

            "attack_mob:\n"
            "- Perform a basic melee attack on an adjacent enemy.\n"
            "- Use when no ready skill is clearly better, or when melee is the best immediate choice.\n"
            "- Prefer enemies with low HP, high threat, or those blocking movement.\n\n"

            "use_skill:\n"
            "- Cast a special ability.\n"
            "- This is often the best action when it is READY and affordable.\n"
            "- Strongly prefer skills that deal meaningful damage, hit multiple enemies, "
            "or create a strong tactical advantage.\n"
            "- If the skill can win the turn without movement, do not move instead.\n\n"

            "use_item:\n"
            "- Consume an item from inventory.\n"
            "- Prefer healing items when injured.\n"
            "- Prefer powerful buffs or emergency consumables.\n"
            "- Do not waste consumables without immediate value.\n\n"

            "defend:\n"
            "- Increase survivability this turn.\n"
            "- Use when incoming damage is likely and no stronger proactive action exists.\n\n"

            "skip_turn:\n"
            "- Recover 2 HP.\n"
            "- Use only when no meaningful attack, skill, item, defense, or movement action "
            "would improve the situation."
        )
    )

    direction: Optional[Literal["up", "down", "left", "right"]] = Field(
        default=None,
        description=(
            "Required only when action='move_player'.\n"
            "Move exactly one tile in the chosen direction.\n"
            "Choose a direction that improves tactical position.\n"
            "Avoid walls, blocked cells, dead ends, and recently failed moves.\n"
            "Do not move randomly."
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