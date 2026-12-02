"""FR-20: all directed subnet paths, blocked routes and input boundaries."""

import pytest

from sentinel.analysis.attack_paths import AttackPathFinder


def branching_graph():
    return {
        "entry": ["office", "public"],
        "office": ["critical"],
        "public": ["critical"],
        "critical": [],
    }


def test_finds_every_path_in_neighbor_order():
    finder = AttackPathFinder(branching_graph())
    assert finder.find_paths("entry", "critical") == (
        ("entry", "office", "critical"),
        ("entry", "public", "critical"),
    )


def test_returns_longer_paths_as_well_as_the_direct_path():
    graph = branching_graph()
    graph["entry"].insert(0, "critical")
    assert AttackPathFinder(graph).find_paths("entry", "critical") == (
        ("entry", "critical"),
        ("entry", "office", "critical"),
        ("entry", "public", "critical"),
    )


def test_links_are_directed():
    finder = AttackPathFinder({"a": ["b"], "b": []})
    assert finder.find_paths("a", "b") == (("a", "b"),)
    assert finder.find_paths("b", "a") == ()


def test_blocking_one_route_preserves_the_other_path():
    finder = AttackPathFinder(branching_graph())
    assert finder.find_paths("entry", "critical", {("office", "critical")}) == (
        ("entry", "public", "critical"),
    )


def test_blocking_every_exit_returns_no_paths():
    finder = AttackPathFinder(branching_graph())
    assert finder.find_paths("entry", "critical", (
        ("entry", "office"), ("entry", "public"),
    )) == ()


def test_a_block_is_directional_and_does_not_persist_between_searches():
    finder = AttackPathFinder({"a": ["b"], "b": ["a"]})
    assert finder.find_paths("a", "b", [("a", "b")]) == ()
    assert finder.find_paths("b", "a", [("a", "b")]) == (("b", "a"),)
    assert finder.find_paths("a", "b") == (("a", "b"),)


def test_cycles_and_self_links_do_not_repeat_subnets():
    finder = AttackPathFinder({
        "a": ["a", "b"], "b": ["a", "b", "c"], "c": ["a"],
    })
    assert finder.find_paths("a", "c") == (("a", "b", "c"),)


def test_a_subnet_can_be_visited_again_on_a_different_path():
    finder = AttackPathFinder({
        "a": ["b", "c"], "b": ["c", "d"], "c": ["b", "d"], "d": [],
    })
    assert finder.find_paths("a", "d") == (
        ("a", "b", "c", "d"), ("a", "b", "d"),
        ("a", "c", "b", "d"), ("a", "c", "d"),
    )


def test_disconnected_target_returns_no_paths():
    finder = AttackPathFinder({"a": ["b"], "b": ["a"], "c": []})
    assert finder.find_paths("a", "c") == ()


def test_starting_at_the_destination_returns_the_zero_edge_path():
    finder = AttackPathFinder({"a": ["b"], "b": ["a"]})
    assert finder.find_paths("a", "a", [("a", "b")]) == (("a",),)
    assert AttackPathFinder({"a": []}).find_paths("a", "a") == (("a",),)


def test_stops_at_the_destination_instead_of_following_its_links():
    finder = AttackPathFinder({"a": ["b"], "b": ["c"], "c": ["b"]})
    assert finder.find_paths("a", "b") == (("a", "b"),)


def test_duplicate_links_do_not_duplicate_paths():
    finder = AttackPathFinder({"a": ["b", "b"], "b": []})
    assert finder.find_paths("a", "b") == (("a", "b"),)


def test_nine_subnet_chain_uses_every_subnet():
    nodes = tuple(f"subnet_{i}" for i in range(9))
    graph = {node: list(nodes[i + 1:i + 2]) for i, node in enumerate(nodes)}
    assert AttackPathFinder(graph).find_paths(nodes[0], nodes[-1]) == (nodes,)


def test_empty_graph_is_valid_but_has_no_known_endpoints():
    finder = AttackPathFinder({})
    assert finder._check_rep() is True
    with pytest.raises(ValueError):
        finder.find_paths("a", "b")


@pytest.mark.parametrize("graph", [None, [], "graph", 1])
def test_graph_must_be_a_mapping(graph):
    with pytest.raises(ValueError):
        AttackPathFinder(graph)


@pytest.mark.parametrize("name", ["", " \t", None, 1, False])
def test_subnet_names_must_be_nonblank_strings(name):
    with pytest.raises(ValueError):
        AttackPathFinder({name: []})


@pytest.mark.parametrize("neighbors", [None, "b", b"b", {"b"}, {"b": 1}, 1])
def test_neighbor_collections_must_be_sequences(neighbors):
    with pytest.raises(ValueError):
        AttackPathFinder({"a": neighbors, "b": []})


@pytest.mark.parametrize("neighbor", ["missing", "", " ", None, 1, [], True])
def test_every_neighbor_must_name_a_declared_subnet(neighbor):
    with pytest.raises(ValueError):
        AttackPathFinder({"a": [neighbor]})


@pytest.mark.parametrize("field", ["source", "target"])
@pytest.mark.parametrize("endpoint", ["missing", "", " ", None, 1, [], True])
def test_search_rejects_invalid_or_unknown_endpoints(field, endpoint):
    kwargs = {"source": "entry", "target": "critical", field: endpoint}
    with pytest.raises(ValueError):
        AttackPathFinder(branching_graph()).find_paths(**kwargs)


@pytest.mark.parametrize("blocked", [
    None, "ab", b"ab", 1, {"a": "b"},
    ["ab"], [None], [("a",)], [("a", "b", "a")],
    [("a", "missing")], [("missing", "b")], [("a", [])], [(1, "b")],
])
def test_search_rejects_malformed_blocks(blocked):
    with pytest.raises(ValueError):
        AttackPathFinder({"a": ["b"], "b": []}).find_paths("a", "b", blocked)


def test_blocks_can_be_supplied_as_a_generator_of_pairs():
    blocks = (pair for pair in [("entry", "office"), ("entry", "office")])
    assert AttackPathFinder(branching_graph()).find_paths("entry", "critical", blocks) == (
        ("entry", "public", "critical"),
    )


def test_blocks_between_known_but_unconnected_subnets_are_harmless():
    finder = AttackPathFinder(branching_graph())
    assert finder.find_paths("entry", "critical", [("office", "public")]) == (
        ("entry", "office", "critical"), ("entry", "public", "critical"),
    )


def test_invalid_input_does_not_break_subsequent_searches():
    finder = AttackPathFinder({"a": ["b"], "b": []})
    with pytest.raises(ValueError):
        finder.find_paths("a", "b", [("a", "unknown")])
    assert finder.find_paths("a", "b") == (("a", "b"),)
