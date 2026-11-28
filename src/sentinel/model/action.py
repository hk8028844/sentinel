"""Action and ActionType: what a defender can ask the environment to do."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ActionType(Enum):
    """The CC4 blue actions. Each value is the action's name in the wrapper's labels.

    The spelling of the values is checked against the labels printed by probe_busy.py.
    """

    MONITOR = "Monitor"
    ANALYSE = "Analyse"
    DEPLOY_DECOY = "DeployDecoy"
    REMOVE = "Remove"
    RESTORE = "Restore"
    BLOCK_TRAFFIC = "BlockTrafficZone"
    ALLOW_TRAFFIC = "AllowTrafficZone"
    SLEEP = "Sleep"

    def steps(self) -> int:
        """How many steps the action takes before it finishes."""
        return _STEPS[self]

    def needs_target(self) -> bool:
        """True if the action must name a host or subnet."""
        return self not in (ActionType.MONITOR, ActionType.SLEEP)


_STEPS = {
    ActionType.MONITOR: 1,
    ActionType.ANALYSE: 2,
    ActionType.DEPLOY_DECOY: 2,
    ActionType.REMOVE: 3,
    ActionType.RESTORE: 5,
    ActionType.BLOCK_TRAFFIC: 1,
    ActionType.ALLOW_TRAFFIC: 1,
    ActionType.SLEEP: 1,
}


@dataclass(frozen=True)
class Action:
    """An immutable defender action.

    Invariants: type is an ActionType. If the type needs a target, target is a
    non-empty string (a host or subnet name, as written in the wrapper's label).
    Otherwise target is None.
    """

    type: ActionType
    target: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.type, ActionType):
            raise ValueError("type must be an ActionType")
        if self.type.needs_target():
            if not isinstance(self.target, str) or not self.target:
                raise ValueError(f"{self.type.value} needs a non-empty target")
        elif self.target is not None:
            raise ValueError(f"{self.type.value} takes no target")

    def label(self) -> str:
        """The text the wrapper uses for this action, such as 'Analyse host_0'."""
        return self.type.value if self.target is None else f"{self.type.value} {self.target}"