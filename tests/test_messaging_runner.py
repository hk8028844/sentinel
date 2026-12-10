"""EpisodeRunner with messaging=True: defenders talk through a MessageBus (FR-14, FR-21).

How it works, in the order the runner does it at every step:
  1. each defender's policy (if it has receive) is given the inbox from the PREVIOUS step;
  2. the defenders decide (possibly on threads);
  3. each policy that has compose is asked for a message, posted in sorted defender order;
  4. the bus advances, so those messages become the inboxes of the NEXT step.

Partitions
----------
switch       : messaging off | on | not a bool
delivery     : same step not visible | next step visible | never to the sender | only one step
order        : receive < decide < compose for every defender, with and without threads
policies     : with compose/receive | without | compose returns None | wrong sender | not a Message
result       : messages counted | default 0 | bad values
fairness     : scores and audit log equal with and without messaging | threads equal serial
fresh state  : a second run starts with an empty bus
"""

import dataclasses

import pytest

from sentinel.comm.sharing_policy import SharingPolicy
from sentinel.model.action import Action, ActionType
from sentinel.model.message import BLUE_AGENTS, Message
from sentinel.report.audit_log import AuditLog
from sentinel.runner.defender import SleepPolicy
from sentinel.runner.episode_runner import EpisodeResult, EpisodeRunner
from sentinel.runner.scenario_config import ScenarioConfig

NAMES = list(BLUE_AGENTS)
H0 = "restricted_zone_a_subnet_server_host_0"
LABELS = [f"Analyse {H0}", f"Remove {H0}", "Monitor", "Sleep"]
BITS = [[False] * 8 for _ in range(4)]
SLEEP = Action(ActionType.SLEEP)


def alert_entry(host):
    return {"Interface": [{"ip_address": "10.0.26.10"}],
            "Processes": [{"Connections": [{"local_address": "10.0.26.10", "local_port": 22}]}],
            "System info": {"Hostname": host}}


class FakeSim:
    def __init__(self, length=6, alerts=None):
        self.length, self.alerts, self.t = length, alerts or {}, 0

    def reset(self):
        self.t = 0
        return ({n: {"success": "UNKNOWN"} for n in NAMES}, {n: {} for n in NAMES})

    def action_labels(self, agent):
        return list(LABELS)

    def step(self, actions):
        self.t += 1
        over = self.t >= self.length
        raw = {}
        for n in NAMES:
            raw[n] = {"action": "Sleep", "message": BITS, "success": "TRUE"}
            if (n, self.t) in self.alerts:
                raw[n][self.alerts[(n, self.t)]] = alert_entry(self.alerts[(n, self.t)])
        return (raw, {n: -1 for n in NAMES}, {n: False for n in NAMES},
                {n: over for n in NAMES}, {n: {} for n in NAMES})


class Talker:
    """Records what the runner does to it, and answers from `say`."""

    def __init__(self, agent, log, say=None):
        self.agent, self.log, self.say = agent, log, say or (lambda obs: None)
        self.inboxes = {}
        self.pending = ()

    def receive(self, messages):
        self.log.append((self.agent, "receive"))
        self.pending = messages

    def decide(self, observation):
        self.log.append((self.agent, "decide"))
        self.inboxes[observation.step] = self.pending
        return SLEEP

    def compose(self, observation):
        self.log.append((self.agent, "compose"))
        return self.say(observation)


class Quiet:
    """A policy with neither compose nor receive."""

    def decide(self, observation):
        return SLEEP


def runner(sim=None, factory=None, messaging=True, audit=None, workers=1, steps=500):
    return EpisodeRunner(sim or FakeSim(), ScenarioConfig(seed=1, steps=steps),
                         factory or (lambda a, c: SleepPolicy()), audit,
                         workers=workers, timeout=10 if workers > 1 else None, messaging=messaging)


def talkers(say=None):
    made, log = {}, []

    def factory(agent, catalog):
        made[agent] = Talker(agent, log, say)
        return made[agent]
    return factory, made, log


def sharers():
    return lambda agent, catalog: SharingPolicy(SleepPolicy())


# ---- the switch -------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [1, 0, "yes", None, [True]])
def test_messaging_must_be_a_bool(bad):
    with pytest.raises(ValueError):
        runner(messaging=bad)


def test_with_messaging_off_nobody_is_asked_to_send_or_receive():
    factory, made, log = talkers(lambda obs: Message(obs.agent, (True,) * 8))
    result = runner(factory=factory, messaging=False).run()
    assert result.messages == 0
    assert not any(kind in ("receive", "compose") for _, kind in log)
    assert any(kind == "decide" for _, kind in log)


def test_messaging_is_off_by_default():
    r = EpisodeRunner(FakeSim(length=3), ScenarioConfig(), lambda a, c: SleepPolicy())
    assert r.run().messages == 0


# ---- delivery ---------------------------------------------------------------------------------

def say_hello(observation):
    return Message(observation.agent, (True,) + (False,) * 7)


def test_the_first_step_inbox_is_empty():
    factory, made, _ = talkers(say_hello)
    runner(FakeSim(length=4), factory).run()
    assert all(made[a].inboxes[0] == () for a in NAMES)


def test_a_message_sent_in_step_t_arrives_in_step_t_plus_1_and_not_earlier():
    factory, made, _ = talkers(lambda obs: say_hello(obs) if obs.agent == "blue_agent_1" and obs.step == 2 else None)
    runner(FakeSim(length=6), factory).run()
    for a in NAMES:
        if a == "blue_agent_1":
            assert all(made[a].inboxes[s] == () for s in range(6))
        else:
            assert [len(made[a].inboxes[s]) for s in range(6)] == [0, 0, 0, 1, 0, 0]
            assert made[a].inboxes[3][0].sender == "blue_agent_1"


def test_a_sender_never_receives_its_own_message_and_inboxes_are_ordered():
    factory, made, _ = talkers(say_hello)
    runner(FakeSim(length=4), factory).run()
    for a in NAMES:
        senders = [m.sender for m in made[a].inboxes[2]]
        assert a not in senders
        assert senders == [x for x in NAMES if x != a]


def test_messages_last_only_one_step():
    factory, made, _ = talkers(lambda obs: say_hello(obs) if obs.step == 0 else None)
    runner(FakeSim(length=5), factory).run()
    assert [len(made["blue_agent_0"].inboxes[s]) for s in range(5)] == [0, 4, 0, 0, 0]


# ---- order ------------------------------------------------------------------------------------

@pytest.mark.parametrize("workers", [1, 5])
def test_every_defender_gets_receive_then_decide_then_compose_each_step(workers):
    factory, made, log = talkers(say_hello)
    runner(FakeSim(length=5), factory, workers=workers).run()
    for a in NAMES:
        kinds = [k for who, k in log if who == a]
        assert kinds == ["receive", "decide", "compose"] * 5


def test_compose_is_called_in_sorted_defender_order_each_step():
    factory, made, log = talkers(say_hello)
    runner(FakeSim(length=3), factory, workers=5).run()
    composes = [who for who, k in log if k == "compose"]
    assert composes == NAMES * 3


# ---- policies of different kinds --------------------------------------------------------------

def test_a_policy_without_compose_or_receive_is_allowed():
    result = runner(factory=lambda a, c: Quiet()).run()
    assert result.messages == 0 and result.steps == 6


def test_a_mix_of_talking_and_quiet_policies_works():
    factory, made, _ = talkers(say_hello)
    mixed = lambda a, c: Quiet() if a == "blue_agent_4" else factory(a, c)
    result = runner(FakeSim(length=4), mixed).run()
    assert result.messages == 4 * 4


def test_compose_may_return_none_to_stay_silent():
    factory, made, _ = talkers(lambda obs: None)
    assert runner(factory=factory).run().messages == 0


def test_compose_returning_a_message_with_another_sender_is_rejected():
    # Only blue_agent_0 impersonates, and nobody else posts, so the ONLY thing that can reject
    # this is the runner's own sender check (not the bus's "already posted" check).
    factory, _, _ = talkers(lambda obs: Message("blue_agent_1", (False,) * 8) if obs.agent == "blue_agent_0" else None)
    with pytest.raises(ValueError, match="must send a Message with sender"):
        runner(factory=factory).run()


@pytest.mark.parametrize("bad", ["hello", 5, (True,) * 8])
def test_compose_returning_something_that_is_not_a_message_is_rejected(bad):
    factory, _, _ = talkers(lambda obs: bad)
    with pytest.raises(ValueError):
        runner(factory=factory).run()


def test_a_runner_can_run_again_after_a_rejected_message():
    factory, _, _ = talkers(lambda obs: "bad")
    r = runner(factory=factory)
    with pytest.raises(ValueError):
        r.run()
    good, _, _ = talkers(say_hello)
    assert runner(FakeSim(length=3), good).run().messages == 15


# ---- the result -------------------------------------------------------------------------------

def test_messages_are_counted_once_per_posted_message():
    result = runner(FakeSim(length=6), sharers()).run()
    assert result.steps == 6 and result.messages == 5 * 6


def test_a_new_result_defaults_to_zero_messages():
    r = EpisodeResult(seed=1, steps=1, team_total=-1.0, team_history=(-1.0,), sent=(("SLEEP", 5),),
                      replaced=0, skipped=0)
    assert r.messages == 0


def good(**changes):
    fields = dict(seed=1, steps=2, team_total=-3.0, team_history=(-1.0, -2.0),
                  sent=(("SLEEP", 10),), replaced=0, skipped=0, messages=4)
    fields.update(changes)
    return EpisodeResult(**fields)


def test_a_result_with_messages_is_valid_and_immutable():
    r = good()
    assert r.messages == 4
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.messages = 1


@pytest.mark.parametrize("bad", [-1, True, 1.0, "4", None, 11])
def test_a_result_with_a_bad_message_count_is_rejected(bad):
    with pytest.raises(ValueError):
        good(messages=bad)


def test_the_message_count_may_equal_the_number_of_decisions():
    assert good(messages=10).messages == 10


# ---- fairness: talking must not change anything that was already measured ---------------------

def test_sharing_policies_give_the_same_score_and_actions_as_silent_ones():
    quiet = runner(FakeSim(length=8, alerts={("blue_agent_1", 3): H0}), lambda a, c: SleepPolicy(), messaging=False).run()
    talk = runner(FakeSim(length=8, alerts={("blue_agent_1", 3): H0}), sharers(), messaging=True).run()
    assert (talk.team_total, talk.team_history, talk.sent, talk.replaced, talk.skipped) == \
           (quiet.team_total, quiet.team_history, quiet.sent, quiet.replaced, quiet.skipped)
    assert talk.messages == 5 * 8 and quiet.messages == 0


@pytest.mark.parametrize("workers", [2, 5, 8])
def test_threads_give_exactly_the_same_result_and_audit_log_when_defenders_talk(workers):
    serial_audit, threaded_audit = AuditLog(), AuditLog()
    alerts = {("blue_agent_1", 3): H0, ("blue_agent_4", 5): H0}
    serial = runner(FakeSim(length=10, alerts=alerts), sharers(), audit=serial_audit).run()
    parallel = runner(FakeSim(length=10, alerts=alerts), sharers(), audit=threaded_audit, workers=workers).run()
    assert serial == parallel
    assert serial_audit.entries() == threaded_audit.entries()


def test_repeated_threaded_talking_runs_always_agree():
    results = {runner(FakeSim(length=10, alerts={("blue_agent_2", 4): H0}), sharers(), workers=5).run()
               for _ in range(10)}
    assert len(results) == 1


def test_sharing_policies_hear_an_alert_one_step_after_it_happens():
    made = {}

    def factory(agent, catalog):
        made[agent] = SharingPolicy(SleepPolicy())
        return made[agent]

    # Episode of 6 steps (0..5). blue_agent_1 sees an alert at step 4, composes bit 0 then;
    # everybody else receives it at the start of step 5, which is the last inbox of the run.
    runner(FakeSim(length=6, alerts={("blue_agent_1", 4): H0}), factory).run()
    for agent, policy in made.items():
        if agent == "blue_agent_1":
            assert policy.alerts_heard() == 0
        else:
            assert policy.alerts_heard() == 1
            assert [m.sender for m in policy.heard() if m.payload[0]] == ["blue_agent_1"]


# ---- fresh state ------------------------------------------------------------------------------

def test_a_second_run_starts_with_an_empty_bus():
    factory, made, _ = talkers(say_hello)
    r = runner(FakeSim(length=4), factory)
    r.run()
    first_run = dict(made)
    r.run()
    assert all(made[a] is not first_run[a] for a in NAMES)          # new policies
    assert all(made[a].inboxes[0] == () for a in NAMES)             # nothing carried over


# ---- rep --------------------------------------------------------------------------------------

def test_a_broken_messaging_flag_is_noticed_by_run():
    r = runner()
    r._messaging = 1
    with pytest.raises(AssertionError):
        r.run()
