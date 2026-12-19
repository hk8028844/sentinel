# As-built summary (what the finished code does)

Written on 10 December 2026 from the code on main. The full requirements and design as built
are in `Sentinel_SRS_v0.6.pdf` and `Sentinel_UML_v0.6.pdf`.

## 1. Classes that exist

| Package | Class | Job |
|---|---|---|
| model | Action, ActionType | one of the 8 CC4 actions, with its target and (for traffic actions) its source subnet |
| model | SecurityEvent, FileFinding | one alert entry on a host; one suspicious file found by Analyse |
| model | Observation, mission_phase | everything one defender knows at one step; phase 0, 1 or 2 from the step number |
| model | Message | sender plus exactly 8 bits |
| runner | ObservationBuilder | raw CybORG dictionary to an immutable Observation |
| runner | ActionCatalog | action to the wrapper's action number; unusable action to Sleep |
| runner | Defender, Move, SleepPolicy | one defender: observation in, action number out; busy defenders send Sleep |
| runner | ScenarioConfig, EnvAdapter, StepOutput, make_wrapper | the checked link to the CC4 simulator |
| runner | ScoreKeeper | adds the shared team reward once |
| runner | StepPool | the five defenders decide at the same time, with a timeout |
| runner | EpisodeRunner, EpisodeResult | plays a whole episode (optionally with threads and messaging) |
| comm | MessageCodec | packs and unpacks the 4 x 8-bit message block |
| comm | MessageBus | thread-safe two-phase delivery: posted in step t, read in step t + 1 |
| comm | SharingPolicy | wraps any policy; sends "alert seen" and "file found" bits; stores what it hears |
| dsl | Sentinel.g4, PolicyParser, syntax tree, PolicyValidator, PolicyEngine | the little language |
| analysis | AttackPathFinder | all simple paths between subnets (recursive search) |
| report | AuditLog, AuditEntry | thread-safe record of every decision |
| report | Evaluator, PolicySummary, EvaluationReport | many policies on many seeds, with summary tables |
| report | RunReport | readable summary of one episode: team score and actions per defender |
| (package) | cli, `__main__` | command line: `python -m sentinel --policy ... --seed ... --steps ... --workers ...` |

## 2. Facts found by running the real simulator

- Red and green agent classes must be passed explicitly. Their defaults are None, and with None
  nothing happens: every reward is exactly 0.
- The generator's default episode length is 100. We use steps=500; an episode plays 499 steps.
- All five defenders get the same reward each step. ScoreKeeper counts it once and raises an
  error if the five values ever differ.
- Alerts are keyed by host name. IP addresses are not unique per host.
- The raw observation has no mission phase. We derive it from the step number.
- A finished Analyse lists suspicious files under "Files". A host is flagged only after such a
  finding. An alert alone never flags a host (green users cause alerts too).
- Monitor runs automatically every step.
- A busy defender (Remove: 3 steps, Restore: 5 steps) has new actions dropped by CybORG, so our
  Defender sends Sleep and does not ask the policy.

## 3. Same seed, same result

The same seed gives the same episode, the same scores and the same audit log. With 1 thread and
with 5 threads the result and the whole audit log were identical (seeds 1234, 1, 2). That run was
made before the four-worker limit was added; the code now accepts 1 to 4 workers.

## 4. Results (10 seeds: 1234, 1, 2, 3, 4, 5, 6, 7, 8, 9)

| policy | mean | std dev | best | worst | gain over sleep | wins |
|---|---|---|---|---|---|---|
| sleep | -6074.4 | 1185.5 | -4126 | -8417 | - | - |
| rules | -1105.7 | 374.6 | -453 | -1596 | +4968.7 | 10/10 |

Rewards are penalties, so higher is better. The rules beat doing nothing on every seed. Details
per seed and the experiment on rules 8 and 9 are in `evaluation_results.md`.

## 5. Concurrency and messaging

- `StepPool`: decisions run on up to `workers` threads (1 to 4, `MAX_WORKERS`, BUG-11), results come back in sorted defender
  order, a timeout closes the pool if a policy never returns. Python cannot kill a stuck thread,
  so after a timeout the stuck thread is left behind and the pool stays closed.
- `MessageBus`: a lock makes every operation atomic. Because messages posted in step t are only
  readable in step t + 1, no defender's view depends on which thread ran first.
- `EpisodeRunner(messaging=True)`: at every step each policy that has `receive()` gets the inbox
  of the previous step, then the defenders decide, then each policy that has `compose()` posts a
  message (in sorted order), then the bus advances. A new bus is made for every episode.
- Measured: threads gave no speed-up (Python's global lock and the simulator dominate). The goal
  was correct, repeatable concurrency, not speed.
- Checked in tests that a defender wrapped in `SharingPolicy` plays exactly the same actions and
  gets exactly the same score as without it (`test_messaging_runner.py`).
  `scripts/check_messaging.py` repeats that check on the real simulator.

## 6. Known limitations (say these openly in the viva)

- Messages travel on our in-process `MessageBus`. They are not yet passed to the CC4 wrapper's
  own message block, and the 10 rules do not read them. So messages do not change any score yet.
  `SharingPolicy` shows the channel works; using the messages in decisions is future work.
- `AttackPathFinder` is built and tested but not used by the engine.
- The GUI (SRS v0.6 FR-27) now exists: a local web app in `gui/` with a small Python server in
  `src/sentinel/gui_api/` (start it with `scripts/serve_gui.py`, see `gui/README.md`). It starts real
  runs through `EpisodeRunner` in a background thread, replays episodes in 3D, shows the five defenders
  and the audit log, validates policies with the real parser and charts the evaluation. Its limits:
  a running episode cannot be cancelled (CybORG cannot be stopped safely); the engine does not record
  which rule fired, so Policy Studio cannot highlight one; red and green positions in 3D are the
  simulator's hidden state (god view), not what the defenders see; the 10-seed evaluation chart shows
  the recorded results from `docs/evaluation_results.md`, not a live run. The command line
  (`python -m sentinel`) prints a `RunReport` for one episode, and `EvaluationReport` prints the
  multi-seed tables (FR-23).
- Rules 8 and 9 (block, allow) never fire because rules 5 and 7 catch flagged hosts first.
  Moving them earlier made the score worse, so the policy file was left unchanged.
- Rule thresholds (3 ports, more than 5 connections, 2 flagged hosts) are first guesses.
- Results come from 10 seeds on one scenario. They show the rules beat Sleep here, not that they
  are optimal. Memory use with red and green active has not been re-measured.
