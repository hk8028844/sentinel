# UML update (classes added after Sentinel_UML_v0.5)

Mermaid renders directly on GitHub. Dependencies point from the user to the used class.

```mermaid
classDiagram
    class ActionType {
        <<enumeration>>
        steps() int
        needs_target() bool
        needs_source() bool
    }
    class Action {
        <<immutable>>
        +type ActionType
        +target str
        +source str
        +label() str
    }
    class SecurityEvent {
        <<immutable>>
        +step int
        +host str
        +local_ip str
        +local_port int
        +remote_ip str
        +remote_port int
        +pid int
    }
    class Message {
        <<immutable>>
        +sender str
        +payload tuple~bool~
    }
    class MessageCodec {
        +encode(message) tuple~bool~
        +decode(sender, payload) Message
        +pack(messages) tuple
        +unpack(block, senders) tuple~Message~
    }
    class FileFinding {
        <<immutable>>
        +step int
        +host str
        +name str
        +path str
        +density float
    }
    class Observation {
        <<immutable>>
        +step int
        +agent str
        +phase int
        +success str
        +last_action str
        +events tuple~SecurityEvent~
        +findings tuple~FileFinding~
        +messages tuple
        +busy bool
        +events_on(host) tuple
        +findings_on(host) tuple
        +alert_hosts() tuple
    }
    class ObservationBuilder {
        -_total_steps int
        +build(raw, agent, step) Observation
    }
    class ActionCatalog {
        -_by_action dict
        -_usable tuple
        +is_valid(action) bool
        +to_index(action) int
        +index_or_sleep(action) tuple
        +sleep_index() int
        +valid_actions() tuple
    }
    class DefenderPolicy {
        <<interface>>
        +decide(observation) Action
    }
    class SleepPolicy
    class Move {
        <<immutable>>
        +index int
        +action Action
        +replaced bool
        +skipped bool
    }
    class Defender {
        -_agent str
        +agent str
        +choose(observation) Move
    }
    class AuditEntry {
        <<immutable>>
        +step int
        +agent str
        +action Action
        +reason str
        +replaced bool
        +skipped bool
        +sent_action Action
    }
    class AuditLog {
        -_entries list~AuditEntry~
        -_lock Lock
        +record(entry) None
        +entries() tuple~AuditEntry~
    }

    Action --> ActionType
    Observation o-- SecurityEvent
    Observation o-- FileFinding
    MessageCodec ..> Message : creates and reads
    ObservationBuilder ..> Observation : creates
    ObservationBuilder ..> SecurityEvent : creates
    ObservationBuilder ..> FileFinding : creates
    ActionCatalog o-- Action
    DefenderPolicy <|.. SleepPolicy
    DefenderPolicy <|.. PolicyEngine
    Defender --> ActionCatalog
    Defender --> DefenderPolicy
    Defender ..> Observation : reads
    Defender ..> Move : creates
    Move --> Action
    AuditEntry --> Action
    AuditLog o-- AuditEntry
```

## Audit log (FR-22)

`sentinel.report.audit_log` provides `AuditEntry` and `AuditLog`. Entries retain the
requested `action`, the caller's short `reason`, and the Move's `replaced` / `skipped`
flags. `sent_action` returns Sleep when a request was replaced, so reports can show
both the original request and what was actually sent. A skipped entry must request
Sleep, matching the Defender's busy handling.

The future runner can record a decision after `defender.choose(observation)`:

```python
from sentinel.report.audit_log import AuditEntry, AuditLog

log = AuditLog()  # one log per episode, created outside the step loop
move = defender.choose(observation)
log.record(AuditEntry(
    step=observation.step,
    agent=observation.agent,
    action=move.action,
    reason="Previous action is running" if move.skipped else "Sleep baseline",
    replaced=move.replaced,
    skipped=move.skipped,
))
snapshot = log.entries()
```

The example reason is for SleepPolicy; other callers supply their own short reason,
including why a request was replaced. The log does not generate policy explanations.

Recording and snapshots use one lock. Entries are immutable, and snapshots are tuples
that remain unchanged after later appends. The log preserves recording order and
includes no wall-clock timestamps. Concurrent calls are ordered by lock acquisition;
the future runner must collect decisions and record them in a fixed defender order
when equal seeded runs need equal logs. This feature does not add an episode runner,
file output, or the full concurrency stress harness.

## Run-time flow of one defender step

```mermaid
sequenceDiagram
    participant R as EpisodeRunner (planned)
    participant B as ObservationBuilder
    participant D as Defender
    participant P as Policy
    participant C as ActionCatalog
    R->>B: build(raw, agent, step)
    B-->>R: Observation
    R->>D: choose(observation)
    alt busy
        D->>C: sleep_index()
        D-->>R: Move(Sleep, skipped)
    else idle
        D->>P: decide(observation)
        P-->>D: Action
        D->>C: index_or_sleep(action)
        C-->>D: (index, replaced)
        D-->>R: Move(index, action, replaced)
    end
```

## Messages and codec (FR-14)

`sentinel.model.message.Message` is a frozen value holding a blue-agent sender ID and
exactly eight bools. `sentinel.comm.message_codec.MessageCodec` is stateless and provides:

- `encode(message)`: the eight-bit tuple, without sender metadata.
- `decode(sender, payload)`: a Message from eight Python bools or integers 0/1.
- `pack(messages)`: a tuple of payloads preserving the supplied message order.
- `unpack(block, senders)`: Messages using an explicit sender ID for each payload.

The codec supports the SRS's full four-message block, plus empty and partial blocks.
Every block has at most four distinct senders. Empty inputs represent absent messages;
an all-zero payload is retained as a Message and has no hardcoded policy meaning.
The payload bits are preserved without reserving bits for an invented policy protocol.

The [official CC4 tutorial](https://cage-challenge.github.io/cage-challenge-4/pages/tutorials/01_Getting_Started/2_Getting_Started/)
shows four incoming eight-bit arrays and identifies their senders outside the payload.
The [simulation controller](https://github.com/cage-challenge/cage-challenge-4/blob/main/CybORG/Simulator/SimulationController.py)
sends payloads in sorted sender order to connected agents. The future adapter must
provide the actual sender list; a partial block must not be labelled by simply taking
the first N of the other defenders. Supplying the receiver's own ID as a sender is a
routing error for the future adapter or MessageBus to reject.

`Observation.messages` remains a tuple of raw bit tuples. MessageCodec can decode those
normalized tuples without changing the existing observation API. For a full block
received by blue_agent_1, with sender order established by the adapter:

```python
from sentinel.comm.message_codec import MessageCodec

codec = MessageCodec()
senders = ("blue_agent_0", "blue_agent_2", "blue_agent_3", "blue_agent_4")
messages = codec.unpack(observation.messages, senders)
assert codec.pack(messages) == observation.messages
```

Message construction rejects mutable payloads. Decoding copies lists into bool tuples,
and rejects invalid values such as 2, -1, strings or floats rather than coercing them
through truthiness. NumPy arrays are normalized by the adapter or ObservationBuilder
before decoding; the codec has no NumPy dependency.

For outgoing messages, encode one Message per sending agent. The
[BlueFixedActionWrapper](https://github.com/cage-challenge/cage-challenge-4/blob/main/CybORG/Agents/Wrappers/BlueFixedActionWrapper.py)
expects NumPy arrays and calls `astype(bool)`, so the future EnvAdapter must convert
the tuple with `np.asarray(codec.encode(message), dtype=bool)` before passing it to
`env.step(..., messages=...)`. `pack()` represents a received block, not that outgoing
dictionary. Delivery, mailboxes and scheduling remain part of the later MessageBus
and runner features.

## DSL classes

```mermaid
classDiagram
    class PolicyParser {
        +parse_with_errors(text, name) ParseResult
        +parse(text, name) Policy
        +parse_file_with_errors(path) ParseResult
        +parse_file(path) Policy
    }
    class AstBuilder {
        <<SentinelVisitor>>
        +visitRoot() tuple~Rule~
        +visitPolicy() Rule
        +visitCondition() Condition
        +visitCondition_exp() Condition
        +visitAction() ActionSpec
    }
    class ParseResult {
        <<immutable>>
        +policy Policy
        +issues tuple~PolicyIssue~
        +ok bool
    }
    class PolicyIssue {
        <<immutable>>
        +kind str
        +line int
        +column int
        +message str
    }
    class Policy {
        <<immutable>>
        +rules tuple~Rule~
        +name str
    }
    class Rule {
        <<immutable>>
        +name str
        +condition Condition
        +action ActionSpec
    }
    class Condition {
        <<abstract>>
    }
    class PolicyValidator {
        +errors(policy, catalog) tuple~str~
        +validate(policy, catalog) None
        +validate_action(action, catalog) None
    }
    class PolicyEngine {
        -_marks dict
        -_analysed_at dict
        -_blocked dict
        +decide(observation) Action
    }

    PolicyParser ..> AstBuilder : uses
    PolicyParser ..> ParseResult : returns
    ParseResult o-- Policy
    ParseResult o-- PolicyIssue
    Policy o-- Rule
    Rule o-- Condition
    Condition <|-- HasAlert
    Condition <|-- HasMark
    Condition <|-- CountCompare
    Condition <|-- SubnetBlocked
    Condition <|-- PhaseIs
    Condition <|-- And
    Condition <|-- Or
    Condition <|-- Not
    PolicyEngine --> PolicyValidator : checks the policy at construction
    PolicyValidator ..> Policy
    PolicyValidator ..> ActionCatalog
    PolicyEngine --> Policy
    PolicyEngine --> ActionCatalog
```

## Attack paths (FR-20)

`sentinel.analysis.attack_paths.AttackPathFinder` copies a supplied directed subnet graph
and recursively finds every simple path between a compromised source and a critical
destination. A simple path never repeats a subnet. It searches the subnet graph from
design decision D7, rather than enumerating paths between individual hosts.

```mermaid
classDiagram
    class AttackPathFinder {
        <<immutable>>
        -_links tuple
        +find_paths(source, target, blocked_routes) tuple
    }
```

Declare every subnet, including destinations with no outgoing links. Neighbors are
ordered sequences; duplicate links are removed without changing their first-seen order.
The finder preserves depth-first neighbor order in its results. The constructor rejects
unknown neighbors and invalid names instead of silently changing the topology.

```python
from sentinel.analysis.attack_paths import AttackPathFinder

graph = {
    "entry": ["office", "public"],
    "office": ["critical"],
    "public": ["critical"],
    "critical": [],
}
finder = AttackPathFinder(graph)
assert finder.find_paths("entry", "critical") == (
    ("entry", "office", "critical"),
    ("entry", "public", "critical"),
)
assert finder.find_paths("entry", "critical", {("office", "critical")}) == (
    ("entry", "public", "critical"),
)
assert finder.find_paths("critical", "entry") == ()
assert finder.find_paths("critical", "critical") == (("critical",),)
```

Blocked routes are `(source, destination)` pairs. This order differs from traffic
actions' fields: `Action.target` is the destination and `Action.source` is the source,
so a completed successful BlockTraffic action would contribute
`(action.source, action.target)`. Blocking one direction does not block the reverse.
For a bidirectional connection, supply both directed links in the graph.

Each search validates and copies its blocks. Unknown subnet names and malformed pairs
raise ValueError; duplicate blocks are harmless, as are blocks between declared but
unconnected subnets. Blocks do not persist across calls. Equal endpoints give the
one-subnet, zero-edge path, while unreachable destinations give an empty tuple.

The recursive search extends a tuple representing the current path. A neighbor already
in that path is skipped, preventing cycles. There is no global visited set: the same
subnet may belong to several different paths. All search state is local, so one finder
can answer simultaneous searches with different blocks.

This component reports possible routes using caller-supplied topology and block state.
It does not discover CybORG topology, identify compromised subnets, choose defensive
actions or alter PolicyEngine. The future adapter/runner supplies those inputs. Finding
all paths can grow rapidly on dense graphs; the intended input is the small subnet map.

From the repository root, run the feature's behavior and exhaustive checks with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_attack_paths.py tests/test_attack_paths_exhaustive.py
```

The complete test suite also checks contracts, representation invariants and defensive
copying. The first attack-path commit contains the failing tests, followed by the
implementation and additional exhaustive checks.


## Runner, evaluation, concurrency and messaging (added for the as-built version)

These classes were built after the first UML update. Arrows point from the user to the used class.

```mermaid
classDiagram
    class ScenarioConfig {
        <<immutable>>
        +seed int
        +steps int
        +last_step() int
    }
    class EnvAdapter {
        +reset() dict
        +agents() tuple
        +labels(agent) tuple
        +step(actions) StepOutput
        +steps_taken() int
        +is_done() bool
    }
    class StepOutput {
        <<immutable>>
        +raw dict
        +rewards dict
        +done bool
    }
    class ScoreKeeper {
        +add(rewards)
        +total(agent) float
        +team_total() float
        +team_history() tuple
    }
    class StepPool {
        +choose_all(defenders, observations) dict
        +close()
    }
    class MessageBus {
        +post(message)
        +inbox(receiver) tuple
        +advance()
        +steps() int
        +pending() int
    }
    class SharingPolicy {
        +decide(observation) Action
        +compose(observation) Message
        +receive(messages)
        +heard() tuple
        +alerts_heard() int
    }
    class EpisodeRunner {
        +run() EpisodeResult
    }
    class EpisodeResult {
        <<immutable>>
        +seed int
        +steps int
        +team_total float
        +team_history tuple
        +sent tuple
        +replaced int
        +skipped int
        +messages int
    }
    class Evaluator {
        +run() EvaluationReport
    }
    class PolicySummary {
        <<immutable>>
    }
    class RunReport {
        <<immutable>>
        +result EpisodeResult
        +entries tuple
        +format() str
    }
    class cli {
        <<module>>
        +main(argv) int
    }
    class EvaluationReport {
        <<immutable>>
        +gain(name, baseline) float
        +wins(name, baseline) int
        +format_table(baseline) str
        +format_actions() str
    }
    EnvAdapter --> ScenarioConfig
    EnvAdapter ..> StepOutput : creates
    EpisodeRunner --> EnvAdapter
    EpisodeRunner --> ScenarioConfig
    EpisodeRunner --> StepPool : decides with
    EpisodeRunner --> MessageBus : only when messaging is on
    EpisodeRunner ..> ScoreKeeper : adds rewards
    EpisodeRunner ..> AuditLog : records decisions
    EpisodeRunner ..> ObservationBuilder : builds observations
    EpisodeRunner ..> Defender : one per blue agent
    EpisodeRunner ..> EpisodeResult : returns
    StepPool ..> Defender : calls choose
    SharingPolicy --> DefenderPolicy : wraps
    MessageBus ..> Message : stores
    Evaluator ..> EpisodeRunner : one per policy and seed
    Evaluator ..> PolicySummary : summarise
    EvaluationReport --> PolicySummary
    Evaluator ..> EvaluationReport : returns
    RunReport --> EpisodeResult
    RunReport --> AuditEntry
    cli ..> EpisodeRunner : runs one episode
    cli ..> RunReport : prints
```

One step of the loop when messaging is on (the defenders may decide on several threads):

```mermaid
sequenceDiagram
    participant R as EpisodeRunner
    participant B as MessageBus
    participant P as StepPool
    participant D as Defenders 0 to 4
    participant E as EnvAdapter
    R->>R: build one Observation per defender
    R->>B: inbox(defender) for each defender
    B-->>R: messages posted in the previous step
    R->>D: receive(inbox)
    R->>P: choose_all(defenders, observations)
    P->>D: choose(observation), in parallel
    D-->>P: Move
    P-->>R: Moves in sorted defender order
    R->>D: compose(observation), in sorted order
    D-->>R: Message or nothing
    R->>B: post(message)
    R->>B: advance()
    R->>E: step(action numbers)
    E-->>R: raw observations, rewards, done
```

Notes for the diagram:

- `DefenderPolicy` is the existing protocol (`decide`). `compose` and `receive` are optional
  extra methods; a policy without them stays silent and deaf.
- The bus has two phases: posts of step t become the inboxes of step t + 1, so what a defender
  sees never depends on thread timing.
- `StepPool` and `EpisodeRunner` accept 1 to 4 workers (`MAX_WORKERS = 4`, see BUG-11).
- `cli` is the module behind `python -m sentinel`; it is a function, not a class.
- The messages travel on our in-process bus. They are not yet passed to the CC4 wrapper's own
  message block.
