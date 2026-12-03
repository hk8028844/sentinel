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
```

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
