"""Compare recursive search with permutation enumeration on all three-node graphs."""

from concurrent.futures import ThreadPoolExecutor
from itertools import permutations, product

import pytest

from sentinel.analysis.attack_paths import AttackPathFinder


NODES = ("a", "b", "c")
EDGES = tuple(permutations(NODES, 2))


def subset(mask):
    return {edge for index, edge in enumerate(EDGES) if mask & (1 << index)}


def expected_paths(source, target, edges, blocked):
    if source == target:
        return {(source,)}
    middle = tuple(node for node in NODES if node not in (source, target))
    candidates = (
        (source,) + inside + (target,)
        for size in range(len(middle) + 1)
        for inside in permutations(middle, size)
    )
    return {
        path for path in candidates
        if all(edge in edges and edge not in blocked for edge in zip(path, path[1:]))
    }


@pytest.mark.parametrize("graph_mask", range(1 << len(EDGES)))
def test_all_graphs_and_blocks_match_an_independent_oracle(graph_mask):
    edges = subset(graph_mask)
    finder = AttackPathFinder({
        node: tuple(other for other in NODES if (node, other) in edges) for node in NODES
    })
    for block_mask in range(1 << len(EDGES)):
        blocked = subset(block_mask)
        for source, target in product(NODES, repeat=2):
            actual = finder.find_paths(source, target, blocked)
            assert len(actual) == len(set(actual))
            assert set(actual) == expected_paths(source, target, edges, blocked), (
                graph_mask, block_mask, source, target
            )


def test_simultaneous_searches_do_not_share_blocks_or_visited_subnets():
    graph = {"a": ["b", "c"], "b": ["c"], "c": []}
    finder = AttackPathFinder(graph)
    blocked = frozenset({("a", "c")})

    def search(index):
        return finder.find_paths("a", "c", blocked if index % 2 else ())

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = tuple(pool.map(search, range(40)))
    for index, result in enumerate(results):
        assert result == (
            (("a", "b", "c"),) if index % 2 else (("a", "b", "c"), ("a", "c"))
        )
