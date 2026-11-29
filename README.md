# Sentinel
### ANTLR setup (policy language)

Requirements: Java 8 or newer, Python 3.10, `pip install -e .`

Regenerate the parser after any change to `Sentinel.g4`:

    .\scripts\setup_antlr.ps1

The tool and runtime must both be version 4.9.3. Generated files
(SentinelLexer.py, SentinelParser.py, SentinelListener.py) are committed so that
tests run without Java; .tokens and .interp files are ignored.