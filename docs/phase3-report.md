---
title: "Sentinel: Phase 3 report"
subtitle: "Concurrency, DSL execution engine, integration and team workflow"
author: "SE314 Software Construction, Domain: Defense and Security (CAGE Challenge 4)"
---

# 1. What this report covers

Phase 3 of the semester project asks for four things: a concurrent execution model, thread safety
with an argument that races cannot happen, a DSL execution engine that runs the parsed rules, and
a team Git workflow with peer review. This report says where each one is in Sentinel, why it is
built that way, and what evidence backs it. It also says what does not work, because a limit that
is stated is better than one that is found.

| Phase 3 requirement | Where it is in Sentinel | Evidence |
|---|---|---|
| Shared-memory / message-passing model | `StepPool` (shared memory, thread pool), `MessageBus` (message passing) | `tests/test_step_pool.py`, `tests/test_message_bus.py`, `tests/test_messaging_runner.py` |
| Thread safety and race-condition argument | Section 3 of this report; locks in `MessageBus`, `AuditLog`, `JobManager`; confinement in `PolicyEngine` | concurrent tests with barriers; identical results for 1 to 4 workers |
| DSL execution engine (code as data) | `PolicyEngine` runs the immutable syntax tree from `PolicyParser` | `tests/test_policy_engine*.py`, `tests/test_policy_rules.py` |
| Concurrent workers that evaluate rules | five defenders decide in `StepPool` worker threads, each running its own `PolicyEngine` | `test_the_runner_really_decides_in_worker_threads_when_asked_to` |
| Team Git flow and peer reviews | feature branches and pull requests (Section 7) | GitHub history |

The full suite is 2012 automated tests, all passing on `main`.

# 2. Concurrent design

## 2.1 The model

One episode is a loop of steps. In every step:

1. The **main thread** builds an immutable `Observation` for each of the five defenders.
2. `StepPool.choose_all` gives each defender's `choose` call to a worker thread (1 to 4 workers;
   with 1 worker nothing is threaded). The five decisions run at the same time.
3. The main thread collects the five `Move` objects **in sorted defender order**.
4. The main thread writes the audit entries, sends the actions to the simulator and adds the
   team reward once.

Only step 2 runs in other threads. The simulator (CybORG), the `ScoreKeeper`, the observation
builder and the audit log writes all stay on the main thread. This is the key design choice: the
parts that are hard to make thread-safe are simply never shared.

## 2.2 Two models, used for two jobs

- **Shared memory with a thread pool** (`StepPool`): the defenders decide in parallel. They share
  no mutable data (Section 3), so no lock is needed for the decisions themselves.
- **Message passing** (`MessageBus`): defenders can send each other eight-bit messages, like the
  CAGE 4 message block. The bus has two phases. A message posted in step *t* is only readable in
  step *t + 1*. Because of this, what a defender reads never depends on which thread ran first.

## 2.3 Why not more speed

Threads gave no speed-up. The simulator runs on the main thread, and Python's global interpreter
lock lets only one thread run Python code at a time. The aim was correct and repeatable
concurrency, and that is what we measured (Section 4). The assignment mentions Java utilities; the
Python equivalents we used are `concurrent.futures.ThreadPoolExecutor` (executor), `threading.Lock`
(explicit lock, mutual exclusion) and `threading.Barrier` (in tests).

# 3. Thread safety: why races cannot happen

A data race needs two threads that touch the same mutable data with at least one write and no
ordering between them. So the argument is a list of all shared data and the reason each one is safe.

| Shared data | Who touches it | Why it is safe |
|---|---|---|
| `Observation`, `Action`, `Move`, `Message`, `SecurityEvent`, `AuditEntry` | read by many threads | **Immutable** (frozen dataclasses). Read-only data cannot race. |
| `Defender` and its policy (`PolicyEngine` marks, blocked sources) | exactly one worker thread per step | **Confinement.** The runner builds one policy per defender with a factory. No two threads hold the same one. |
| The `Defender` results | worker writes, main thread reads | `Future.result()` returns only after the worker has finished, so the read happens after the write. |
| `MessageBus` (`_staged`, `_delivered`, `_advances`) | any thread | One `threading.Lock` guards every read and write. Each method takes the lock once and does a short, complete update. |
| `AuditLog` (`_entries`) | any thread | One lock guards `record` and `entries`. `entries()` returns a tuple copy, so a reader never sees a half-written list. |
| CybORG simulator, `ScoreKeeper`, `ObservationBuilder` | main thread only | Not shared at all. |
| GUI `JobManager._job` | HTTP handler threads and the job thread | One lock guards every read and write; `snapshot()` returns a copy. A second `start()` while a job is running is rejected under the same lock. |

**Argument for the decision step.** In step *t* each worker *a* computes `choose(obs[a])` using
only `obs[a]` (immutable) and the state of defender *a* (confined to worker *a*). The write sets of
different workers are disjoint, and everything they share is read-only. So there is no data race
and the result of each call does not depend on scheduling. The pool returns results in sorted order,
so the whole step is equal to the serial loop over the sorted names. This is exactly what
`StepPool.choose_all` promises in its contract and what the tests check.

**Argument for the locks.** In the current runner, `MessageBus.post` and `AuditLog.record` are
called from the main thread only. We still made both classes thread-safe and tested them with
real threads, because a class that is "safe only if used correctly" is a trap for the next
developer. The lock makes each operation atomic, so the representation invariant (checked by
`_check_rep()`) holds whenever the lock is free.

**No deadlock.** Every lock is held for one short operation and no code holds one lock while it
asks for another. So a circular wait cannot form. A policy that never returns is handled by the
`StepPool` timeout: the pool is closed and `TimeoutError` is raised. Python cannot kill a running
thread, so the stuck thread stays behind; we say this openly.

**What the tests show.**

- `test_concurrent_writers_and_readers_preserve_entries_and_snapshots`: five writers, 50 entries
  each, all 250 entries kept, every writer's entries in its own order, and every snapshot is a
  prefix of the final log.
- `test_concurrent_posts_by_different_senders_are_all_kept` and
  `test_when_one_sender_posts_from_many_threads_exactly_one_post_wins`: with 12 threads posting for
  the same sender, exactly one succeeds and 11 are rejected.
- A 200-step, five-thread run of the bus where no reader ever sees a half-published step.
- `test_four_threads_give_exactly_the_same_result_and_audit_log_as_no_threads`, the same for
  1, 2, 3 and 4 workers, and 15 repeated threaded runs that all agree.
- `test_no_worker_thread_is_left_behind_after_a_run_or_after_an_error`.

Tests can show the absence of a race on the runs they try; the argument above is what explains why
it holds in general.

# 4. Results of the concurrency check on the real simulator

With 1 thread and with 5 threads the team score and the whole audit log were identical on seeds
1234, 1 and 2. That run was made before the limit of four workers (BUG-11); the code now accepts
1 to 4 workers and the tests check every allowed count. Messaging was checked on the real simulator
too: a defender that talks plays exactly the same actions and gets the same score as one that is
silent (2495 messages per run on each of the three seeds).

# 5. The DSL execution engine (code as data)

A Sentinel policy is text in the Sentinel language. It is turned into data and then run:

1. **Grammar** (`Sentinel.g4`, ANTLR) defines rules such as
   `rule decoy_first: when not decoyed(host) do DeployDecoy(host);`.
2. **Parser** (`PolicyParser`) builds an **immutable syntax tree** (`Policy`, `Rule`, `Condition`,
   `ActionSpec`). Syntax errors are collected with line and column and do not crash the program.
3. **Validator** (`PolicyValidator`) checks action names, arguments and reachability against the
   action catalog, so a rule that could never produce a usable action is reported before a run.
4. **Engine** (`PolicyEngine`) implements `DefenderPolicy.decide(observation)`. It first updates
   what the defender remembers (marks such as decoyed, analysed, flagged, removed), then tries the
   rules from top to bottom and returns the action of the first rule that holds, or Sleep.

The conditions `and`, `or` and `not` are recursive data types: the engine evaluates them by
recursion on the tree, and the recursion ends at the simple conditions. The same tree is used
by the validator and the engine, which is why the policy can be edited without touching Python.

**Concurrency and the engine.** The engine keeps per-defender marks, so it is *not* shared: each
worker thread owns its own engine ("thread safety by confinement" is written in its class
docstring). This is also why the engine needs no lock.

**Results.** On 10 seeds the rules score on average -1105.7 against -6074.4 for doing nothing and
win on all 10 (rewards are penalties, so higher is better). Details: `docs/evaluation_results.md`.

# 6. Integration

- **Runner and command line.** `EpisodeRunner` plays a whole episode: simulator, observation
  builder, defenders, `StepPool`, `ScoreKeeper` and `AuditLog`. `python -m sentinel --policy ...
  --seed ... --steps ... --workers 1..4` runs it and prints a `RunReport`.
- **Graphical interface (FR-27).** A local web app in `gui/` with a Python server in
  `src/sentinel/gui_api/`. `JobManager` starts a real `EpisodeRunner` in a background thread, so
  the page stays responsive; progress is read through the locked `snapshot()`. The server listens
  on `127.0.0.1` only, accepts only policy files from `policies/` by plain name, and reads
  episode files by plain name (path-traversal attempts are tested). It validates policies with
  the real parser.
- **Limits of the GUI** (also in `docs/as-built-changes.md`): a running episode cannot be
  cancelled; the engine does not record which rule fired; red and green in the 3D view are the
  simulator's hidden state ("god view"), not what the defenders see; the 10-seed chart shows the
  recorded results, not a live run.

# 7. Team Git flow and peer review

The repository `hk8028844/sentinel` uses feature branches and pull requests into `main`; `main`
is not pushed to directly. Examples from the GUI work:

| Branch | What it did | Notes |
|---|---|---|
| `feature/gui-3d` | multi-page 3D command centre on the real backend | built as three commits (backend, front end, recorder and samples) |
| `feature/gui-3d` (Armaghan's follow-up commits) | accessibility, keyboard navigation, readability, orange theme | reviewed before it was merged, see below |
| `feature/gui-small-fixes` | commit `3f802e5`: distinct Remove colour, fixed-size labels, scrollbar fix, auto-fit camera, docs | merged into `main`, 2012 tests passed after the merge |

**Peer-review findings that led to changes.** Reviewing Armaghan's follow-up commits found that
`index.html` loaded `js/vendor/three.min.js`, `OrbitControls.js` and two font files that were not
committed, so the 3D view showed "3D view unavailable" on a clean checkout. The reviewer also found
a CSS block pasted twice and a legend that said "Blue defender tower" next to an orange swatch. The
fix bundled the libraries and fonts and added `tests/test_gui_assets.py`, which fails whenever the
HTML, CSS or a JavaScript import points at a missing file. The review also confirmed good work:
a null-episode crash fixed in the render loop and a correction from "ten actions" to the seven
action names in the grammar.

**Before you submit, fill in the real GitHub data.** This report cannot see the pull request
numbers or comments. For each merged pull request add its number, author, reviewer and one
sentence on what the reviewer asked for. Paste the review findings above into the matching pull
request as comments if they are not already there, because the rubric asks for *documented* peer
reviews. The stray branch `revert-24-feature/audit-log` should be closed without merging.

| PR | Branch | Author | Reviewer | What the review changed |
|---|---|---|---|---|
| # | | | | |
| # | | | | |
| # | | | | |

# 8. Limits we state openly

- No rule reads defender messages yet, so messages change no score. `SharingPolicy` shows the
  channel works.
- `AttackPathFinder` (recursive search) is built and tested but the engine does not use it.
- Rules 8 and 9 (block, allow) never fire, because rules 5 and 7 catch flagged hosts first;
  moving them earlier made the score worse.
- Threads give no speed-up in Python.
- The thread-safety argument depends on one policy object per defender. A policy factory that
  returned one shared object for all five defenders would break it; nothing in the runner checks this.
- Results are for 10 seeds and one scenario. They show the rules beat Sleep there, not that they
  are optimal.

# 9. Concept map for Phase 3

| Course concept | In Sentinel |
|---|---|
| Message-passing model | `MessageBus`, `MessageCodec`, `SharingPolicy` |
| Shared-memory model | `StepPool` worker threads, `AuditLog` |
| Thread safety, race conditions | Section 3: immutability, confinement, locks, main-thread-only simulator |
| Mutual exclusion | `threading.Lock` in `MessageBus`, `AuditLog`, `JobManager` |
| Deadlock avoidance | no nested locks; timeout in `StepPool` |
| DSL execution engine, code as data | `PolicyEngine` runs the immutable syntax tree |
| Recursive data types | `And`, `Or`, `Not` conditions evaluated by recursion |
| Team Git flow, peer review | Section 7 |
