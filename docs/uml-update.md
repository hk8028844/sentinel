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
    PolicyEngine --> Policy
    PolicyEngine --> ActionCatalog
```
