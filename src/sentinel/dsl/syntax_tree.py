"""Immutable syntax tree (AST) nodes for the Sentinel defender policy language."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

HOST_ACTIONS = ("DeployDecoy", "Analyse", "Remove", "Restore")
SUBNET_ACTIONS = ("BlockTraffic", "AllowTraffic")
ACTION_NAMES = ("Sleep",) + HOST_ACTIONS + SUBNET_ACTIONS
MARKS = ("decoyed", "analysed", "flagged", "removed")
FIELDS = ("connections", "port", "ports")
OPS = (">=", "<=", "==", ">", "<")
PHASES = (0, 1, 2)


def _is_int(value: object) -> bool:
    """True for a real integer (excluding bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


class _CheckedNode:
    """Shared rep-checking hook for frozen syntax-tree dataclasses."""

    def _rep_error(self) -> Optional[str]:
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"{type(self).__name__} rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects a syntax-tree node that breaks its rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the constructed node satisfies its rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()


class Condition(_CheckedNode):
    """Sealed base type for policy condition AST nodes.

    Abstraction function:
        A Condition represents a boolean predicate evaluated recursively against an
        Observation and a defender's host marks.

    Rep invariant:
        Every Condition instance is one of the immutable leaf or boolean combinator nodes.

    Representation exposure: none. All subclasses are frozen dataclasses holding only
    immutable primitives, tuples, and other Condition nodes.
    """


@dataclass(frozen=True)
class ActionSpec(_CheckedNode):
    """The action side of a parsed policy rule.

    Abstraction function:
        AF(action, target) is the rule's wanted action (`action`) and its variable target
        ('host', 'subnet', or None for Sleep).

    Rep invariant:
      - action is one of ACTION_NAMES.
      - Sleep has target is None.
      - DeployDecoy, Analyse, Remove, Restore have target == 'host'.
      - BlockTraffic, AllowTraffic have target == 'subnet'.

    Representation exposure: none. Frozen dataclass holding only strings or None.
    """

    action: str
    target: Optional[str] = None

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.action, str) or self.action not in ACTION_NAMES:
            return f"unknown action {self.action!r}"
        if self.action == "Sleep":
            if self.target is not None:
                return "Sleep takes no target"
        elif self.action in HOST_ACTIONS:
            if self.target != "host":
                return f"{self.action} requires target 'host'"
        elif self.target != "subnet":
            return f"{self.action} requires target 'subnet'"
        return None


@dataclass(frozen=True)
class FieldTest(_CheckedNode):
    """One field comparison inside an alert(...) condition, such as `ports >= 3`.

    Abstraction function:
        AF(field, op, value) is the comparison `field op value` over an alert's events.

    Rep invariant:
      - field is in FIELDS ('connections', 'port', 'ports').
      - op is in OPS ('>=', '<=', '==', '>', '<').
      - value is an integer >= 0 (not a bool).

    Representation exposure: none. Frozen dataclass holding only strings and an int.
    """

    field: str
    op: str
    value: int

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.field, str) or self.field not in FIELDS:
            return f"unknown field {self.field!r}"
        if not isinstance(self.op, str) or self.op not in OPS:
            return f"unknown operator {self.op!r}"
        if not _is_int(self.value) or self.value < 0:
            return "value must be an integer >= 0"
        return None


@dataclass(frozen=True)
class HasAlert(Condition):
    """Condition matching alerts on a host or across the observation (`alert(...)`).

    Abstraction function:
        AF(host, tests, has_pid) matches when the observation contains alerts matching
        `host` (any host if None), `has_pid` if required, and all `tests`.

    Rep invariant:
      - host is None or 'host'.
      - tests is a tuple of FieldTest.
      - has_pid is a bool.
      - If host is None, has_pid is False and tests is empty.

    Representation exposure: none. Frozen dataclass holding immutable values and a tuple.
    """

    host: Optional[str] = None
    tests: tuple[FieldTest, ...] = ()
    has_pid: bool = False

    def _rep_error(self) -> Optional[str]:
        if self.host is not None and self.host != "host":
            return f"alert host must be 'host' or None, got {self.host!r}"
        if not isinstance(self.tests, tuple) or not all(isinstance(t, FieldTest) for t in self.tests):
            return "tests must be a tuple of FieldTest"
        if not isinstance(self.has_pid, bool):
            return "has_pid must be a bool"
        if self.host is None and (self.has_pid or self.tests):
            return "alert() without host cannot take extra parameters"
        return None


@dataclass(frozen=True)
class HasMark(Condition):
    """Condition testing whether a defender mark is set on `host`.

    Abstraction function:
        AF(mark, host) is true when `host` carries `mark` ('decoyed', 'analysed',
        'flagged', or 'removed').

    Rep invariant:
      - mark is in MARKS.
      - host == 'host'.

    Representation exposure: none. Frozen dataclass holding only strings.
    """

    mark: str
    host: str

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.mark, str) or self.mark not in MARKS:
            return f"unknown mark {self.mark!r}"
        if self.host != "host":
            return f"mark target must be 'host', got {self.host!r}"
        return None


@dataclass(frozen=True)
class CountCompare(Condition):
    """Condition comparing the count of flagged hosts in a subnet (`flagged_count(subnet) OP n`).

    Abstraction function:
        AF(target, op, value, what) is true when `what(target) op value` holds.

    Rep invariant:
      - target == 'subnet'.
      - op is in OPS.
      - value is an integer >= 0 (not a bool).
      - what == 'flagged_count'.

    Representation exposure: none. Frozen dataclass holding immutable primitives.
    """

    target: str
    op: str
    value: int
    what: str = "flagged_count"

    def _rep_error(self) -> Optional[str]:
        if self.what != "flagged_count":
            return f"unknown count function {self.what!r}"
        if self.target != "subnet":
            return f"flagged_count target must be 'subnet', got {self.target!r}"
        if not isinstance(self.op, str) or self.op not in OPS:
            return f"unknown operator {self.op!r}"
        if not _is_int(self.value) or self.value < 0:
            return "value must be an integer >= 0"
        return None


@dataclass(frozen=True)
class SubnetBlocked(Condition):
    """Condition testing whether traffic into `subnet` is currently blocked.

    Abstraction function:
        AF(subnet) is true when the defender has blocked `subnet`.

    Rep invariant:
      - subnet == 'subnet'.

    Representation exposure: none. Frozen dataclass holding only a string.
    """

    subnet: str

    def _rep_error(self) -> Optional[str]:
        if self.subnet != "subnet":
            return f"blocked target must be 'subnet', got {self.subnet!r}"
        return None


@dataclass(frozen=True)
class PhaseIs(Condition):
    """Condition testing the current mission phase (`phase(n)`).

    Abstraction function:
        AF(phase) is true when the episode's mission phase equals `phase`.

    Rep invariant:
      - phase is 0, 1 or 2 (CybORG's numbering: Preplanning, MissionA, MissionB; not a bool).

    Representation exposure: none. Frozen dataclass holding only an integer.
    """

    phase: int

    def _rep_error(self) -> Optional[str]:
        if not _is_int(self.phase) or self.phase not in PHASES:
            return "phase must be 0, 1 or 2"
        return None


@dataclass(frozen=True)
class And(Condition):
    """Logical conjunction of two conditions (`left and right`).

    Abstraction function:
        AF(left, right) is true iff both `left` and `right` evaluate to true.

    Rep invariant:
      - left and right are Condition instances.

    Representation exposure: none. Frozen dataclass holding immutable Condition nodes.
    """

    left: Condition
    right: Condition

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.left, Condition) or not isinstance(self.right, Condition):
            return "And children must be Condition instances"
        return None


@dataclass(frozen=True)
class Or(Condition):
    """Logical disjunction of two conditions (`left or right`).

    Abstraction function:
        AF(left, right) is true iff either `left` or `right` evaluates to true.

    Rep invariant:
      - left and right are Condition instances.

    Representation exposure: none. Frozen dataclass holding immutable Condition nodes.
    """

    left: Condition
    right: Condition

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.left, Condition) or not isinstance(self.right, Condition):
            return "Or children must be Condition instances"
        return None


@dataclass(frozen=True)
class Not(Condition):
    """Logical negation of a condition (`not inner`).

    Abstraction function:
        AF(inner) is true iff `inner` evaluates to false.

    Rep invariant:
      - inner is a Condition instance.

    Representation exposure: none. Frozen dataclass holding an immutable Condition node.
    """

    inner: Condition

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.inner, Condition):
            return "Not child must be a Condition instance"
        return None


@dataclass(frozen=True)
class Rule(_CheckedNode):
    """One named policy rule: `rule <name>: when <condition> do <action>;`.

    Abstraction function:
        AF(name, condition, action) is the rule named `name` that selects `action` when
        `condition` matches.

    Rep invariant:
      - name is a non-empty string.
      - condition is a Condition.
      - action is an ActionSpec.

    Representation exposure: none. Frozen dataclass holding a string and immutable AST nodes.
    """

    name: str
    condition: Condition
    action: ActionSpec

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.name, str) or not self.name:
            return "rule name must be a non-empty string"
        if not isinstance(self.condition, Condition):
            return "condition must be a Condition"
        if not isinstance(self.action, ActionSpec):
            return "action must be an ActionSpec"
        return None


@dataclass(frozen=True)
class Policy(_CheckedNode):
    """An ordered, immutable sequence of defender rules parsed from a policy file.

    Abstraction function:
        AF(rules, name) is a policy named `name` whose rules are evaluated in tuple order
        (first matching rule wins).

    Rep invariant:
      - rules is a non-empty tuple of Rule instances.
      - name is a string.

    Representation exposure: none. Frozen dataclass holding a tuple of immutable Rules and a str.
    """

    rules: tuple[Rule, ...]
    name: str = ""

    def _rep_error(self) -> Optional[str]:
        if not isinstance(self.rules, tuple) or not self.rules or not all(
            isinstance(r, Rule) for r in self.rules
        ):
            return "rules must be a non-empty tuple of Rule"
        if not isinstance(self.name, str):
            return "policy name must be a string"
        return None


def condition_uses_host(cond: Condition) -> bool:
    """True if the condition mentions the placeholder `host` anywhere in its tree.

    The recursion follows the tree: a leaf answers directly (base case) and And, Or and
    Not ask their children, which are strictly smaller subtrees. A finite tree has finite
    depth, so every call terminates after at most one call per node.

    Requires: cond is a Condition.
    Ensures: the result is True exactly when some node in the tree is an alert(host...)
    or a mark test (decoyed, analysed, flagged, removed). The tree is not changed.

    Args:
        cond: The root of the condition tree.

    Returns:
        Whether the condition needs `host` to be bound.

    Raises:
        ValueError: if cond is not a Condition.
    """
    if not isinstance(cond, Condition):
        raise ValueError("cond must be a Condition")
    if isinstance(cond, HasAlert):
        return cond.host is not None
    if isinstance(cond, HasMark):
        return True
    if isinstance(cond, (And, Or)):
        return condition_uses_host(cond.left) or condition_uses_host(cond.right)
    if isinstance(cond, Not):
        return condition_uses_host(cond.inner)
    return False


def condition_uses_subnet(cond: Condition) -> bool:
    """True if the condition mentions the placeholder `subnet` anywhere in its tree.

    Recursive in the same way as condition_uses_host, so it terminates for the same reason:
    each call moves to a strictly smaller subtree of a finite tree.

    Requires: cond is a Condition.
    Ensures: the result is True exactly when some node in the tree is flagged_count(subnet)
    or blocked(subnet). The tree is not changed.

    Args:
        cond: The root of the condition tree.

    Returns:
        Whether the condition needs `subnet` to be bound.

    Raises:
        ValueError: if cond is not a Condition.
    """
    if not isinstance(cond, Condition):
        raise ValueError("cond must be a Condition")
    if isinstance(cond, (CountCompare, SubnetBlocked)):
        return True
    if isinstance(cond, (And, Or)):
        return condition_uses_subnet(cond.left) or condition_uses_subnet(cond.right)
    if isinstance(cond, Not):
        return condition_uses_subnet(cond.inner)
    return False
