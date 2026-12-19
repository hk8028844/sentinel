# Viva preparation

Short, honest answers. Learn the idea, not the words. Each teammate should be able to answer the
questions for the classes they wrote or reviewed, and to open the file and point at the code.

## The project in four sentences

Sentinel is five rule-based defender agents for the CAGE Challenge 4 cyber-defence simulator
(CybORG, from the AAAI-25 paper of Kiely et al.). The rules are written in our own little
language (grammar, parser, syntax tree, engine). Our runner plays whole episodes through the real
simulator and scores them. On 10 seeds the rules score on average -1105.7 against -6074.4 for
doing nothing, and win on all 10 seeds.

## Software-construction ideas (MIT 6.102) and where they are in the code

| Idea | Where to show it | One-line answer |
|---|---|---|
| Specifications | any public method, for example `ScoreKeeper.add` | Every public method has Requires, Ensures, Args, Returns, Raises. `test_contracts.py` fails if one is missing. |
| Abstraction function | class docstring of `ScoreKeeper` or `MessageBus` | Says what the stored fields mean as a concept (for example "the score of a run of N steps"). |
| Rep invariant | the same docstring, and `_check_rep()` | The facts that must always be true about the fields (for example "history length equals step count"). `_check_rep()` asserts them at the start and end of public methods. |
| Immutability | `SecurityEvent`, `Observation`, `Message`, `Action` | Frozen dataclasses. Once built they cannot change, so threads can share them safely and bugs from changed state cannot happen. |
| Representation exposure | the "Representation exposure" note in each class | We copy mutable inputs and return tuples, so callers cannot change our insides. `test_rep_exposure.py` checks this. |
| Testing | `tests/` | Tests are written first (red), then the code (green). They use partitions and boundary values, listed in `docs/test-partitions.md`. |
| Debugging | `docs/bug-log.md` | Each bug is reproduced, localised, fixed and guarded by a test or an assertion. |
| Recursive data types | `syntax_tree.py` | `And`, `Or`, `Not` contain other conditions. The engine evaluates them by recursion. |
| Grammars and parsing | `Sentinel.g4`, `PolicyParser` | ANTLR generates the lexer and parser. `not` binds tightest, then `and`, then `or`. |
| Little languages | `policies/defender_rules.sentinel`, `little-language-writeup.md` | An external DSL: rules can be changed without touching Python. |
| Recursion and search | `AttackPathFinder` | Finds every simple path between two subnets, skipping blocked routes and cycles. |
| Concurrency, mutual exclusion | `StepPool`, `MessageBus`, `AuditLog` | Defenders decide on threads. Locks protect shared data. Only the main thread calls the simulator. |
| Message passing | `MessageBus`, `MessageCodec`, `SharingPolicy` | Two-phase bus: posts of step t are readable in step t + 1. |

## Likely questions

**Why are the defenders rule-based and not reinforcement learning?**
The instructor replied that rule-based agents are acceptable. The paper's own follow-up work
reports that heuristic defenders beat the learning entries in CAGE 4 (we cite it as reference
[4] in the report).

**Why is `SecurityEvent` immutable?**
Events are shared between the observation builder, the policy and the audit log, and between
threads. If one could change, a bug in one place would corrupt the others. Immutable values need
no locks.

**What is a rep invariant, and show me one.**
A condition that is true for every valid object. In `ScoreKeeper`: every defender's total equals
the team total, and the team total equals the sum of the history. `_check_rep()` asserts it.

**Why is the team reward counted once, not five times?**
All five defenders get the same reward each step. Adding all five would count each penalty five
times. `ScoreKeeper.add` also raises an error if the five values ever differ.

**Why does `MessageBus` have two phases?**
If a message could be read in the step it was sent, the result would depend on which thread ran
first. With two phases (post now, read next step) every defender sees the same inbox whatever the
thread timing, so a run with threads equals a run without.

**Did threads make it faster?**
No. Runs took about the same. Python's global interpreter lock and the simulator itself dominate.
The aim was correct, repeatable concurrency, and we proved it: the same scores and the same audit
log with 1 and 5 threads. Since then the pool is limited to 1 to 4 workers (BUG-11), and the
tests check that every allowed count gives the same result.

**What happens if a policy never returns?**
`StepPool` has a timeout. It closes the pool and raises `TimeoutError`. Python cannot kill a
running thread, so the stuck thread is left behind and the pool stays closed.

**Do the messages change what the defenders do?**
Not yet, and we say so. The channel works and is tested (`SharingPolicy`, `test_messaging_runner.py`),
and a wrapped defender plays exactly the same actions. The rules do not read messages, and the
messages are not passed through the CC4 wrapper's own message block. That is future work.

**How do you know a host is compromised?**
We do not from an alert: green users cause alerts too. A host is "flagged" only after a finished
Analyse returns a suspicious file. Restore clears the flag.

**Why do rules 8 and 9 never fire?**
Rules are tried top to bottom. Any flagged host already triggers rule 5 (remove) or rule 7
(restore) first. We tested moving them earlier: the score got worse (about -1600 against -1281),
because blocking traffic hurts green users. So we left the file unchanged and report it.

**How do you know the runner is correct?**
Five Sleep defenders through our runner on seed 1234 score -6455, the same number as our first
exploration script. The same seed gives the same history and the same audit log every time.

**What are the limits of your results?**
10 seeds, one scenario, first-guess thresholds. The rules clearly beat doing nothing; we do not
claim they are optimal.

**What does the GUI do, and does it use the real code?**
Yes. A small Python server (`src/sentinel/gui_api/`) starts the real `EpisodeRunner` in a
background thread, so the page stays responsive. It validates policies with the real parser. Saved
episodes open without CybORG. Say the limits: no cancel button, no "which rule fired", and the
red and green positions in 3D come from the simulator's hidden state, not from what the defenders see.

**How is the GUI thread-safe?**
One lock guards the job dictionary. The page reads a copy (`snapshot()`), and a second run is
refused while one is running.

**Where is your concurrency proof?**
`docs/phase3-report.md`, section 3: immutable data, one policy per defender (confinement), locks on
the shared classes, and the simulator touched only by the main thread.

## Commands to have ready for a demo

    python -m pytest                       (all tests, expect 2012 passed)
    python -m pytest tests/test_policy_rules.py -v   (one test per rule)
    <CybORG venv>\Scripts\python.exe scripts\run_evaluation.py     (the results table, about 10 minutes)
    python -m sentinel --policy policies/defender_rules.sentinel --seed 1234 --steps 30 --workers 4
                                           (one short episode, in the CybORG environment)
    <CybORG venv>\Scripts\python.exe scripts\serve_gui.py     (the GUI at http://127.0.0.1:8000)

