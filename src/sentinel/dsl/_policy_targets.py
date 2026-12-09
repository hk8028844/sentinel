"""Catalog targets shared by policy validation and execution."""

from collections.abc import Iterator
from typing import Optional

from sentinel.dsl import syntax_tree as st
from sentinel.model.action import Action, ActionType

_HOST_TYPES = (
    ActionType.DEPLOY_DECOY,
    ActionType.ANALYSE,
    ActionType.REMOVE,
    ActionType.RESTORE,
)


def _catalog_targets(
    actions: tuple[Action, ...],
) -> tuple[dict[str, Optional[str]], dict[str, tuple[str, ...]]]:
    """Returns host-to-subnet bindings and blockable sources in catalog order."""
    hosts: dict[str, None] = {}
    sources: dict[str, dict[str, None]] = {}
    for action in actions:
        if action.type in _HOST_TYPES:
            hosts.setdefault(action.target)
        elif action.type == ActionType.BLOCK_TRAFFIC:
            sources.setdefault(action.target, {}).setdefault(action.source)

    subnets = tuple(sources)
    # A single owned subnet can also represent catalogs with short host names.
    fallback = subnets[0] if len(subnets) == 1 else None
    host_subnets = {}
    for host in hosts:
        matches = (subnet for subnet in subnets if host.startswith(subnet + "_"))
        host_subnets[host] = max(matches, key=len, default=fallback)
    return host_subnets, {subnet: tuple(found) for subnet, found in sources.items()}


def _bindings(
    rule: st.Rule,
    host_subnets: dict[str, Optional[str]],
    sources: dict[str, tuple[str, ...]],
) -> Iterator[tuple[Optional[str], Optional[str]]]:
    """Yields the host and subnet pairs a rule can try, in catalog order."""
    uses_host = rule.action.target == "host" or st.condition_uses_host(rule.condition)
    uses_subnet = rule.action.target == "subnet" or st.condition_uses_subnet(rule.condition)
    if uses_host:
        for host, subnet in host_subnets.items():
            if not uses_subnet or subnet is not None:
                yield host, subnet
    elif uses_subnet:
        for subnet in sources:
            yield None, subnet
    else:
        yield None, None


def _candidate_actions(
    kind: ActionType,
    host: Optional[str],
    subnet: Optional[str],
    sources: dict[str, tuple[str, ...]],
) -> Iterator[Action]:
    """Yields actions for a binding before catalog and episode-state checks."""
    if kind == ActionType.SLEEP:
        yield Action(kind)
    elif kind in _HOST_TYPES:
        if host is not None:
            yield Action(kind, host)
    elif subnet is not None:
        for source in sources[subnet]:
            yield Action(kind, subnet, source)
