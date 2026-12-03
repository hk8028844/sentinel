"""Recursive analysis of possible paths through a supplied subnet graph (FR-20)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Optional


def _is_subnet(value: object) -> bool:
    """Whether a value is a nonblank subnet name."""
    return isinstance(value, str) and bool(value.strip())


def _is_sequence(value: object) -> bool:
    """Whether a value is an ordered collection rather than text or bytes."""
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))


@dataclass(frozen=True, init=False)
class AttackPathFinder:
    """Finds every simple directed path between two subnets.

    Requires: nothing about constructor arguments; they are validated.
    Ensures: the finder owns an immutable snapshot of the supplied topology.

    Abstraction function:
        AF(_links) is a directed subnet graph. Each (source, neighbors) pair gives
        the outgoing links of source, in search order. find_paths returns every
        path to the target without repeating a subnet or crossing a blocked route.

    Rep invariant:
      - _links is a tuple of (name, neighbors) tuples with unique nonblank names.
      - Every neighbors value is a tuple of distinct names declared in _links.

    Representation exposure: none. The frozen dataclass stores only nested tuples
    and strings. Constructor inputs are copied; results are nested tuples. Blocked
    routes and search state are local to each call, so simultaneous searches share
    no mutable state. The caller supplies the topology; this class does not query
    CybORG or infer that an attack actually occurred.
    """

    _links: tuple[tuple[str, tuple[str, ...]], ...]

    def __init__(self, links: Mapping[str, Sequence[str]]) -> None:
        """Copies a directed graph, preserving neighbor order and removing duplicates.

        Requires: links maps nonblank subnet names to ordered neighbor sequences;
        every neighbor is also a declared key. Empty graphs and self-links are valid.
        Ensures: the finder satisfies its invariant and retains no mutable input.
        Duplicate neighbors contribute only one edge. Reverse links are not inferred.

        Args:
            links: Outgoing neighbors for every subnet, including isolated subnets.

        Raises:
            ValueError: if links is not a mapping, a name or neighbor is invalid,
                or a neighbor collection is not a sequence.
        """
        if not isinstance(links, Mapping):
            raise ValueError("links must be a mapping")
        graph = dict(links)
        if any(not _is_subnet(name) for name in graph):
            raise ValueError("subnets must have nonblank string names")
        copied = []
        for name, neighbors in graph.items():
            if not _is_sequence(neighbors):
                raise ValueError("neighbors must be a sequence of subnet names")
            snapshot = tuple(neighbors)
            if any(not _is_subnet(neighbor) or neighbor not in graph for neighbor in snapshot):
                raise ValueError("every neighbor must name a declared subnet")
            copied.append((name, tuple(dict.fromkeys(snapshot))))
        object.__setattr__(self, "_links", tuple(copied))
        assert self._check_rep()

    def _rep_error(self) -> Optional[str]:
        """Returns the first invalid representation clause, or None."""
        if not isinstance(self._links, tuple):
            return "links must be stored in a tuple"
        names = set()
        for pair in self._links:
            if not isinstance(pair, tuple) or len(pair) != 2:
                return "each graph entry must be a name and neighbors tuple"
            name, neighbors = pair
            if not _is_subnet(name) or name in names:
                return "subnet names must be nonblank and unique"
            names.add(name)
            if not isinstance(neighbors, tuple) or any(
                not _is_subnet(neighbor) for neighbor in neighbors
            ):
                return "neighbors must be a tuple of subnet names"
            if len(set(neighbors)) != len(neighbors):
                return "neighbors must be distinct"
        if any(neighbor not in names for _, neighbors in self._links for neighbor in neighbors):
            return "neighbors must name declared subnets"
        return None

    def _check_rep(self) -> bool:
        """Asserts the invariant and returns True for use inside assert."""
        problem = self._rep_error()
        assert problem is None, f"AttackPathFinder rep invariant broken: {problem}"
        return True

    def find_paths(
        self,
        source: str,
        target: str,
        blocked_routes: Iterable[Sequence[str]] = (),
    ) -> tuple[tuple[str, ...], ...]:
        """Recursively finds all unblocked paths from source to target.

        Requires: source and target are declared subnets. blocked_routes is a finite
        iterable of (source, destination) pairs whose endpoints are declared subnets.
        Ensures: returns all simple paths in depth-first neighbor order as immutable
        tuples. Each includes both endpoints. No route means (); source == target
        gives ((source,),), since no edge is needed. Blocks are directional, apply
        only to this call, and need not correspond to an existing link. The graph
        and caller inputs are unchanged.

        Args:
            source: The compromised starting subnet.
            target: The mission-critical destination subnet.
            blocked_routes: Directed links unavailable for this search.

        Returns:
            A tuple of subnet paths, with no duplicate paths or repeated subnets.

        Raises:
            ValueError: if either endpoint is invalid or unknown, or blocked_routes
                is malformed or refers to an unknown subnet.
        """
        assert self._check_rep()
        graph = dict(self._links)
        if any(not _is_subnet(name) or name not in graph for name in (source, target)):
            raise ValueError("source and target must name declared subnets")
        blocked = self._copy_blocks(blocked_routes, graph)
        found: list[tuple[str, ...]] = []

        def visit(path: tuple[str, ...]) -> None:
            current = path[-1]
            if current == target:
                found.append(path)
                return
            for neighbor in graph[current]:
                if neighbor not in path and (current, neighbor) not in blocked:
                    visit(path + (neighbor,))

        visit((source,))
        result = tuple(found)
        assert self._check_rep()
        return result

    @staticmethod
    def _copy_blocks(
        routes: Iterable[Sequence[str]], graph: Mapping[str, tuple[str, ...]]
    ) -> frozenset[tuple[str, str]]:
        """Validates route pairs and snapshots them without retaining caller state."""
        if not isinstance(routes, Iterable) or isinstance(routes, (str, bytes, bytearray, Mapping)):
            raise ValueError("blocked_routes must be an iterable of subnet pairs")
        blocked = set()
        for pair in routes:
            if not _is_sequence(pair) or len(pair) != 2:
                raise ValueError("each blocked route must contain two subnet names")
            source, target = pair
            if any(not _is_subnet(name) or name not in graph for name in (source, target)):
                raise ValueError("blocked endpoints must name declared subnets")
            blocked.add((source, target))
        return frozenset(blocked)
