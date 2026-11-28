"""Action and ActionType: what a defender can ask the environment to do."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ActionType(Enum):
    """The CC4 blue actions. Each value is the action's name in the wrapper's labels."""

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
        """True if the action names a host, or the destination subnet for traffic actions."""
        return self not in (ActionType.MONITOR, ActionType.SLEEP)

    def needs_source(self) -> bool:
        """True for the two traffic actions, which also name the subnet traffic comes from."""
        return self in (ActionType.BLOCK_TRAFFIC, ActionType.ALLOW_TRAFFIC)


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


def _check_name(value: object, field: str, kind: ActionType) -> None:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{kind.value} needs a non-empty {field}")


@dataclass(frozen=True)
class Action:
    """An immutable defender action.

    Invariants:
      - type is an ActionType.
      - Monitor and Sleep have no target and no source.
      - Analyse, DeployDecoy, Remove and Restore have a non-empty target (a host name)
        and no source.
      - BlockTrafficZone and AllowTrafficZone have a non-empty target (the destination
        subnet, which the defender protects) and a non-empty source (the subnet the
        traffic comes from), and the two differ.
    """

    type: ActionType
    target: Optional[str] = None
    source: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.type, ActionType):
            raise ValueError("type must be an ActionType")
        if self.type.needs_target():
            _check_name(self.target, "target", self.type)
        elif self.target is not None:
            raise ValueError(f"{self.type.value} takes no target")
        if self.type.needs_source():
            _check_name(self.source, "source", self.type)
            if self.source == self.target:
                raise ValueError(f"{self.type.value} needs two different subnets")
        elif self.source is not None:
            raise ValueError(f"{self.type.value} takes no source")

    def label(self) -> str:
        """The wrapper's label text without the CIDR and the [Invalid] prefix.

        Examples: 'Sleep', 'Analyse host_0',
        'BlockTrafficZone restricted_zone_a_subnet <- admin_network_subnet'.
        """
        if self.type.needs_source():
            return f"{self.type.value} {self.target} <- {self.source}"
        if self.target is None:
            return self.type.value
        return f"{self.type.value} {self.target}"