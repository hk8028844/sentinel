"""Action and ActionType: what a defender can ask the environment to do."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ActionType(Enum):
    """The CC4 blue actions. Each value is the action's name in the wrapper's labels.

    Immutability: an Enum, so its members cannot be changed or created at run time.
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
        """How many steps the action takes before it finishes.

        Requires: nothing.
        Ensures: the result is an integer from 1 to 5, and is the same on every call.

        Returns:
            The duration of the action in environment steps.
        """
        n = _STEPS[self]
        assert 1 <= n <= 5, "every action takes 1 to 5 steps"
        return n

    def needs_target(self) -> bool:
        """True if the action names a host, or the destination subnet for traffic actions.

        Requires: nothing.
        Ensures: the result is False exactly for Monitor and Sleep.

        Returns:
            Whether an Action of this type must carry a target.
        """
        return self not in (ActionType.MONITOR, ActionType.SLEEP)

    def needs_source(self) -> bool:
        """True for the two traffic actions, which also name the subnet traffic comes from.

        Requires: nothing.
        Ensures: the result is True exactly for BlockTrafficZone and AllowTrafficZone.

        Returns:
            Whether an Action of this type must carry a source.
        """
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


def _is_name(value: object) -> bool:
    return isinstance(value, str) and bool(value)


@dataclass(frozen=True)
class Action:
    """An immutable defender action.

    Abstraction function:
        AF(type, target, source) is one thing a defender may ask for in one step:
        'do <type> to <target>' for host actions, 'block/allow traffic into <target>
        coming from <source>' for the two traffic actions, or a bare Monitor or Sleep.

    Rep invariant:
      - type is an ActionType.
      - Monitor and Sleep have no target and no source.
      - Analyse, DeployDecoy, Remove and Restore have a non-empty target (a host name)
        and no source.
      - BlockTrafficZone and AllowTrafficZone have a non-empty target (the destination
        subnet, which the defender protects) and a non-empty source (the subnet the
        traffic comes from), and the two differ.

    Representation exposure: none. The frozen dataclass holds only an enum and strings,
    which are immutable, so no defensive copy is needed.
    """

    type: ActionType
    target: Optional[str] = None
    source: Optional[str] = None

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if not isinstance(self.type, ActionType):
            return "type must be an ActionType"
        kind = self.type
        if kind.needs_target():
            if not _is_name(self.target):
                return f"{kind.value} needs a non-empty target"
        elif self.target is not None:
            return f"{kind.value} takes no target"
        if kind.needs_source():
            if not _is_name(self.source):
                return f"{kind.value} needs a non-empty source"
            if self.source == self.target:
                return f"{kind.value} needs two different subnets"
        elif self.source is not None:
            return f"{kind.value} takes no source"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"Action rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects an Action that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new Action satisfies the rep invariant.

        Raises:
            ValueError: if type, target or source break the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    def label(self) -> str:
        """The wrapper's label text without the CIDR and the [Invalid] prefix.

        Examples: 'Sleep', 'Analyse host_0',
        'BlockTrafficZone restricted_zone_a_subnet <- admin_network_subnet'.

        Requires: nothing (the rep invariant already holds).
        Ensures: the text starts with type.value; it contains ' <- ' exactly for the
        two traffic actions; this Action is not changed.

        Returns:
            The label text for this action.
        """
        assert self._check_rep()
        if self.type.needs_source():
            text = f"{self.type.value} {self.target} <- {self.source}"
        elif self.target is None:
            text = self.type.value
        else:
            text = f"{self.type.value} {self.target}"
        assert self._check_rep()
        return text
