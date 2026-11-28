import pytest
from sentinel.model.action import Action, ActionType
from sentinel.runner.action_catalog import ActionCatalog, parse_label

DEST = "restricted_zone_a_subnet"
H0 = "restricted_zone_a_subnet_server_host_0"
H3 = "restricted_zone_a_subnet_server_host_3"

# Label text copied from the real wrapper output (probe_labels.py).
LABELS = [
    "Analyse restricted_zone_a_subnet_server_host_0",                                                  # 0
    "[Invalid] Analyse restricted_zone_a_subnet_server_host_3",                                        # 1
    "BlockTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- admin_network_subnet (10.0.90.0/24)",  # 2
    "BlockTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- internet_subnet (10.0.30.0/24)",       # 3
    "AllowTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- admin_network_subnet (10.0.90.0/24)",  # 4
    "DeployDecoy restricted_zone_a_subnet_server_host_0",                                              # 5
    "Monitor",                                                                                         # 6
    "Remove restricted_zone_a_subnet_server_host_0",                                                   # 7
    "Restore restricted_zone_a_subnet_server_host_0",                                                  # 8
    "Sleep",                                                                                           # 9
]


@pytest.fixture
def catalog():
    return ActionCatalog(LABELS)


USABLE = [
    (Action(ActionType.ANALYSE, H0), 0),
    (Action(ActionType.BLOCK_TRAFFIC, DEST, "admin_network_subnet"), 2),
    (Action(ActionType.BLOCK_TRAFFIC, DEST, "internet_subnet"), 3),
    (Action(ActionType.ALLOW_TRAFFIC, DEST, "admin_network_subnet"), 4),
    (Action(ActionType.DEPLOY_DECOY, H0), 5),
    (Action(ActionType.MONITOR), 6),
    (Action(ActionType.REMOVE, H0), 7),
    (Action(ActionType.RESTORE, H0), 8),
    (Action(ActionType.SLEEP), 9),
]


@pytest.mark.parametrize("action,index", USABLE)
def test_to_index_finds_each_usable_action(catalog, action, index):
    assert catalog.is_valid(action)
    assert catalog.to_index(action) == index


def test_an_invalid_label_is_not_usable(catalog):
    action = Action(ActionType.ANALYSE, H3)
    assert not catalog.is_valid(action)
    with pytest.raises(ValueError):
        catalog.to_index(action)


@pytest.mark.parametrize("action", [
    Action(ActionType.REMOVE, "no_such_host"),
    Action(ActionType.BLOCK_TRAFFIC, DEST, "no_such_subnet"),
])
def test_an_unknown_action_is_not_usable(catalog, action):
    assert not catalog.is_valid(action)
    with pytest.raises(ValueError):
        catalog.to_index(action)


def test_index_or_sleep_for_a_usable_action(catalog):
    assert catalog.index_or_sleep(Action(ActionType.REMOVE, H0)) == (7, False)


@pytest.mark.parametrize("action", [
    Action(ActionType.ANALYSE, H3),
    Action(ActionType.REMOVE, "no_such_host"),
])
def test_index_or_sleep_replaces_a_bad_action_with_sleep(catalog, action):
    assert catalog.index_or_sleep(action) == (9, True)


def test_valid_actions_skip_invalid_labels_and_keep_order(catalog):
    actions = catalog.valid_actions()
    assert isinstance(actions, tuple)
    assert len(actions) == 9
    assert Action(ActionType.ANALYSE, H3) not in actions
    assert actions[0] == Action(ActionType.ANALYSE, H0)
    assert actions[-1] == Action(ActionType.SLEEP)


def test_size_counts_every_label(catalog):
    assert len(catalog) == 10


def test_sleep_index(catalog):
    assert catalog.sleep_index() == 9


@pytest.mark.parametrize("labels", [
    [],
    ["Monitor"],
    ["Monitor", "[Invalid] Sleep"],
    ["Sleep", "Sleep"],
    ["Sleep", "Teleport host_0"],
])
def test_rejects_bad_label_lists(labels):
    with pytest.raises(ValueError):
        ActionCatalog(labels)


def test_copies_the_labels():
    labels = list(LABELS)
    cat = ActionCatalog(labels)
    labels.clear()
    assert cat.to_index(Action(ActionType.SLEEP)) == 9


@pytest.mark.parametrize("label,action,valid", [
    ("Sleep", Action(ActionType.SLEEP), True),
    ("Monitor", Action(ActionType.MONITOR), True),
    ("Analyse host_0", Action(ActionType.ANALYSE, "host_0"), True),
    ("[Invalid] Remove host_3", Action(ActionType.REMOVE, "host_3"), False),
    ("BlockTrafficZone a_subnet (10.0.26.0/24) <- b_subnet (10.0.90.0/24)",
     Action(ActionType.BLOCK_TRAFFIC, "a_subnet", "b_subnet"), True),
    ("[Invalid] AllowTrafficZone a_subnet (10.0.26.0/24) <- b_subnet (10.0.90.0/24)",
     Action(ActionType.ALLOW_TRAFFIC, "a_subnet", "b_subnet"), False),
])
def test_parse_label(label, action, valid):
    assert parse_label(label) == (action, valid)


@pytest.mark.parametrize("label", [
    "", "   ", "[Invalid] ", None, 5,
    "Teleport host_0",
    "Analyse",
    "Analyse a b",
    "Sleep now",
    "Monitor x",
    "BlockTrafficZone a_subnet <- b_subnet",
    "BlockTrafficZone a_subnet (10.0.26.0/24) b_subnet (10.0.90.0/24)",
    "BlockTrafficZone a_subnet (10.0.26.0/24) <- a_subnet (10.0.26.0/24)",
])
def test_parse_label_rejects_text_it_does_not_understand(label):
    with pytest.raises(ValueError):
        parse_label(label)