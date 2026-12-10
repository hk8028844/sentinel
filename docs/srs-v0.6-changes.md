# SRS v0.5 to v0.6: the exact edits

Apply these to `Sentinel_SRS_v0.5.pdf` (edit the source document, then export v0.6). Each row
names the section or ID, what v0.5 says, and what v0.6 should say. All numbers come from runs on
the real simulator or from the test suite (1972 tests pass on this branch).

## 1. Version history: add this row

| Version | Date | Change |
|---|---|---|
| 0.6 | 10 Dec 2026 | As-built update. Instructor accepted rule-based agents (OI-3 closed). Open issues OI-9, OI-11, OI-12 closed and OI-14 updated from real runs. Traceability matrix updated to the implemented classes. FR-14 and FR-21 implemented (MessageBus, StepPool, SharingPolicy). Results added (Section 13). Limitations listed. |

## 2. Open issues (Section 8)

| ID | v0.5 status | v0.6 text and status |
|---|---|---|
| OI-3 | Open, "to be asked on Day 1" | **Closed.** The instructor replied that rule-based agents are acceptable instead of reinforcement learning. Keep her reply (email) as the evidence. |
| OI-9 | Partly answered, "full log comparison pending" | **Closed.** Seed 1234 is accepted. Repeated runs gave identical reward histories. Serial and 5-thread runs on seeds 1234, 1 and 2 gave identical results and identical audit logs (2495 decisions each). The 10-seed evaluation gave identical totals on two different machines (the team laptop and a second test machine). |
| OI-11 | Open, "test planned for Day 2" | **Closed.** While an action runs, the defender's observation reports success IN_PROGRESS. Remove takes 3 steps and Restore 5. Observed on the real simulator: busy for steps 1 to 4 of a Restore, finished at step 5. The Defender sends Sleep while busy and does not ask the policy. |
| OI-12 | Mostly answered, "mission phase to check" | **Closed.** The mission phase does not appear in the alerts that were printed. It is derived from the step number (phase 0: steps 0 to 166, phase 1: 167 to 333, phase 2: 334 to 499). CybORG's own phase variable, read right after a step, lags by one step, so ours is the phase the next action runs under. Only a sample of alerts was printed, so "never present" is not proven. |
| OI-14 | Open | **Partly answered.** An alert alone cannot separate green from red activity. A finished Analyse lists suspicious files under "Files" (8 of 16 analyses in one probe). A host is "flagged" only after such a finding, never because of an alert. |
| OI-15 | Open | **Still open.** The assignment sheet does not say what to hand in. Ask the instructor (message in `open-items-and-messages.md`). |

## 3. Requirements (Section 4 and 5)

| ID | Change |
|---|---|
| FR-13 | Keep "-6455 over 499 steps with seed 1234" but say **team total, counted once**. All five defenders receive the same reward, so each defender's total equals the team total. Reproduced through our own runner. |
| FR-14 | Add: implemented. `MessageCodec` packs and unpacks the 4 x 8-bit block. `MessageBus` delivers messages posted in step t during step t + 1. `SharingPolicy` composes and receives them, and `EpisodeRunner(messaging=True)` connects them. **Limitation:** messages travel on our in-process bus, not through the CC4 wrapper's own message block. |
| FR-21 | Add: implemented. `StepPool` runs the decisions on a thread pool (workers, timeout). Only the main thread calls `EnvAdapter.step`. `MessageBus` and `AuditLog` are protected by locks. Workers are limited to 1 to 4 (`MAX_WORKERS`, BUG-11). Verified on the real simulator: identical results and audit logs with 1 and 5 threads (measured before the limit was added). Threads did not make runs faster. |
| FR-23 | Implemented. `RunReport` summarises one episode (team score, actions sent per defender, replaced and skipped decisions) and is printed by the command line `python -m sentinel --policy <file> --seed <n> --steps <n> --workers <1-4>`. For several seeds, `EvaluationReport.format_table()` and `format_actions()` print mean, standard deviation, gain over a baseline, wins per seed and action counts. |
| NFR-02 | Memory with red and green active has **not been re-measured**. Keep the 1 GB target as "to be measured". Do not quote 329 MB. |
| NFR-03 | Measured: one 500-step episode (499 steps) took 14 to 51 seconds on the development laptop depending on load (typically 15 to 20 s). The target of 60 s was met, with little margin on a busy machine. |
| Section 7 | Keep "A graphical interface" out of scope. The command-line entry point was built (see FR-23). |

## 4. Traceability matrix (Section 10): new status column

| Requirements | Component | Test file(s) | Status |
|---|---|---|---|
| FR-01 to FR-04 | ScenarioConfig, EnvAdapter, cyborg_factory, EpisodeRunner | test_scenario_config.py, test_env_adapter.py, test_episode_runner.py | Implemented |
| FR-05, FR-07 | ObservationBuilder, Observation, FileFinding | test_observation.py, test_observation_builder.py, test_finding.py, test_findings_in_observation.py | Implemented |
| FR-06 | SecurityEvent | test_security_event.py, test_security_event_pid.py | Implemented |
| FR-08, FR-09 | Defender, ActionType | test_defender.py | Implemented |
| FR-10 | ActionCatalog | test_action_catalog.py | Implemented |
| FR-11 to FR-13 | DefenderPolicy, SleepPolicy, the 10-rule policy file (replaces LancerPolicy) | test_defender.py, test_policy_rules.py | Implemented |
| FR-14 | Message, MessageCodec, MessageBus, SharingPolicy | test_messages.py, test_message_bus.py, test_sharing_policy.py, test_messaging_runner.py | Implemented (in-process) |
| FR-15 | ScoreKeeper | test_score_keeper.py | Implemented |
| FR-16 to FR-19, FR-25, FR-26 | Sentinel.g4, PolicyParser, syntax tree, PolicyValidator, PolicyEngine, policy file, write-up | test_parser.py, test_policy_parser*.py, test_syntax_tree.py, test_policy_validator.py, test_policy_engine*.py, test_policy_rules.py | Implemented |
| FR-20 | AttackPathFinder | test_attack_paths.py, test_attack_paths_exhaustive.py | Implemented, not wired into the engine |
| FR-21 | StepPool, MessageBus, AuditLog | test_step_pool.py, test_message_bus.py, test_audit_log.py, test_episode_runner.py | Implemented |
| FR-22 | AuditLog, AuditEntry | test_audit_log.py | Implemented |
| FR-23 | RunReport, cli, Evaluator, PolicySummary, EvaluationReport | test_run_report.py, test_cli.py, test_evaluation.py | Implemented (command line and printed tables) |
| FR-24 | RunRepository | - | Not scheduled (optional) |

## 5. New Section 13: Results and limitations

Copy the table and the limitations from `docs/as-built-changes.md` (sections 4 and 6).
