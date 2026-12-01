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

## AuditLog development: check a damaged lock before using it

**Reproduce.** The whitebox test replaces `AuditLog._lock` with None, False or an
unrelated object, then calls `record()` or `entries()`. The first implementation raised
AttributeError instead of the invariant's AssertionError in all six cases.

**Localize.** Both methods tried entering the lock before `_check_rep()` checked its type.

**Fix and guard.** Assert the lock type before entering it, then check the complete
representation while holding the lock. The six cases in
`test_public_log_operations_detect_a_broken_lock` now pass.
