"""ActionCatalog: translates our Actions into one defender's wrapper action numbers."""

from __future__ import annotations

import re
from typing import Sequence

from sentinel.model.action import Action, ActionType

INVALID_PREFIX = "[Invalid] "
_KINDS = {t.value: t for t in ActionType}
# 'BlockTrafficZone dest_subnet (10.0.26.0/24) <- source_subnet (10.0.90.0/24)'
_TRAFFIC = re.compile(r"^(\S+) (\S+) \([^)]*\) <- (\S+) \([^)]*\)$")
# 'Analyse some_host_name'
_HOST = re.compile(r"^(\S+) (\S+)$")


def parse_label(label: str) -> tuple[Action, bool]:
    """Turn one wrapper label into (Action, usable).

    A label starting with '[Invalid] ' names an action that cannot be used in this
    episode. Raises ValueError if the text is not a label we understand.
    """
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a label must be a non-empty string")
    usable = not label.startswith(INVALID_PREFIX)
    text = label if usable else label[len(INVALID_PREFIX):]
    kind = _KINDS.get(text.split(" ", 1)[0])
    if kind is None:
        raise ValueError(f"unknown action kind in label {label!r}")
    if kind.needs_source():
        m = _TRAFFIC.match(text)
        if m is None:
            raise ValueError(f"not a traffic label: {label!r}")
        return Action(kind, m.group(2), m.group(3)), usable
    if kind.needs_target():
        m = _HOST.match(text)
        if m is None:
            raise ValueError(f"not a host label: {label!r}")
        return Action(kind, m.group(2)), usable
    if text != kind.value:
        raise ValueError(f"unexpected text after {kind.value}: {label!r}")
    return Action(kind), usable


class ActionCatalog:
    """Maps Actions to the action numbers of one defender's label list.

    Abstraction function: AF(labels) is the set of actions the defender may send,
    each paired with the index of its label. A label marked [Invalid] is not usable.

    Rep invariant:
      - _by_action maps each usable Action to the index of exactly one usable label.
      - Every index is in range(_size).
      - _sleep is the index of the usable Sleep action, so it is in _by_action.values().
      - _usable lists the usable actions in label order, with no repeats.
    """

    def __init__(self, labels: Sequence[str]) -> None:
        parsed = [parse_label(label) for label in labels]
        if not parsed:
            raise ValueError("labels must not be empty")
        seen: set[Action] = set()
        by_action: dict[Action, int] = {}
        for index, (action, usable) in enumerate(parsed):
            if action in seen:
                raise ValueError(f"two labels describe {action!r}")
            seen.add(action)
            if usable:
                by_action[action] = index
        sleep = Action(ActionType.SLEEP)
        if sleep not in by_action:
            raise ValueError("labels must hold a usable Sleep")
        self._by_action = by_action
        self._sleep = by_action[sleep]
        self._size = len(parsed)
        self._usable = tuple(action for action, usable in parsed if usable)
        self._check_rep()

    def _check_rep(self) -> None:
        assert all(0 <= i < self._size for i in self._by_action.values())
        assert self._sleep in self._by_action.values()
        assert len(set(self._by_action.values())) == len(self._by_action)
        assert len(self._usable) == len(self._by_action)

    def __len__(self) -> int:
        """Number of labels, usable or not (the size of the wrapper's action list)."""
        return self._size

    def is_valid(self, action: Action) -> bool:
        """True if the action has a usable label."""
        return action in self._by_action

    def to_index(self, action: Action) -> int:
        """The action number for a usable action. Raises ValueError otherwise."""
        try:
            return self._by_action[action]
        except KeyError:
            raise ValueError(f"no usable label for {action!r}") from None

    def index_or_sleep(self, action: Action) -> tuple[int, bool]:
        """(number, replaced). If the action is not usable, returns Sleep and True,
        so the caller can log that the action was replaced (FR-10)."""
        index = self._by_action.get(action)
        if index is None:
            return self._sleep, True
        return index, False

    def sleep_index(self) -> int:
        """The action number of Sleep."""
        return self._sleep

    def valid_actions(self) -> tuple[Action, ...]:
        """All usable actions, in label order."""
        return self._usable