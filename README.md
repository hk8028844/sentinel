# Sentinel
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

See `docs/bug-log.md`, `docs/test-partitions.md` and `docs/uml-update.md`.
