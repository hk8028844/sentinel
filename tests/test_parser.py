import pytest
from antlr4 import InputStream, CommonTokenStream
from antlr4.error.ErrorListener import ErrorListener

from sentinel.dsl.SentinelLexer import SentinelLexer
from sentinel.dsl.SentinelParser import SentinelParser


class RaiseOnError(ErrorListener):
    def syntaxError(self, recognizer, symbol, line, column, msg, e):
        raise SyntaxError(f"line {line}, column {column}: {msg}")


def parse(text):
    lexer = SentinelLexer(InputStream(text))
    lexer.removeErrorListeners()
    lexer.addErrorListener(RaiseOnError())
    parser = SentinelParser(CommonTokenStream(lexer))
    parser.removeErrorListeners()
    parser.addErrorListener(RaiseOnError())
    return parser.root()


VALID = [
    "rule decoy_first: when not decoyed(host) do DeployDecoy(host);",
    "rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);",
    "rule analyse_probe: when alert(host, ports >= 3) do Analyse(host);",
    "rule remove_flood: when alert(host, connections > 5, port == 22) do Remove(host);",
    "rule remove_flagged: when flagged(host) and not removed(host) do Remove(host);",
    "rule restore_pid: when alert(host, has_pid) and flagged(host) do Restore(host);",
    "rule restore_again: when flagged(host) and removed(host) do Restore(host);",
    "rule block_spread: when flagged_count(subnet) >= 2 and not phase(1) do BlockTraffic(subnet);",
    "rule allow_clear: when blocked(subnet) and flagged_count(subnet) == 0 do AllowTraffic(subnet);",
    "rule rest: when not alert() do Sleep;",
    "rule g: when (alert(host) or flagged(host)) and not removed(host) do Remove(host);"
]

INVALID = [
    "rule a: when alert() do Sleep",          # missing semicolon
    "rule a: when do Sleep;",                 # empty condition
    "rule a: alert() do Sleep;",              # missing 'when'
    "rule a: when alert(host do Remove(host);",  # missing bracket
    "when alert() do Sleep;",                 # missing 'rule' and name
    "rule g: when (alert(host) or flagged(host) and not removed(host) do Remove(host);",   # missing )
    "rule g: when alert(host) or flagged(host)) and not removed(host) do Remove(host);",   # extra )
    "rule g: when (alert(host) or ) and not removed(host) do Remove(host);", 
]


@pytest.mark.parametrize("text", VALID)
def test_valid_rule_parses(text):
    parse(text)


@pytest.mark.parametrize("text", INVALID)
def test_invalid_rule_raises_with_position(text):
    with pytest.raises(SyntaxError, match=r"line \d+, column \d+"):
        parse(text)