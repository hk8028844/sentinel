# Sentinel


Rule-based defender agents for the CAGE Challenge 4 network simulator (CybORG), plus a small
policy language (the "Sentinel language") in which the defender rules are written.

## Set up and run the tests

Requirements: Python 3.10. Java is only needed to regenerate the parser (see below).

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -e .
    pip install pytest
    python -m pytest

The tests do not need CybORG.

## Run one simulator episode

Activate the virtual environment where you set up CybORG for `cage-challenge-4`.
From the Sentinel repository root, install Sentinel into that environment and run the
team policy:

```powershell
python -m pip install -e .
python -m sentinel --policy policies/defender_rules.sentinel --seed 1234 --steps 30 --workers 4
```

You can also use `sentinel` in place of `python -m sentinel`. Use `--help` to see all
options. The policy path is required. The defaults are seed 1234, a scenario length of 500,
and one worker. A worker handles a defender decision, and the command accepts one to four.

CybORG ends a full scenario after one fewer step than the configured length, so the
30-step example reports 29 steps played. The report shows the shared team score and the
actions actually sent for each defender. An unusable action is replaced with Sleep. A busy
defender also sends Sleep, and the report counts that as a skipped decision.

## The policy language (Assignment 2)

The defender's rules live in `policies/defender_rules.sentinel`: 10 rules, each written as

    rule NAME: when <condition> do <action>;

The first rule whose condition holds wins. `docs/little-language-writeup.md` explains the
grammar, the syntax tree, the evaluation, and why a little language suits this problem.
`tests/test_policy_rules.py` holds one test per rule.

Load and run the file from Python:

    from sentinel.dsl.policy_parser import PolicyParser
    from sentinel.dsl.policy_engine import PolicyEngine

    policy = PolicyParser().parse_file("policies/defender_rules.sentinel")
    engine = PolicyEngine(policy, catalog)      # catalog: the defender's ActionCatalog
    action = engine.decide(observation)         # an Action

### ANTLR setup (policy language)

Requirements: Java 8 or newer, Python 3.10, `pip install -e .`

Regenerate the parser after any change to `Sentinel.g4`:

    .\scripts\setup_antlr.ps1

The tool and runtime must both be version 4.9.3. The script also generates a visitor,
which `policy_parser.py` uses to build the syntax tree. Generated files
(SentinelLexer.py, SentinelParser.py, SentinelListener.py, SentinelVisitor.py) are committed so that
tests run without Java; .tokens and .interp files are ignored.

## Conventions

- Every public function and method has a contract in its docstring: `Requires:` and
  `Ensures:` (declarative pre- and postconditions) plus `Args:`, `Returns:` and `Raises:`
  where they apply. `tests/test_contracts.py` enforces this.
- Every abstract data type documents its abstraction function, rep invariant and
  representation exposure, has a private `_check_rep()` that returns True, and calls it as
  `assert self._check_rep()` at the start and end of every public method.
  `tests/test_check_rep.py` breaks the representation and checks that the assertion fires.
- Value objects are frozen dataclasses holding only immutable data. Collections are tuples.
  Mutable inputs (`ActionCatalog` labels, raw observation dictionaries) are copied.
- Work happens on `feature/*` or `bugfix/*` branches and reaches `main` through a pull
  request with a written review.

## Run the evaluation and the messaging check (needs the CybORG environment)

These scripts play the real CC4 simulator, so run them with the Python of the CybORG virtual
environment (it needs CybORG, gym and the ANTLR runtime), from the repository root. They find
CybORG in the `cage-challenge-4` folder next to this repository; if yours is elsewhere, set the
`CYBORG_HOME` environment variable to that folder first:

    <path to cage-challenge-4>\venv\Scripts\python.exe scripts\run_evaluation.py
    <path to cage-challenge-4>\venv\Scripts\python.exe scripts\check_messaging.py

`run_evaluation.py` prints Sleep versus the 10 rules over 10 seeds. `check_messaging.py` checks
that defenders wrapped in `SharingPolicy` (messages through the `MessageBus`, 4 threads) score
exactly the same as silent ones. The numbers are in `docs/evaluation_results.md`.

## Documents

- `docs/evaluation_results.md`: results (Sleep versus rules, 10 seeds) and the rules 8/9 check.
- `docs/as-built-changes.md`: what the finished code does, and its known limitations.
- `docs/Sentinel_SRS_v0.6.pdf`: requirements as built, including the GUI requirement (FR-27).
- `docs/Sentinel_UML_v0.6.pdf`: the design as built (package, class, sequence, activity and state diagrams).
- `docs/uml-update.md`: the same class diagrams in Mermaid, rendered by GitHub.
- `docs/viva-prep.md`: questions and short answers for the viva.
- `docs/open-items-and-messages.md`: what is still open and who to ask.
- `docs/little-language-writeup.md`: the Assignment 2 write-up.

See `docs/bug-log.md`, `docs/test-partitions.md` and `docs/uml-update.md`.

## GUI (3D command centre)

Start it with the CybORG Python so live runs work (saved episodes open with any Python that has antlr4):

    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\serve_gui.py

Then open http://127.0.0.1:8000. Pages, limits and tests are described in `gui/README.md`.
