"""PolicyEngine: evaluates a parsed Sentinel policy against one defender's Observations."""

from __future__ import annotations

import operator
import re
from typing import Optional

from sentinel.dsl import syntax_tree as st
from sentinel.dsl.policy_validator import DSL_TO_TYPE, HOST_TYPES, PolicyValidator
from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import INVALID_PREFIX, ActionCatalog

_KINDS = {t.value: t for t in ActionType}
ANALYSIS_TTL = 20
"""Steps after which an 'analysed' mark expires, so a host can be checked again."""

_COMPARE = {
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    ">": operator.gt,
    "<": operator.lt,
}


def _finished_action(label: str) -> Optional[Action]:
    """The Action named by an Observation.last_action label, or None if not understood.

    Unlike ActionCatalog's parse_label (which reads the wrapper's action_labels, always
    with CIDRs), this accepts the text CybORG reports for a finished action, with or
    without the CIDR text and the '[Invalid] ' prefix.
    """
    text = label[len(INVALID_PREFIX):] if label.startswith(INVALID_PREFIX) else label
    text = re.sub(r" \([^)]*\)", "", text)
    try:
        if " <- " in text:
            head, source = text.split(" <- ")
            kind_name, dest = head.split(" ")
            return Action(_KINDS[kind_name], dest, source)
        parts = text.split(" ")
        if len(parts) == 1:
            return Action(_KINDS[parts[0]])
        if len(parts) == 2:
            return Action(_KINDS[parts[0]], parts[1])
    except (KeyError, ValueError):
        return None
    return None


class PolicyEngine:
    """Runs a Policy for one defender. Implements the Defender's DefenderPolicy protocol.

    Abstraction function:
        AF(_policy, _hosts, _subnets, _sources, _marks, _blocked) is a defender that, on
        every Observation, first updates what it remembers, then picks the action of the
        FIRST rule (in file order) whose condition holds, or Sleep if none does. `host`
        and `subnet` in a rule stand for one host or subnet of this defender at a time.

    Rep invariant:
      - _policy is a syntax_tree.Policy, _catalog is an ActionCatalog, _ttl is an int >= 1.
      - _marks maps host names to sets of names from st.MARKS.
      - _analysed_at has a key for exactly the hosts whose marks include 'analysed'.
      - _blocked has one entry per subnet, and each is a subset of that subnet's sources.

    Representation exposure: none. The policy is immutable, state is private and never
    returned.

    Thread safety: by confinement. An engine changes its own marks on every decide(), so
    each worker thread owns its own engine and no engine is shared. Use a new engine for
    each episode (marks are kept per episode).

    Semantics (agreed with the team):
      - `host` is unbound in a rule: the first host, in catalog order, that makes the rule
        fire and gives a usable action. `subnet` is bound the same way over the defender's
        own subnets. If a rule uses `host` and `subnet`, `subnet` is that host's subnet.
      - BlockTraffic picks the first not-yet-blocked source subnet for the bound subnet;
        AllowTraffic reuses the first blocked one. If there is none, the rule does not apply.
      - flagged_count(subnet) counts flagged hosts in that subnet; blocked(subnet) is true
        when some source is blocked for it.
      - `flagged` is set only by Analyse findings (DR-08: alerts are only hints).
      - Marks change only when last_action finished with success == TRUE. Restore clears
        every mark of its host. `analysed` also expires after `analysis_ttl` steps, so a
        host that was clean when analysed is checked again later.
      - alert(host, connections ...) counts connection events on that host (excluding
        PID-only entries); `ports` counts distinct local ports; `port == n` means some
        event has that local port.
      - The Defender does not ask the policy while it is busy, so alerts reported during
        a multi-step action are never seen by the rules.
    """

    def __init__(
        self,
        policy: st.Policy,
        catalog: ActionCatalog,
        analysis_ttl: int = ANALYSIS_TTL,
        validator: Optional[PolicyValidator] = None,
    ) -> None:
        """Creates an engine for one defender.

        Requires: policy is a syntax_tree.Policy, catalog is an ActionCatalog,
        analysis_ttl is an integer >= 1, and validator is None or a PolicyValidator.
        Ensures: the engine satisfies the rep invariant, the policy passed the validator (a
        default PolicyValidator when none is given), and it starts with empty marks and no
        blocked sources.

        Args:
            policy: The parsed policy AST.
            catalog: The defender's ActionCatalog.
            analysis_ttl: How many steps an 'analysed' mark lasts.
            validator: The PolicyValidator that checks the policy against the catalog; a default one is used if None.

        Raises:
            ValueError: if policy, catalog, analysis_ttl or validator is invalid, or if
                validator rejects the policy for catalog.
        """
        if not isinstance(policy, st.Policy):
            raise ValueError("policy must be a syntax_tree.Policy")
        if not isinstance(catalog, ActionCatalog):
            raise ValueError("catalog must be an ActionCatalog")
        if isinstance(analysis_ttl, bool) or not isinstance(analysis_ttl, int) or analysis_ttl < 1:
            raise ValueError("analysis_ttl must be an integer >= 1")
        if validator is None:
            validator = PolicyValidator()
        if not isinstance(validator, PolicyValidator):
            raise ValueError("validator must be a PolicyValidator")
        validator.validate(policy, catalog)
        self._policy = policy
        self._catalog = catalog
        self._ttl = analysis_ttl
        hosts: dict[str, None] = {}
        sources: dict[str, dict[str, None]] = {}
        for action in catalog.valid_actions():
            if action.type in HOST_TYPES:
                hosts.setdefault(action.target)
            elif action.type == ActionType.BLOCK_TRAFFIC:
                sources.setdefault(action.target, {}).setdefault(action.source)
        self._hosts = tuple(hosts)
        self._subnets = tuple(sources)
        self._sources = {subnet: tuple(found) for subnet, found in sources.items()}
        self._host_subnet = {host: self._subnet_for(host) for host in self._hosts}
        self._marks: dict[str, set[str]] = {}
        self._analysed_at: dict[str, int] = {}
        self._blocked: dict[str, set[str]] = {subnet: set() for subnet in self._subnets}
        assert self._check_rep()

    def _subnet_for(self, host: str) -> Optional[str]:
        """The subnet a host belongs to: the longest subnet name that prefixes its name."""
        matches = [s for s in self._subnets if host.startswith(s + "_")]
        if matches:
            return max(matches, key=len)
        return self._subnets[0] if len(self._subnets) == 1 else None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert isinstance(self._policy, st.Policy), "policy must be a Policy"
        assert isinstance(self._catalog, ActionCatalog), "catalog must be an ActionCatalog"
        assert isinstance(self._ttl, int) and not isinstance(self._ttl, bool) and self._ttl >= 1, (
            "ttl must be an integer >= 1"
        )
        for host, marks in self._marks.items():
            assert isinstance(host, str) and marks <= set(st.MARKS), "bad marks"
        analysed = {h for h, marks in self._marks.items() if "analysed" in marks}
        assert analysed == set(self._analysed_at), "analysed marks and their steps disagree"
        assert set(self._blocked) == set(self._subnets), "one blocked set per subnet"
        for subnet, blocked in self._blocked.items():
            assert blocked <= set(self._sources[subnet]), "blocked must be known sources"
        return True

    def decide(self, observation: Observation) -> Action:
        """The action the first matching rule asks for, or Sleep.

        Requires: observation is an Observation, and observations arrive in step order
        for one episode.
        Ensures: marks are updated from the observation first; the result is an Action
        taken from the first rule (in file order) that holds and gives a usable action,
        or Sleep if none does.

        Args:
            observation: What the defender knows now.

        Returns:
            The wanted action.

        Raises:
            ValueError: if observation is not an Observation.
        """
        assert self._check_rep()
        if not isinstance(observation, Observation):
            raise ValueError("observation must be an Observation")
        self._update_state(observation)
        for rule in self._policy.rules:
            action = self._try_rule(rule, observation)
            if action is not None:
                assert self._check_rep()
                return action
        assert self._check_rep()
        return Action(ActionType.SLEEP)

    # ---- state -------------------------------------------------------------------

    def _update_state(self, obs: Observation) -> None:
        for host, marked_at in list(self._analysed_at.items()):
            if obs.step - marked_at >= self._ttl:
                self._marks[host].discard("analysed")
                del self._analysed_at[host]
        if obs.success == "TRUE" and obs.last_action is not None:
            done = _finished_action(obs.last_action)
            if done is not None:
                self._apply_finished(done, obs.step)
        for finding in obs.findings:
            self._marks.setdefault(finding.host, set()).add("flagged")

    def _apply_finished(self, done: Action, step: int) -> None:
        if done.type == ActionType.DEPLOY_DECOY:
            self._marks.setdefault(done.target, set()).add("decoyed")
        elif done.type == ActionType.ANALYSE:
            self._marks.setdefault(done.target, set()).add("analysed")
            self._analysed_at[done.target] = step
        elif done.type == ActionType.REMOVE:
            self._marks.setdefault(done.target, set()).add("removed")
        elif done.type == ActionType.RESTORE:
            self._marks.pop(done.target, None)
            self._analysed_at.pop(done.target, None)
        elif done.type == ActionType.BLOCK_TRAFFIC:
            if done.target in self._blocked and done.source in self._sources[done.target]:
                self._blocked[done.target].add(done.source)
        elif done.type == ActionType.ALLOW_TRAFFIC:
            if done.target in self._blocked:
                self._blocked[done.target].discard(done.source)

    # ---- rules -------------------------------------------------------------------

    def _bindings(self, rule: st.Rule) -> list[tuple[Optional[str], Optional[str]]]:
        """The (host, subnet) pairs to try for a rule, in order."""
        uses_host = st.condition_uses_host(rule.condition) or rule.action.target == "host"
        uses_subnet = st.condition_uses_subnet(rule.condition) or rule.action.target == "subnet"
        if uses_host:
            pairs = [(h, self._host_subnet[h]) for h in self._hosts]
            return [p for p in pairs if p[1] is not None] if uses_subnet else pairs
        if uses_subnet:
            return [(None, s) for s in self._subnets]
        return [(None, None)]

    def _try_rule(self, rule: st.Rule, obs: Observation) -> Optional[Action]:
        for host, subnet in self._bindings(rule):
            if self._holds(rule.condition, obs, host, subnet):
                action = self._build(rule.action, host, subnet)
                if action is not None:
                    return action
        return None

    def _build(self, spec: st.ActionSpec, host: Optional[str], subnet: Optional[str]) -> Optional[Action]:
        kind = DSL_TO_TYPE[spec.action]
        if kind == ActionType.SLEEP:
            return Action(kind)
        if kind in HOST_TYPES:
            candidate = Action(kind, host)
            return candidate if self._catalog.is_valid(candidate) else None
        if subnet is None:
            return None
        wanted_blocked = kind == ActionType.ALLOW_TRAFFIC
        for source in self._sources[subnet]:
            if (source in self._blocked[subnet]) == wanted_blocked:
                candidate = Action(kind, subnet, source)
                if self._catalog.is_valid(candidate):
                    return candidate
        return None

    def _holds(self, cond: st.Condition, obs: Observation, host: Optional[str], subnet: Optional[str]) -> bool:
        """Evaluates a condition tree. Recursive: And, Or and Not ask their children
        (strictly smaller subtrees); every other node is a leaf and answers directly."""
        if isinstance(cond, st.And):
            return self._holds(cond.left, obs, host, subnet) and self._holds(cond.right, obs, host, subnet)
        if isinstance(cond, st.Or):
            return self._holds(cond.left, obs, host, subnet) or self._holds(cond.right, obs, host, subnet)
        if isinstance(cond, st.Not):
            return not self._holds(cond.inner, obs, host, subnet)
        if isinstance(cond, st.PhaseIs):
            return obs.phase == cond.phase
        if isinstance(cond, st.HasMark):
            return cond.mark in self._marks.get(host, ())
        if isinstance(cond, st.SubnetBlocked):
            return bool(self._blocked.get(subnet, ()))
        if isinstance(cond, st.CountCompare):
            flagged = sum(
                1
                for h in self._hosts
                if self._host_subnet[h] == subnet and "flagged" in self._marks.get(h, ())
            )
            return _COMPARE[cond.op](flagged, cond.value)
        if isinstance(cond, st.HasAlert):
            return self._alert_holds(cond, obs, host)
        raise ValueError(f"unknown condition {cond!r}")

    @staticmethod
    def _alert_holds(cond: st.HasAlert, obs: Observation, host: Optional[str]) -> bool:
        if cond.host is None:
            return bool(obs.events)
        events = obs.events_on(host)
        if not events:
            return False
        if cond.has_pid and not any(e.pid is not None for e in events):
            return False
        for test in cond.tests:
            if test.field == "port":
                ok = any(
                    e.local_port is not None and _COMPARE[test.op](e.local_port, test.value)
                    for e in events
                )
            elif test.field == "ports":
                ok = _COMPARE[test.op](
                    len({e.local_port for e in events if e.local_port is not None}), test.value
                )
            else:  # connections
                connections = sum(
                    1
                    for e in events
                    if e.local_port is not None or e.remote_ip is not None or e.remote_port is not None
                )
                ok = _COMPARE[test.op](connections, test.value)
            if not ok:
                return False
        return True
