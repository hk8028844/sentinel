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
    episode.

    Requires: label is a non-empty string in one of the wrapper's formats:
    'Sleep', 'Monitor', '<Kind> <host>', or
    '<Kind>TrafficZone <dest> (<cidr>) <- <source> (<cidr>)', optionally prefixed
    with '[Invalid] '.
    Ensures: the Action's label() equals the label without the prefix and the CIDRs;
    usable is False exactly when the prefix was present.

    Args:
        label: One entry of a wrapper's action_labels list.

    Returns:
        (the Action the label names, whether the label is usable in this episode).

    Raises:
        ValueError: if the text is not a label we understand.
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

    Abstraction function:
        AF(labels) is the set of actions the defender may send, each paired with the
        index of its label. A label marked [Invalid] is not usable.

    Rep invariant:
      - _by_action maps each usable Action to the index of exactly one usable label,
        and no two actions share an index.
      - Every index is in range(_size).
      - _sleep is the index of the usable Sleep action, so Action(SLEEP) maps to it.
      - _usable lists the usable actions in label order, with no repeats, and has the
        same length as _by_action.

    Representation exposure: none. The constructor copies the labels it is given into
    new structures, so changing the caller's list later has no effect. Methods return
    ints, bools or tuples; the internal dict is never returned.
    """

    def __init__(self, labels: Sequence[str]) -> None:
        """Builds the catalog from one defender's wrapper label list.

        Requires: labels is a non-empty sequence of labels that parse_label accepts,
        no two labels name the same action, and one usable label is 'Sleep'.
        Ensures: the catalog satisfies the rep invariant and does not share state with
        `labels`.

        Args:
            labels: The wrapper's action_labels for one defender, in order.

        Raises:
            ValueError: if labels is empty, a label is not understood, two labels
                describe the same action, or there is no usable Sleep.
        """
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
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert all(isinstance(a, Action) for a in self._by_action), "keys must be Actions"
        assert all(0 <= i < self._size for i in self._by_action.values()), "index out of range"
        assert len(set(self._by_action.values())) == len(self._by_action), "shared index"
        assert self._by_action.get(Action(ActionType.SLEEP)) == self._sleep, "Sleep index wrong"
        assert len(self._usable) == len(self._by_action), "usable list and map disagree"
        assert len(set(self._usable)) == len(self._usable), "usable list has repeats"
        assert set(self._usable) == set(self._by_action), "usable list and map differ"
        return True

    def __len__(self) -> int:
        """Number of labels, usable or not (the size of the wrapper's action list).

        Requires: nothing.
        Ensures: the result is >= 1 and is at least the number of usable actions.

        Returns:
            The number of labels the catalog was built from.
        """
        assert self._check_rep()
        result = self._size
        assert self._check_rep()
        return result

    def is_valid(self, action: Action) -> bool:
        """True if the action has a usable label.

        Requires: nothing about action (an unknown action is simply not valid).
        Ensures: the result is True exactly when action is in valid_actions().

        Args:
            action: The action to look up.

        Returns:
            Whether the defender may send this action in this episode.
        """
        assert self._check_rep()
        result = action in self._by_action
        assert self._check_rep()
        return result

    def to_index(self, action: Action) -> int:
        """The action number for a usable action.

        Requires: is_valid(action).
        Ensures: 0 <= result < len(self), and the label at that position names `action`.

        Args:
            action: A usable action.

        Returns:
            The wrapper's action number for it.

        Raises:
            ValueError: if the action has no usable label.
        """
        assert self._check_rep()
        try:
            result = self._by_action[action]
        except KeyError:
            raise ValueError(f"no usable label for {action!r}") from None
        assert 0 <= result < self._size
        assert self._check_rep()
        return result

    def index_or_sleep(self, action: Action) -> tuple[int, bool]:
        """The action number to send, falling back to Sleep for an unusable action (FR-10).

        Requires: nothing about action.
        Ensures: if is_valid(action) the result is (to_index(action), False); otherwise
        it is (sleep_index(), True). The number is always usable.

        Args:
            action: The action the policy asked for.

        Returns:
            (number to send, replaced), where replaced tells the caller to log that the
            action was swapped for Sleep.
        """
        assert self._check_rep()
        index = self._by_action.get(action)
        result = (self._sleep, True) if index is None else (index, False)
        assert self._check_rep()
        return result

    def sleep_index(self) -> int:
        """The action number of Sleep.

        Requires: nothing.
        Ensures: the result equals to_index(Action(SLEEP)).

        Returns:
            The wrapper's action number for Sleep.
        """
        assert self._check_rep()
        result = self._sleep
        assert self._check_rep()
        return result

    def valid_actions(self) -> tuple[Action, ...]:
        """All usable actions, in label order.

        Requires: nothing.
        Ensures: the result has no repeats, holds exactly the actions with a usable
        label, and is an immutable tuple, so a caller cannot change the catalog through it.

        Returns:
            The usable actions.
        """
        assert self._check_rep()
        result = self._usable
        assert self._check_rep()
        return result
