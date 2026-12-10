# Bug log (Phase 1 bug-fix sprint)

Each entry: how to reproduce it, how it was localized, the fix, and the runtime
assertion or test that now guards it. Commit hashes are from the GitHub history.

## BUG-1: Action could not tell two traffic actions apart

**Symptom.** The wrapper's labels for Block/Allow traffic name two subnets, for example
`BlockTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- admin_network_subnet (10.0.90.0/24)`
and `... <- internet_subnet (10.0.30.0/24)`. Our `Action` carried only a target, so
"block traffic from admin" and "block traffic from the internet" were the same value
and `ActionCatalog` could not choose the right action number.

**Reproduce.** Run `probe_labels.py` against the real wrapper and look at the labels of
`blue_agent_0`; build an `Action` for each of the two labels above before the fix: both
give the same object.

**Localize.** The probe output showed two labels per destination. The fault was in the
representation, not in the catalog: `Action` had no field for the source subnet.

**Fix.** `Action` gained a `source` field, required for the two traffic actions and
forbidden for the others (branch `feature/action`, commit `5346423`, "Action: add source
subnet for traffic actions").

**Guard.** Rep invariant clauses in `Action._rep_error`: "needs a non-empty source" and
"needs two different subnets", asserted by `Action._check_rep()` at the end of the
constructor and at the start and end of `label()`. Tests: `tests/test_action.py`
(`test_traffic_actions_*`) and the real-label cases in `tests/test_action_catalog.py`.

## BUG-2: ObservationBuilder threw away the result of Analyse

**Symptom.** A finished Analyse reports the suspicious files it found, but the builder
produced no trace of them, so the policy could never learn that a host was compromised.

**Reproduce.** `probe_analyse2.py` runs a 300-step episode and analyses every alerted host.
On 8 of 16 analyses the raw observation holds an entry like
`{'Files': [{'File Name': 'escalate.sh', 'Path': '/tmp/', 'Density': 0.9, ...}]}` for the
analysed host (steps 51, 112, 194, 214, 234, 253, 269, 294). Feeding that dictionary to
the old `ObservationBuilder.build` gave an Observation with `events == ()`.

**Localize.** The builder only read `Processes` and skipped every host entry without an
`Interface` IP. An Analyse entry has `Files` and no IP, so it fell through the filter.

**Fix.** New value object `FileFinding` and field `Observation.findings`; the builder reads
`Files` (commits `dbf858c` tests, `2454dce` implementation).

**Guard.** `FileFinding` rep invariant (density in 0.0..1.0, non-empty host and name) checked
by `_check_rep()`; the builder skips a file entry with no name instead of crashing.
Tests: `tests/test_finding.py`, `tests/test_findings_in_observation.py` (uses the real
dictionary). `probe_analyse2.py` was re-run through the builder and still reports 8 of 16.

## BUG-3: a bool was accepted as an integer

**Symptom.** `SecurityEvent(step=True, host="h", local_ip="10.0.0.1")` and ports of `True`
or `False` were accepted, and `mission_phase(True)` returned 0. Python's `bool` is a
subclass of `int`, so `isinstance(True, int)` is true.

**Reproduce.** Run `tests/test_bool_is_not_an_int.py` against the code before this fix:
8 tests fail (`step`, `local_port`, `remote_port` for True and False, and
`mission_phase(True/False)`).

**Localize.** Found while writing the rep-invariant audit. `Observation`, `Move` and
`FileFinding` already excluded bool, but `security_event.py` (`step`, `_check_port`) and
`mission_phase.py` (`step`, `total_steps`) did not. Same defect class, repeated in two files.

**Fix.** A shared `_is_int` helper that rejects bool, used by every integer check.

**Guard.** `SecurityEvent._check_rep()` and the postconditions in `phase_sizes` and
`mission_phase` (`assert phase in (0, 1, 2)`, sizes add up to `total_steps`).
Test: `tests/test_bool_is_not_an_int.py` (passes after the fix).

## BUG-4: an 'analysed' mark never expired

**Symptom.** After one Analyse finished, `alert(host) and not analysed(host)` never fired for that
host again. The real episode shows why that is wrong: `user_host_3` was clean when analysed at
step 17 and held `escalate.sh` by step 51.

**Reproduce.** Parse `rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);`,
feed an alert (engine answers Analyse), then an observation with `last_action="Analyse <host>"`
and `success="TRUE"` (mark set), then alerts at later steps: the engine answers Sleep at step 100
as well as at step 4.

**Localize.** `PolicyEngine._apply_finished` added the mark and recorded nothing about when, so
nothing could remove it except Restore.

**Fix.** The engine records the step of each Analyse (`_analysed_at`) and drops the mark once
`step - marked_at >= analysis_ttl` (default 20, a constructor argument).

**Guard.** Rep invariant clause "analysed marks and their steps agree", asserted by
`PolicyEngine._check_rep()` at the start and end of `decide()`. Tests:
`tests/test_policy_engine_expiry.py` (19 steps later still marked, 20 steps later expired;
Restore clears at once; bad lifetimes rejected; broken rep detected).

## BUG-5: a defender with several subnets used only its first subnet

**Symptom.** Agent 4 owns three HQ subnets. The engine kept one `_subnet` (the first
BlockTraffic destination) and one `_blocked` set, so `BlockTraffic(subnet)` always targeted the
first subnet, `flagged_count(subnet)` counted flagged hosts from all subnets, and
`blocked(subnet)` was true for every subnet as soon as any one was blocked.

**Reproduce.** `tests/test_policy_engine_multi_subnet.py` against the old engine: 5 of 8 fail
(for example two flagged hosts in the admin subnet produced a Block on the public subnet).

**Localize.** `PolicyEngine.__init__` collapsed the catalog to one subnet; `_holds` ignored which
subnet a rule was looking at.

**Fix.** `subnet` is now bound like `host`: the engine tries each of its subnets in catalog
order, and when a rule also uses `host`, `subnet` is that host's subnet. Blocked sources are kept
per subnet.

**Guard.** Rep invariant "one blocked set per subnet, each inside that subnet's sources", asserted
by `_check_rep()`. Tests: `tests/test_policy_engine_multi_subnet.py`.

## BUG-6: the parser accepted meaningless rules and reported one error at a time

**Symptom.** Duplicate rule names parsed. `rule a: when phase(1) do Remove(host);` parsed, and the
engine would then remove the first host forever, because nothing bound `host`. `phase(7)` parsed.
Semantic errors had no line or column, and a syntax error stopped the parse at the first problem.

**Reproduce.** `PolicyParser().parse(...)` on each of those texts on the old code returns a Policy.

**Localize.** The checks lived only in the AST constructors (no position) and in the engine, and the
parser's error listener raised on the first syntax error.

**Fix.** The tree is built by `_AstBuilder`, a subclass of the generated ANTLR `SentinelVisitor`. It
checks every rule, reports duplicate names, host actions with no host-binding condition and phases
outside 0..2, each with line and column, and carries on with the next rule.
`parse_with_errors` returns a `ParseResult` with every problem and never raises for bad policy
text. `parse` keeps the strict behaviour (SyntaxError or ValueError, with the position).

**Guard.** `ParseResult` rep invariant (a policy exactly when there are no issues), `PolicyIssue`
invariant (kind, non-negative position, message), and `tests/test_policy_parser_recovery.py`.

## BUG-7: the engine picked a host whose action was not usable

**Symptom.** A rule such as `rule r: when flagged(host) do Remove(host);` returned
`Remove host_0` even when the catalog marked that action `[Invalid]`. The Defender replaced it
with Sleep, and the engine never tried the next host, so other flagged hosts were ignored.

**Reproduce.** Build a catalog with `[Invalid] Remove host_0` and a usable `Remove host_1`, flag
both hosts, and call `decide`. The old engine answers `Remove host_0`; the Defender sends Sleep.

**Localize.** `PolicyEngine._build` returned `Action(kind, host)` for host actions without asking
the catalog, while traffic actions already checked `is_valid`.

**Fix.** Host actions are checked with `catalog.is_valid`. An unusable one gives None, so
`_try_rule` moves on to the next host. The engine's `_check_rep` also rejects a bool as the
analysis lifetime (the same bool-as-int mistake as BUG-3).

**Guard.** `test_skips_host_with_unusable_action_and_picks_next_usable_host` in
`tests/test_policy_engine.py`, and the `_ttl = True` case in
`tests/test_check_rep.py::test_engine_decide_asserts_the_rep`.

## BUG-8: Observation accepted a float as its mission phase

**Symptom and reproduction.** Construct `Observation(step=1, agent="blue_agent_0",
phase=1.0)`. It stores `1.0` even though the phase is an integer field.

**Cause.** Python compares `1.0` equal to `1`, so the membership check passed.

**Fix and guard.** Check the integer type as well as the range, while still rejecting
bools. `test_rejects_bad_phase` checks `0.0`, `1.0` and `2.0` alongside the existing
invalid values. Integer phases `0`, `1` and `2` remain valid.

## BUG-9: ObservationBuilder silently changed invalid message bits

**Symptom and reproduction.** Build an observation with `{"message": [[2] + [0] * 7]}`.
The first bit came out as `True`, hiding the invalid input. A string such as `"0"`
also became `True`.

**Cause.** The builder passed each value directly to `bool()` before checking it.

**Fix and guard.** Normalize simulator arrays to Python values, check that each bit
is a bool or an integer `0` or `1`, then copy the rows into tuples. The builder raises
`ValueError` for malformed messages. `test_rejects_nonbinary_message_values` checks
invalid bits, and the existing binary-message tests verify that valid bits are preserved.

## BUG-10: PolicyValidator accepted rules with no usable target

**Reproduce.** Give the validator a catalog with `Analyse` on a host outside both
of its blockable subnets. A rule that combines `alert(host)` with
`flagged_count(subnet) == 0` and requests `Analyse(host)` passes validation, but the
engine has no usable target for that rule. An `AllowTraffic` rule also passes when its
only allowed route has no matching blockable source and destination.

**Cause.** The validator checked for hosts, subnets, and action types independently.
The engine binds the host to its subnet and can reopen only a route it tracks as
blockable.

**Fix and guard.** Validation and execution now share catalog bindings and action
candidate generation. Validation requires at least one usable candidate per rule.
`test_policy_validator.py` covers disjoint and matching host/subnet combinations,
plus mismatched and matching traffic routes.

## BUG-11: The decision pool accepted more than four workers

**Reproduce.** Construct `StepPool(workers=5)` or pass `workers=5` to an
`EpisodeRunner`. Both accept it despite the roadmap's four-worker limit.

**Fix and guard.** The pool now rejects worker counts outside 1 to 4. The runner
uses the same limit. `test_step_pool.py` checks that four decisions can overlap
and the fifth still completes. `test_episode_runner.py` verifies that all four
supported settings produce the same results and that larger counts are rejected.

## Investigated, not a bug: our phase differs from CybORG's variable by one step

`check_observations.py` showed our phase one step ahead of `env.unwrapped...mission_phase`
after steps 167 and 334. `SimulationController.step()` calls
`check_next_phase_on_update_step(self.step_count)` before it increments `step_count`, so the
k-th call runs under phase(k-1) and the variable is stale until the next call. Our `phase`
is the phase the *next* action will run under, which is what a policy needs. No change was
made. The reasoning is recorded in the `mission_phase.py` module docstring.

## Minor fixes (not counted in the sprint)

- `pyproject.toml` had `dependencies` under `[tool.pytest.ini_options]` and no `[project]`
  table, so `pip install -e .` failed (found in review of the DSL branch).
- `scripts/setup_antrl.ps1` was misspelled against the README (renamed).
- `defender.Policy` (the protocol) and `syntax_tree.Policy` (the AST) shared a name; the protocol is now `DefenderPolicy`, as in the UML.

## AuditLog development: check a damaged lock before using it

**Reproduce.** The whitebox test replaces `AuditLog._lock` with None, False or an
unrelated object, then calls `record()` or `entries()`. The first implementation raised
AttributeError instead of the invariant's AssertionError in all six cases.

**Localize.** Both methods tried entering the lock before `_check_rep()` checked its type.

**Fix and guard.** Assert the lock type before entering it, then check the complete
representation while holding the lock. The six cases in
`test_public_log_operations_detect_a_broken_lock` now pass.

## AuditLog development: recording cost grew with the square of the log

**Reproduce.** Record 500 entries (0.11 s), then 2,500, which is one episode of five defenders
over 500 steps: 2.7 s. The time grows with the square of the number of entries.

**Localize.** `record()` called `_check_rep()`, which re-validated every stored entry (and each
entry's Action) at the start and end of every call, about n*n/2 entry checks in total.

**Fix.** Entries are immutable and validated when created and appended, so `record()` now checks the
structure and the newest entry only. `entries()` still audits every stored entry.

**Guard.** `test_recording_cost_grows_linearly_not_quadratically` counts entry checks, so it is
deterministic and has no timing. `test_entries_audits_every_stored_entry_not_only_the_newest`
shows that damage to an older entry is still caught. 25,000 records now take 0.14 s.
