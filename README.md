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

The tests do not need CybORG. Scripts that run the real simulator use the separate CybORG
virtual environment in `cage-challenge-4`.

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
environment (it needs CybORG, gym and the ANTLR runtime), from the repository root:

    <path to cage-challenge-4>\venv\Scripts\python.exe scripts\run_evaluation.py
    <path to cage-challenge-4>\venv\Scripts\python.exe scripts\check_messaging.py

`run_evaluation.py` prints Sleep versus the 10 rules over 10 seeds. `check_messaging.py` checks
that defenders wrapped in `SharingPolicy` (messages through the `MessageBus`, 5 threads) score
exactly the same as silent ones. The numbers are in `docs/evaluation_results.md`.

## Documents

- `docs/evaluation_results.md`: results (Sleep versus rules, 10 seeds) and the rules 8/9 check.
- `docs/as-built-changes.md`: what the finished code does, and its known limitations.
- `docs/srs-v0.6-changes.md`: the exact edits to bring the SRS to v0.6.
- `docs/uml-update.md`: UML diagrams (Mermaid, rendered by GitHub).
- `docs/viva-prep.md`: questions and short answers for the viva.
- `docs/open-items-and-messages.md`: what is still open and who to ask.
- `docs/little-language-writeup.md`: the Assignment 2 write-up.

See `docs/bug-log.md`, `docs/test-partitions.md` and `docs/uml-update.md`.
