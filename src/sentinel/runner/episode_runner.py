"""EpisodeRunner: plays one whole CC4 episode with one Policy per defender."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional

from sentinel.comm.message_bus import MessageBus
from sentinel.model.action import Action, ActionType
from sentinel.model.message import Message
from sentinel.report.audit_log import AuditEntry, AuditLog
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, DefenderPolicy
from sentinel.runner.env_adapter import EnvAdapter
from sentinel.runner.observation_builder import ObservationBuilder
from sentinel.runner.scenario_config import ScenarioConfig
from sentinel.runner.score_keeper import ScoreKeeper
from sentinel.runner.step_pool import MAX_WORKERS, StepPool

PolicyFactory = Callable[[str, ActionCatalog], DefenderPolicy]

REASON_POLICY = "policy decision"
REASON_BUSY = "defender busy: previous action still running"
REASON_REPLACED = "requested action not usable: slept instead"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class EpisodeResult:
    """The outcome of one episode (FR-15, FR-16).

    Abstraction function:
        AF(seed, steps, team_total, team_history, sent, replaced, skipped) is an episode that
        was played with random seed `seed` for `steps` environment steps. team_history[i] is
        the team reward at step i + 1 and team_total is their sum. `sent` counts the actions
        that were actually sent to the simulator, over all defenders and steps, by action
        type name. `replaced` counts decisions where an unusable action was swapped for Sleep
        and `skipped` counts decisions skipped because the defender was busy. `messages` counts
        the messages the defenders posted on the MessageBus (0 when messaging was off).

    Rep invariant:
      - seed and steps are integers (not bools), seed >= 0 and steps >= 0.
      - team_history is a tuple of floats with len(team_history) == steps.
      - team_total is a float equal (within rounding) to the sum of team_history.
      - sent is a tuple of (name, count) pairs, sorted by name, with distinct names and
        counts >= 1.
      - replaced and skipped are integers >= 0 and not more than the sum of the counts in sent.
      - messages is an integer >= 0 and not more than the sum of the counts in sent (each
        defender posts at most one message per step, and sends exactly one action per step).

    Representation exposure: none. All fields are immutable (numbers and tuples).
    """

    seed: int
    steps: int
    team_total: float
    team_history: tuple[float, ...]
    sent: tuple[tuple[str, int], ...]
    replaced: int
    skipped: int
    messages: int = 0

    def __post_init__(self) -> None:
        """Validates a new result.

        Requires: nothing about the arguments.
        Ensures: the result satisfies its rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        if not _is_int(self.seed) or self.seed < 0:
            raise ValueError("seed must be an integer >= 0")
        if not _is_int(self.steps) or self.steps < 0:
            raise ValueError("steps must be an integer >= 0")
        if not isinstance(self.team_history, tuple) or len(self.team_history) != self.steps:
            raise ValueError("team_history must be a tuple with one value per step")
        if not all(isinstance(v, float) for v in self.team_history):
            raise ValueError("team_history values must be floats")
        if not isinstance(self.team_total, float) or abs(self.team_total - sum(self.team_history)) > 1e-6:
            raise ValueError("team_total must be the sum of team_history")
        if not isinstance(self.sent, tuple) or not all(
            isinstance(p, tuple) and len(p) == 2 and isinstance(p[0], str) and _is_int(p[1]) and p[1] >= 1
            for p in self.sent
        ):
            raise ValueError("sent must be a tuple of (name, count) pairs with counts >= 1")
        names = [p[0] for p in self.sent]
        if names != sorted(set(names)):
            raise ValueError("sent must be sorted by name, without repeated names")
        if not _is_int(self.replaced) or not _is_int(self.skipped) or self.replaced < 0 or self.skipped < 0:
            raise ValueError("replaced and skipped must be integers >= 0")
        if self.replaced > sum(p[1] for p in self.sent) or self.skipped > sum(p[1] for p in self.sent):
            raise ValueError("replaced and skipped cannot exceed the number of decisions")
        if not _is_int(self.messages) or self.messages < 0 or self.messages > sum(p[1] for p in self.sent):
            raise ValueError("messages must be an integer >= 0 and not more than the number of decisions")

    def count(self, action_type: ActionType) -> int:
        """How many times an action type was sent in this episode.

        Requires: action_type is an ActionType.
        Ensures: the result is >= 0 and is 0 for a type that was never sent.

        Args:
            action_type: The kind of action to count, such as ActionType.RESTORE.

        Returns:
            The number of times it was sent, over all defenders and steps.

        Raises:
            ValueError: if action_type is not an ActionType.
        """
        if not isinstance(action_type, ActionType):
            raise ValueError("action_type must be an ActionType")
        return dict(self.sent).get(action_type.name, 0)


class EpisodeRunner:
    """Plays full episodes: raw observation -> Defender -> action number -> step -> score.

    At every step, for each defender in sorted name order, the runner builds an Observation,
    lets the Defender choose a Move, and records the decision in the audit log (if one is
    given). It then sends all five action numbers to the simulator and adds the shared
    reward to a ScoreKeeper. With messaging=True the defenders also talk (see run()). Each call to run() starts a new episode with new ActionCatalogs
    (which hosts exist depends on the episode) and new policies from the factory, so no
    memory is carried over from one episode to the next.

    Abstraction function:
        AF(_adapter, _config, _factory, _audit) is a runner that plays episodes on the
        simulator behind _adapter, with the policy for each defender made by _factory and
        decisions recorded in _audit (or not recorded when _audit is None).

    Rep invariant:
      - _adapter is an EnvAdapter built with _config, and _config is a ScenarioConfig.
      - _factory is callable.
      - _audit is None or an AuditLog.
      - _workers is an integer from 1 to MAX_WORKERS and _timeout is None or a number > 0.
      - _messaging is a bool.

    Representation exposure: none of the fields is returned. The audit log is shared on
    purpose: the caller who passed it in reads it. Results are immutable EpisodeResults.
    """

    def __init__(
        self,
        env: Any,
        config: ScenarioConfig,
        policy_factory: PolicyFactory,
        audit: Optional[AuditLog] = None,
        workers: int = 1,
        timeout: Optional[float] = None,
        messaging: bool = False,
    ) -> None:
        """Creates a runner around a CC4 wrapper.

        Requires: env has reset(), step() and action_labels() like BlueFixedActionWrapper;
        config is the ScenarioConfig that env was made with; policy_factory is callable as
        policy_factory(agent, catalog) and returns an object with decide(observation);
        audit is None or an AuditLog. workers is an integer from 1 to MAX_WORKERS (1 for
        serial execution). timeout is None or a number > 0 (seconds allowed for one step).
        messaging is a bool (True lets policies that have compose() and receive() methods
        talk through a MessageBus).
        Ensures: no episode has been played and nothing is recorded. The result of an episode
        does not depend on workers.

        Args:
            env: The wrapper (or a fake with the same three methods).
            config: The seed and episode length of the scenario.
            policy_factory: Makes a fresh policy for one defender at the start of an episode.
            audit: Where to record every decision, or None.
            workers: Maximum number of defender decisions running at once, from 1 to 4.
            timeout: Seconds one step of decisions may take, or None for no limit.
            messaging: Whether defenders exchange messages through a MessageBus.

        Raises:
            ValueError: if env lacks a method, config is not a ScenarioConfig, policy_factory is
                not callable, audit is neither None nor an AuditLog, workers is not an integer
                from 1 to MAX_WORKERS, timeout is neither None nor a positive number, or
                messaging is not a bool.
        """
        if not isinstance(config, ScenarioConfig):
            raise ValueError("config must be a ScenarioConfig")
        if not callable(policy_factory):
            raise ValueError("policy_factory must be callable")
        if audit is not None and not isinstance(audit, AuditLog):
            raise ValueError("audit must be None or an AuditLog")
        self._adapter = EnvAdapter(env, config)
        self._config = config
        self._factory = policy_factory
        self._audit = audit
        StepPool(workers, timeout).close()  # raises ValueError for a bad workers or timeout
        if not isinstance(messaging, bool):
            raise ValueError("messaging must be a bool")
        self._messaging = messaging
        self._workers = workers
        self._timeout = timeout
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert isinstance(self._adapter, EnvAdapter), "adapter must be an EnvAdapter"
        assert isinstance(self._config, ScenarioConfig), "config must be a ScenarioConfig"
        assert callable(self._factory), "policy factory must be callable"
        assert self._audit is None or isinstance(self._audit, AuditLog), "audit must be None or an AuditLog"
        assert _is_int(self._workers) and 1 <= self._workers <= MAX_WORKERS, "worker count out of range"
        assert self._timeout is None or (not isinstance(self._timeout, bool)
                                         and isinstance(self._timeout, (int, float)) and self._timeout > 0), \
            "timeout must be None or > 0"
        assert isinstance(self._messaging, bool), "messaging must be a bool"
        return True

    def run(self) -> EpisodeResult:
        """Plays one whole episode and returns its result.

        Requires: the wrapper can be reset, and the policies returned by the factory return an
        Action from decide(). If messaging is on, a policy may also have receive(messages) and
        compose(observation) methods; a policy without them simply stays silent.
        Ensures: all five defenders decided using up to `workers` threads, and
        the result is identical to a run without threads; the episode has been played until the simulator reported it over (at most
        config.last_step() steps); every decision of every defender has been recorded in the
        audit log, step by step and in sorted defender order; the result's team_total is the
        shared reward added up once. With messaging on, a new MessageBus is made for the episode
        and, at every step: each policy with receive() is given the inbox of the previous step
        (before any decision); after the decisions, each policy with compose() is asked for a
        message, in sorted defender order, and the messages are posted; then the bus advances, so
        they are delivered in the next step only. Messages never change an action by themselves.

        Returns:
            The result of the episode.

        Raises:
            ValueError: if the simulator or a policy breaks its contract (a wrong-shaped
                reply, rewards that differ between defenders, a policy that does not return an
                Action, a composed message that is not a Message or names another sender).
            TimeoutError: if one step of decisions took longer than the timeout.
        """
        assert self._check_rep()
        raw = self._adapter.reset()
        agents = self._adapter.agents()
        catalogs = {a: ActionCatalog(self._adapter.labels(a)) for a in agents}
        policies = {a: self._factory(a, catalogs[a]) for a in agents}
        defenders = {a: Defender(a, catalogs[a], policies[a]) for a in agents}
        bus = MessageBus() if self._messaging else None
        posted = 0
        builder = ObservationBuilder(self._config.steps)
        keeper = ScoreKeeper(agents)
        sent: Counter[str] = Counter()
        replaced = skipped = 0
        step = 0
        pool = StepPool(self._workers, self._timeout)
        try:
            while not self._adapter.is_done():
                observations = {a: builder.build(raw[a], a, step) for a in agents}
                if bus is not None:
                    for agent in agents:
                        receive = getattr(policies[agent], "receive", None)
                        if callable(receive):
                            receive(bus.inbox(agent))
                moves = pool.choose_all(defenders, observations)
                if bus is not None:
                    for agent in agents:
                        compose = getattr(policies[agent], "compose", None)
                        message = compose(observations[agent]) if callable(compose) else None
                        if message is None:
                            continue
                        if not isinstance(message, Message) or message.sender != agent:
                            raise ValueError(f"{agent} must send a Message with sender {agent!r}")
                        bus.post(message)
                        posted += 1
                    bus.advance()
                indexes: dict[str, int] = {}
                for agent in agents:
                    move = moves[agent]
                    indexes[agent] = move.index
                    actually_sent = Action(ActionType.SLEEP) if (move.replaced or move.skipped) else move.action
                    sent[actually_sent.type.name] += 1
                    replaced += move.replaced
                    skipped += move.skipped
                    if self._audit is not None:
                        reason = REASON_BUSY if move.skipped else REASON_REPLACED if move.replaced else REASON_POLICY
                        self._audit.record(AuditEntry(step=step, agent=agent, action=move.action, reason=reason,
                                                      replaced=move.replaced, skipped=move.skipped))
                output = self._adapter.step(indexes)
                keeper.add(output.rewards)
                raw = output.raw
                step += 1
        finally:
            pool.close()
        history = keeper.team_history()
        result = EpisodeResult(
            seed=self._config.seed,
            steps=keeper.steps(),
            team_total=keeper.team_total(),
            team_history=history,
            sent=tuple(sorted(sent.items())),
            replaced=replaced,
            skipped=skipped,
            messages=posted,
        )
        assert self._check_rep()
        return result
