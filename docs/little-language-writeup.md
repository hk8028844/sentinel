# The Sentinel little language

**Course:** SE314 Software Construction, Assignment 2 (little language)
**Team:** Muhammad Hamza Khalid, Armaghan Mahmood Shams, Ahmed Rehan
**Files:** `src/sentinel/dsl/Sentinel.g4` (grammar), `policy_parser.py`, `syntax_tree.py`,
`policy_validator.py`, `policy_engine.py`, and the policy `policies/defender_rules.sentinel`.

## 1. What problem the language solves

Sentinel has five defender agents that protect a simulated network. At every step a
defender looks at what its monitor reported (alerts) and picks one action: analyse a host,
remove a red session, restore a host, block traffic, and so on.

The decision logic is a list of small "if this, then that" rules. Instead of writing these
rules inside Python, we wrote a tiny language for them. A rule looks like this:

    rule remove_flood: when alert(host, connections > 5, port == 22) do Remove(host);

Read it aloud: *"If a host has more than 5 connections on port 22, remove it."*

The policy file holds 10 such rules and uses every action except Monitor (CybORG runs
Monitor automatically). The first rule whose condition holds wins. If no rule holds, the
defender sleeps.

## 2. Why an external DSL (and not just Python)

A DSL (domain-specific language) is a small language made for one job. There are two kinds:

- An **internal** DSL is written with the host language itself, for example Python
  functions that read like rules.
- An **external** DSL has its own text format, its own grammar, its own parser and its own
  interpreter. Ours is external: the `.sentinel` file is not Python, and Python reads it
  like any other data file.

We chose external because the assignment asks us to build the three parts of a language
ourselves (grammar, representation, evaluation), and because it gives practical benefits:

- **Rules change without touching Python code.** To tune a threshold (for example change
  `connections > 5` to `connections > 8`) you edit one line of text and re-run.
- **Readable by non-programmers.** A teammate or instructor can read the rules and check
  the defence strategy without reading Python.
- **Safe.** A rule can only say what the grammar allows. It cannot run operating-system
  commands or touch files, which matters because NFR-08 forbids that. The validator also
  rejects actions the defender does not have.
- **Testable.** Every rule is a small, separate unit with its own test.

## 3. The three parts of the language

### 3.1 Syntax and grammar (`Sentinel.g4`, ANTLR)

The grammar says which texts are valid. We wrote it for ANTLR 4. These are the main lines:

    root:      policy+ EOF;
    policy:    'rule' NAME ':' 'when' condition 'do' action ';' ;
    condition: 'not' condition | condition 'and' condition | condition 'or' condition
             | '(' condition ')' | condition_exp ;
    action:    action_name ('(' network_param ')')? ;

Facts about the language:

- A policy is one or more rules. A rule has a name, a condition and an action.
- Conditions are built from **5 kinds of test**: `alert(...)` (an alert on a host, with
  optional `ports`, `connections`, `port` and `has_pid` tests), marks on a host
  (`decoyed`, `analysed`, `flagged`, `removed`), `flagged_count(subnet)`, `blocked(subnet)`
  and `phase(n)`.
- Conditions combine with `not`, `and`, `or` and brackets. `not` binds tightest, then
  `and`, then `or`, like in Python.
- `host` and `subnet` are **placeholders**: "one host (or subnet) that this defender owns".
- Comments start with `#`.

ANTLR generates the lexer (cuts text into tokens) and the parser (checks the grammar) from
this one file. We committed the generated Python files so the tests run without Java.

**Error reporting.** A broken file does not crash the program. The parser collects every
problem with its line and column:

    line 1, column 24: missing ')' at 'do'
    line 2, column 0: missing ';' at 'rule'
    line 1, column 40: Sleep takes no target
    line 1, column 13: flagged_count target must be 'subnet', got 'host'

The first two are syntax errors (the text is not in the grammar). The last two are semantic
errors (the text parses but means nothing).

### 3.2 Representation: the immutable syntax tree (`syntax_tree.py`)

After parsing, the text becomes a **tree of objects** (an abstract syntax tree, AST). The
rule `alert(host) and not analysed(host) or phase(1)` becomes:

    Or(
      left  = And(left  = HasAlert(host),
                  right = Not(HasMark('analysed', host))),
      right = PhaseIs(1))

Every node is a frozen dataclass: once built it cannot change (immutability). Each node
checks its own rules when it is created (representation invariant), for example a
`FieldTest` must have a field from the allowed list and a value of 0 or more. A tree that
is built is therefore always well-formed.

The condition type is a **recursive data type**: `And`, `Or` and `Not` contain other
conditions. This is why the engine can evaluate it by recursion.

### 3.3 Semantics and evaluation (`policy_engine.py`)

The engine gives the tree its meaning. On every step it does three things:

1. **Update memory.** If the last action finished successfully, set or clear the marks:
   a finished `DeployDecoy` sets `decoyed`, a finished `Analyse` sets `analysed`, a finished
   `Remove` sets `removed`, and a finished `Restore` clears every mark of that host.
   `flagged` is set only when an `Analyse` really found a suspicious file. An alert alone
   never flags a host, because green (normal) users also cause alerts.
2. **Try the rules in file order.** For a rule that uses `host`, the engine tries each host
   the defender owns, one after another, and uses the first host for which the condition
   holds *and* the action is usable.
3. **Return the action** of the first rule that fires, or `Sleep` if none does.

Evaluating a condition is **recursive**: to evaluate `And`, ask its two children; `Or` and
`Not` work the same way; the leaf nodes answer directly.

Before the engine accepts a policy, the **validator** rejects rules that use an action or
target the defender does not have (for example `BlockTraffic` for a defender that cannot
block, or two rules with the same name). This is requirement FR-19.

## 4. Benefits and trade-offs

| Benefit | Trade-off |
|---|---|
| Rules are short, readable and easy to change | We had to build a grammar, a parser, a tree, an engine and a validator first |
| Strategy is separate from machinery, so a policy can change without a code change | A new language is a new thing to learn and to maintain |
| A rule can only do what the grammar allows (safe) | The language cannot express everything Python can |
| Each rule has its own test | The tests need hand-made observations |
| Errors come with line and column | Error messages are only as good as the grammar |

### Language creep

Language creep is when a small language slowly gets more features until it becomes a badly
designed general-purpose language. We limited it on purpose:

- only **5 kinds of condition** and **7 actions**;
- no variables, no loops, no functions, no arithmetic;
- the only numbers are the thresholds in comparisons.

If a rule needs more power than this, it belongs in Python, not in the language.

## 5. Why defender rules suit a little language

- The rules are **repeated**: the same "if alert then analyse" pattern for every host.
- They are **declarative**: we describe *when* to act, not *how* to loop over hosts. The
  engine does the looping.
- They **change often**: thresholds are tuned many times while we evaluate the defenders.
- They are **written by people who think in security terms**, so the language uses the
  same words (alert, flagged, restore, block).

## 6. The 10 rules and how they are tested

| # | Rule | Action | What it does |
|---|---|---|---|
| 1 | `decoy_first` | DeployDecoy | Put a decoy on every host that has none |
| 2 | `analyse_new` | Analyse | Look at a host that alerted and was not analysed |
| 3 | `analyse_probe` | Analyse | Look at a host with activity on 3 or more ports |
| 4 | `remove_flood` | Remove | More than 5 connections on port 22: remove |
| 5 | `remove_flagged` | Remove | Suspicious file found: remove |
| 6 | `restore_pid` | Restore | Flagged host that also shows a process ID: restore |
| 7 | `restore_again` | Restore | Still flagged after a removal: restore |
| 8 | `block_spread` | BlockTraffic | Two or more flagged hosts in a subnet (not in phase 1) |
| 9 | `allow_clear` | AllowTraffic | Blocked subnet with no flagged host left: reopen |
| 10 | `rest` | Sleep | No alerts: rest |

`tests/test_policy_rules.py` has 35 tests. Each rule has a test where it fires on a stored
observation and gets the expected action, and at least one test just across its threshold
where it must not fire. The remaining tests check the whole file: it parses, it has the 10
rules in order, it covers every action except Monitor, it passes the validator, and the
first matching rule wins.

The thresholds (3 ports, more than 5 connections, 2 flagged hosts) are first guesses. They
will be tuned when the full defender is evaluated against the simulator.

## 7. How to run it

    python -m pytest tests/test_policy_rules.py

    from sentinel.dsl.policy_parser import PolicyParser
    from sentinel.dsl.policy_engine import PolicyEngine
    policy = PolicyParser().parse_file("policies/defender_rules.sentinel")
    engine = PolicyEngine(policy, catalog)
    action = engine.decide(observation)