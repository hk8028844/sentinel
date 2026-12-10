"""Checks that every public function and method carries a written contract.

The brief asks for Javadoc-style specifications. In Python that means a docstring with
Requires / Ensures lines (declarative pre- and postconditions) and Args / Returns /
Raises sections wherever the function has parameters, returns a value or raises.
"""

import ast
import inspect
import textwrap

import pytest

import sentinel.cli as cli_mod
import sentinel.comm.message_codec as codec_mod
import sentinel.comm.message_bus as bus_mod
import sentinel.comm.sharing_policy as sharing_mod
import sentinel.model.action as action_mod
import sentinel.model.finding as finding_mod
import sentinel.model.message as message_mod
import sentinel.model.mission_phase as phase_mod
import sentinel.model.observation as observation_mod
import sentinel.model.security_event as event_mod
import sentinel.report.audit_log as audit_mod
import sentinel.report.evaluation as evaluation_mod
import sentinel.report.run_report as run_report_mod
import sentinel.runner.action_catalog as catalog_mod
import sentinel.runner.defender as defender_mod
import sentinel.runner.observation_builder as builder_mod
import sentinel.runner.cyborg_factory as factory_mod
import sentinel.runner.env_adapter as adapter_mod
import sentinel.runner.episode_runner as episode_mod
import sentinel.runner.scenario_config as scenario_mod
import sentinel.dsl.policy_engine as engine_mod
import sentinel.dsl.policy_parser as parser_mod
import sentinel.dsl.policy_validator as validator_mod
import sentinel.dsl.syntax_tree as tree_mod
import sentinel.analysis.attack_paths as paths_mod
import sentinel.runner.score_keeper as score_mod
import sentinel.runner.step_pool as pool_mod

MODULES = [
    cli_mod, audit_mod, evaluation_mod, run_report_mod,
    action_mod, finding_mod, phase_mod, observation_mod, event_mod, paths_mod,
    message_mod, codec_mod, bus_mod, sharing_mod,
    catalog_mod, defender_mod, builder_mod, score_mod, scenario_mod, adapter_mod, factory_mod, pool_mod, episode_mod, engine_mod, parser_mod, validator_mod, tree_mod,
]
PUBLIC_DUNDERS = ("__init__", "__len__")


def _unwrap(member):
    if isinstance(member, property):
        return member.fget
    if isinstance(member, (staticmethod, classmethod)):
        return member.__func__
    return member


def _own_source_file(fn, module):
    try:
        return inspect.getsourcefile(fn) == module.__file__
    except TypeError:
        return False


def _collect():
    found = []
    for mod in MODULES:
        for name, obj in vars(mod).items():
            if name.startswith("_"):
                continue
            if inspect.isfunction(obj) and obj.__module__ == mod.__name__:
                found.append((mod, f"{mod.__name__}.{name}", obj))
            elif inspect.isclass(obj) and obj.__module__ == mod.__name__:
                for mname, member in vars(obj).items():
                    if mname.startswith("_") and mname not in PUBLIC_DUNDERS:
                        continue
                    fn = _unwrap(member)
                    if inspect.isfunction(fn) and _own_source_file(fn, mod):
                        found.append((mod, f"{mod.__name__}.{name}.{mname}", fn))
    return found


FUNCTIONS = _collect()


def test_the_collector_finds_the_public_api():
    names = {qualified for _, qualified, _ in FUNCTIONS}
    assert len(FUNCTIONS) >= 30
    assert "sentinel.comm.message_codec.MessageCodec.encode" in names
    assert "sentinel.comm.message_codec.MessageCodec.unpack" in names
    assert "sentinel.runner.action_catalog.ActionCatalog.index_or_sleep" in names
    assert "sentinel.runner.defender.Defender.choose" in names
    assert "sentinel.model.mission_phase.mission_phase" in names
    assert "sentinel.report.audit_log.AuditLog.record" in names
    assert "sentinel.runner.score_keeper.ScoreKeeper.add" in names
    assert "sentinel.runner.env_adapter.EnvAdapter.step" in names
    assert "sentinel.runner.cyborg_factory.make_wrapper" in names
    assert "sentinel.runner.episode_runner.EpisodeRunner.run" in names
    assert "sentinel.report.evaluation.Evaluator.run" in names
    assert "sentinel.comm.message_bus.MessageBus.post" in names
    assert "sentinel.runner.step_pool.StepPool.choose_all" in names
    assert "sentinel.comm.sharing_policy.SharingPolicy.compose" in names
    assert "sentinel.report.evaluation.summarise" in names
    assert "sentinel.report.audit_log.AuditLog.entries" in names
    assert "sentinel.dsl.policy_engine.PolicyEngine.decide" in names
    assert "sentinel.dsl.policy_parser.PolicyParser.parse_with_errors" in names
    assert "sentinel.analysis.attack_paths.AttackPathFinder.find_paths" in names
    assert "sentinel.dsl.policy_validator.PolicyValidator.validate" in names


@pytest.mark.parametrize("mod,qualified,fn", FUNCTIONS, ids=[q for _, q, _ in FUNCTIONS])
def test_public_function_has_a_contract(mod, qualified, fn):
    doc = inspect.getdoc(fn)
    assert doc, f"{qualified} has no docstring"
    assert "Requires:" in doc, f"{qualified} has no precondition (Requires:)"
    assert "Ensures:" in doc, f"{qualified} has no postcondition (Ensures:)"
    node = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0]
    params = [a.arg for a in node.args.args + node.args.kwonlyargs if a.arg not in ("self", "cls")]
    if params:
        assert "Args:" in doc, f"{qualified} takes parameters but has no Args:"
    if node.returns is not None and ast.unparse(node.returns) != "None":
        assert "Returns:" in doc, f"{qualified} returns a value but has no Returns:"
    if any(isinstance(n, ast.Raise) for n in ast.walk(node)):
        assert "Raises:" in doc, f"{qualified} raises but has no Raises:"


ADTS = [
    message_mod.Message, codec_mod.MessageCodec, bus_mod.MessageBus, sharing_mod.SharingPolicy, pool_mod.StepPool,
    action_mod.Action, finding_mod.FileFinding, observation_mod.Observation,
    event_mod.SecurityEvent, catalog_mod.ActionCatalog, defender_mod.Defender,
    defender_mod.Move, defender_mod.SleepPolicy, builder_mod.ObservationBuilder,
    audit_mod.AuditEntry, audit_mod.AuditLog, run_report_mod.RunReport, score_mod.ScoreKeeper,
    evaluation_mod.PolicySummary, evaluation_mod.EvaluationReport, evaluation_mod.Evaluator,
    scenario_mod.ScenarioConfig, adapter_mod.StepOutput, adapter_mod.EnvAdapter,
    episode_mod.EpisodeResult, episode_mod.EpisodeRunner,
    engine_mod.PolicyEngine, parser_mod.PolicyParser, parser_mod.PolicyIssue, parser_mod.ParseResult,
    validator_mod.PolicyValidator,
    tree_mod.Policy, tree_mod.Rule, tree_mod.ActionSpec, tree_mod.FieldTest, tree_mod.HasAlert,
    tree_mod.HasMark, tree_mod.CountCompare, tree_mod.SubnetBlocked, tree_mod.PhaseIs,
    tree_mod.And, tree_mod.Or, tree_mod.Not,
    paths_mod.AttackPathFinder,
]


@pytest.mark.parametrize("cls", ADTS, ids=[c.__name__ for c in ADTS])
def test_adt_documents_af_ri_and_exposure(cls):
    doc = inspect.getdoc(cls)
    assert "Abstraction function" in doc, f"{cls.__name__} has no abstraction function"
    assert "Rep invariant" in doc, f"{cls.__name__} has no rep invariant"
    assert "Representation exposure" in doc, f"{cls.__name__} has no exposure note"
