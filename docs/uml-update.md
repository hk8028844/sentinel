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
