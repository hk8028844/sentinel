"""PolicyValidator: checks that a Policy uses only permitted actions and defender-owned targets."""

from __future__ import annotations

from sentinel.dsl import syntax_tree as st
from sentinel.dsl._policy_targets import _bindings, _candidate_actions, _catalog_targets
from sentinel.model.action import Action, ActionType
from sentinel.runner.action_catalog import ActionCatalog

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
        permitted CC4 actions and has a usable target under the engine's catalog bindings.
        This check uses the catalog alone. Conditions and blocked routes are evaluated
        against episode state when the engine runs.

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
        usable_actions = set(valid_actions)
        host_subnets, sources = _catalog_targets(valid_actions)

        problems: list[str] = []
        seen_names: set[str] = set()
        for rule in policy.rules:
            if rule.name in seen_names:
                problems.append(f"rule {rule.name!r}: duplicate rule name")
            seen_names.add(rule.name)
            self._check_rule(rule, usable_actions, host_subnets, sources, problems)

        assert self._check_rep()
        return tuple(problems)

    @staticmethod
    def _check_rule(
        rule: st.Rule,
        usable_actions: set[Action],
        host_subnets: dict[str, str | None],
        sources: dict[str, tuple[str, ...]],
        problems: list[str],
    ) -> None:
        if rule.action.target == "host" and not st.condition_uses_host(rule.condition):
            problems.append(
                f"rule {rule.name!r}: {rule.action.action}(host) requires a condition mentioning host"
            )
        action_type = DSL_TO_TYPE.get(rule.action.action)
        if action_type is None or action_type not in PERMITTED_TYPES:
            problems.append(f"rule {rule.name!r}: unknown action {rule.action.action!r}")
        elif not any(
            candidate in usable_actions
            for host, subnet in _bindings(rule, host_subnets, sources)
            for candidate in _candidate_actions(action_type, host, subnet, sources)
        ):
            problems.append(
                f"rule {rule.name!r}: action {rule.action.action} has no usable target "
                "for its host/subnet bindings in this defender's catalog"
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
