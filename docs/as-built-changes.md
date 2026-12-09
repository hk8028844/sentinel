# As-built changes (SRS and UML update)

This lists what the finished code does and where it differs from SRS/UML v0.5.

## 1. Classes that now exist (add to the UML)

| Package | Class | Job |
|---|---|---|
| runner | ScenarioConfig | seed and episode length (defaults 1234 and 500) |
| runner | EnvAdapter, StepOutput | checked view of the CC4 wrapper; ends the episode safely |
| runner | cyborg_factory.make_wrapper | builds the real simulator with red and green agents passed explicitly |
| runner | ScoreKeeper | adds up the shared team reward once |
| runner | Defender, Move, SleepPolicy | one defender: observation in, action number out |
| runner | EpisodeRunner, EpisodeResult | plays a whole episode and returns an immutable result |
| runner | StepPool | the five defenders decide at the same time, with a timeout |
| comm | MessageBus | thread-safe two-phase message exchange (posted in step t, read in step t+1) |
| report | AuditLog, AuditEntry | thread-safe record of every decision |
| report | Evaluator, PolicySummary, EvaluationReport | plays policies on many seeds; mean, std dev, gain, wins |

## 2. Facts found by running the real simulator (replace assumptions)

- Red and green agent classes must be passed explicitly. Their defaults are None, and with
  None nothing happens: every reward is exactly 0.
- The generator's default episode length is 100. We use steps=500. Each episode plays 499 steps.
- All five defenders receive the same reward each step (one team reward). ScoreKeeper counts it
  once and raises an error if the five values ever differ.
- Alerts are keyed by host name. IP addresses are not unique per host, so SecurityEvent
  identifies a host by name.
- The raw observation contains no mission phase. We derive it from the step number
  (phase 0: steps 0-166, phase 1: 167-333, phase 2: 334-499).
- A finished Analyse lists suspicious files under "Files". A host is "flagged" only when an
  Analyse returned at least one file. An alert alone never flags a host.
- Monitor runs automatically every step, so it is not a real defender choice.
- A busy defender (Remove takes 3 steps, Restore 5) has its new action dropped by CybORG, so
  the Defender sends Sleep and the policy is not asked.

## 3. Numbers to correct in the SRS

- The earlier "2.6 s and 329 MB" smoke test ran without red and green agents. A real
  499-step episode takes roughly 14 to 20 seconds on the team laptop (memory not re-measured).
- Baseline: five Sleep defenders on seed 1234 score -6455.0 through our own runner, matching
  the first exploration script.
- Same seed, same episode: confirmed (identical reward history and identical audit logs).

## 4. Results (10 seeds: 1234, 1, 2, 3, 4, 5, 6, 7, 8, 9)

| policy | mean | std dev | best | worst | gain over sleep | wins |
|---|---|---|---|---|---|---|
| sleep | -6074.4 | 1185.5 | -4126 | -8417 | - | - |
| rules | -1105.7 | 374.6 | -453 | -1596 | +4968.7 | 10/10 |

Rewards are penalties, so higher is better. The rules beat doing nothing on every seed.

Rules 8 and 9 (block_spread, allow_clear) never fire: any flagged host triggers rule 5 or
rule 7 first. Moving them earlier made the score worse (mean -1602.5 and -1620.2 against
-1280.8 on four seeds), so the policy file was left unchanged.

## 5. Concurrency (FR-27)

- MessageBus: messages posted in step t are readable only in step t+1, so no defender's view
  depends on thread timing. A lock makes every operation atomic.
- StepPool: the five defenders decide in parallel, results come back in sorted order, and a
  timeout closes the pool if a policy never returns.
- Verified on the real simulator (seeds 1234, 1, 2): one thread and five threads give identical
  results and identical audit logs. Threads did not make runs faster; the goal was correctness.

## 6. Known limitations (state these openly)

- MessageBus is built and tested but not connected to the runner: policies can only return
  actions, so they cannot send messages yet.
- There is no GUI (it was out of scope in the SRS) and no command-line entry point.
- Rule thresholds (3 ports, more than 5 connections, 2 flagged hosts) are first guesses,
  checked only by the experiment in section 4.
- Results come from 10 seeds on one scenario. They show the rules beat Sleep here, not that
  they are optimal.