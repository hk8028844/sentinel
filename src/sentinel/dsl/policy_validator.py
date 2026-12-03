"""PolicyValidator: checks that a Policy uses only permitted actions and defender-owned targets."""

from __future__ import annotations

from sentinel.dsl import syntax_tree as st
from sentinel.model.action import Action, ActionType
from sentinel.runner.action_catalog import ActionCatalog

HOST_TYPES = (
    ActionType.DEPLOY_DECOY,
    ActionType.ANALYSE,
    ActionType.REMOVE,
    ActionType.RESTORE,
)
TRAFFIC_TYPES = (ActionType.BLOCK_TRAFFIC, ActionType.ALLOW_TRAFFIC)
DSL_TO_TYPE = {
    "Sleep": ActionType.SLEEP,
    "DeployDecoy": ActionType.DEPLOY_DECOY,
    "Analyse": ActionType.ANALYSE,
    "Remove": ActionType.REMOVE,
    "Restore": ActionType.RESTORE,
    "BlockTraffic": ActionType.BLOCK_TRAFFIC,
    "AllowTraffic": ActionType.ALLOW_TRAFFIC,
}
# Monitor is left out on purpose: CybORG runs it automatically every step, so a policy
# never asks for it.
PERMITTED_TYPES = tuple(DSL_TO_TYPE.values())


class PolicyValidator:
    """Validates a Policy or Action against one defender's ActionCatalog (FR-19).

    Abstraction function:
        AF() is a stateless validator checking that every rule's action is one of the
        permitted CC4 actions and that its host/subnet targets belong to the defender's
        ActionCatalog.

    Rep invariant: none (the validator holds no mutable state).

    Representation exposure: none.
    """

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        return True

    def errors(self, policy: st.Policy, catalog: ActionCatalog) -> tuple[str, ...]:
        """Collects every validation problem for `policy` against `catalog`.

        Requires: policy is a syntax_tree.Policy and catalog is an ActionCatalog.
        Ensures: returns a tuple of human-readable error strings (empty iff the policy is
        valid for this defender); neither policy nor catalog is modified.

        Args:
            policy: The parsed policy AST to validate.
            catalog: The defender's ActionCatalog defining its owned hosts and subnets.

        Returns:
            All validation errors in rule order.

        Raises:
            ValueError: if policy is not a syntax_tree.Policy or catalog is not an
                ActionCatalog.
        """
        assert self._check_rep()
        if not isinstance(policy, st.Policy):
            raise ValueError("policy must be a syntax_tree.Policy")
        if not isinstance(catalog, ActionCatalog):
            raise ValueError("catalog must be an ActionCatalog")

        valid_actions = catalog.valid_actions()
        usable_types = {action.type for action in valid_actions}
        has_hosts = any(action.type in HOST_TYPES for action in valid_actions)
        has_subnets = any(action.type in TRAFFIC_TYPES for action in valid_actions)

        problems: list[str] = []
        seen_names: set[str] = set()
        for rule in policy.rules:
            if rule.name in seen_names:
                problems.append(f"rule {rule.name!r}: duplicate rule name")
            seen_names.add(rule.name)
            self._check_rule(rule, usable_types, has_hosts, has_subnets, problems)

        assert self._check_rep()
        return tuple(problems)

    @staticmethod
    def _check_rule(
        rule: st.Rule,
        usable_types: set[ActionType],
        has_hosts: bool,
        has_subnets: bool,
        problems: list[str],
    ) -> None:
        uses_host = st.condition_uses_host(rule.condition)
        uses_subnet = st.condition_uses_subnet(rule.condition)
        if rule.action.target == "host" and not uses_host:
            problems.append(
                f"rule {rule.name!r}: {rule.action.action}(host) requires a condition mentioning host"
            )
        if uses_host and not has_hosts:
            problems.append(
                f"rule {rule.name!r}: condition targets host, but this defender owns no hosts"
            )
        if uses_subnet and not has_subnets:
            problems.append(
                f"rule {rule.name!r}: condition targets subnet, but this defender has no subnet traffic control"
            )

        action_type = DSL_TO_TYPE.get(rule.action.action)
        if action_type is None or action_type not in PERMITTED_TYPES:
            problems.append(f"rule {rule.name!r}: unknown action {rule.action.action!r}")
        elif action_type not in usable_types:
            problems.append(
                f"rule {rule.name!r}: action {rule.action.action} has no usable target in this defender's catalog"
            )

    def validate(self, policy: st.Policy, catalog: ActionCatalog) -> None:
        """Validates `policy` against `catalog`, raising on any problem.

        Requires: policy is a syntax_tree.Policy and catalog is an ActionCatalog.
        Ensures: returns None iff `errors(policy, catalog)` is empty.

        Args:
            policy: The parsed policy AST to validate.
            catalog: The defender's ActionCatalog defining its owned hosts and subnets.

        Raises:
            ValueError: if policy or catalog has the wrong type, or if any rule fails
                validation.
        """
        assert self._check_rep()
        problems = self.errors(policy, catalog)
        if problems:
            raise ValueError("; ".join(problems))
        assert self._check_rep()

    def validate_action(self, action: Action, catalog: ActionCatalog) -> None:
        """Checks that a concrete Action is permitted and targets this defender's catalog.

        Requires: action is an Action and catalog is an ActionCatalog.
        Ensures: returns None iff action uses a permitted ActionType and is usable in
        `catalog`.

        Args:
            action: The concrete Action to validate.
            catalog: The defender's ActionCatalog.

        Raises:
            ValueError: if arguments have wrong types, the action type is not permitted,
                or the target is unusable/outside this defender's catalog.
        """
        assert self._check_rep()
        if not isinstance(action, Action):
            raise ValueError("action must be an Action")
        if not isinstance(catalog, ActionCatalog):
            raise ValueError("catalog must be an ActionCatalog")
        if action.type not in PERMITTED_TYPES:
            raise ValueError(f"action type {action.type!r} is not permitted")
        if not catalog.is_valid(action):
            raise ValueError(f"action {action.label()!r} is outside this defender's usable catalog")
        assert self._check_rep()