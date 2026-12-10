# Test design: equivalence partitions and boundary values

Every class was written test-first (a commit of failing tests, then the implementation).
For each input, the tests take one representative from each equivalence class and the
values on either side of every boundary. Blackbox tests use only the public contract;
whitebox tests (`test_check_rep.py`, `test_rep_exposure.py`) reach into the representation.

| Class / function | Input | Partitions | Boundary values tested |
|---|---|---|---|
| `mission_phase(step, total)` | step | below 0 (invalid), phase 0, phase 1, phase 2, at or past total (invalid), bool (invalid) | -1, 0, 166, 167, 333, 334, 499, 500 (500 steps); 33/34, 66/67, 67/68, 99/100 (100 and 101 steps) |
| `phase_sizes(total)` | total | below 3 (invalid), total % 3 == 0, 1, 2, bool (invalid) | 0, 1, 2, 3, 100, 101, 500, 501 |
| `SecurityEvent` | step | negative (invalid), non-negative, bool (invalid) | -1, 0, True |
| | host | empty or None (invalid), non-empty | "", None |
| | IPv4 | wrong shape, octet out of range, leading zero, not a string, valid | "10.0.90", ".256", ".002", None, 0.0.0.0, 255.255.255.255 |
| | port | below 0, in range, above 65535, bool, None (absent) | -1, 0, 65535, 65536, True |
| | details | None (invalid), up to 500 characters, over 500 | length 500 and 501 |
| | pid | negative, non-negative, string, float, bool | -1, 0, "12", 1.5, True |
| `Action` | type | not an ActionType (invalid), no-target type, host type, traffic type | all 8 types |
| | target / source | missing, empty, wrong type, valid, same subnet twice | None, "", 5 |
| `FileFinding` | density | below 0, 0 to 1, above 1, string, None, bool | -0.1, 0, 1, 1.1 |
| | step, host, name, path | negative or bool step; empty or non-string host and name; non-string path | -1, 1.5, True, "", None |

| `Message` | sender / payload | the five blue IDs, unknown ID; tuple of 8 bools, mutable list, wrong length or element type | empty text, blue_agent_5, 0, 7, 8 and 9 bits |
| `MessageCodec.encode/decode` | payload bits | bools, integer 0/1; non-binary integers, floats, text, None | all 256 payload patterns round-trip for all five sender IDs; -1, 0, 1, 2, 0.0 and 1.0 |
| `MessageCodec.pack/unpack` | block / sender context | empty, partial, full; oversized, repeated sender, unknown sender, mismatched lengths | 0, 1, 4 and 5 messages; all five receivers' full blocks; all-zero payloads remain present |
| `Observation` | phase | outside 0..2, 0, 1, 2, bool, string, float | -1, 0, 2, 3, True, 0.0, 1.0, 2.0 |

| | success | the 4 values, other text, None, wrong case | "", "MAYBE", "true" |
| | events / findings / messages | tuple of the right element type, list (invalid), wrong element, message of 7 bits, 8 bits, non-bool bits | 7 and 8 bits, four messages |
| `ObservationBuilder` | raw | mapping, not a mapping | None, [], "raw", 5 |
| | success key | TRUE/FALSE/UNKNOWN/IN_PROGRESS as enum or string, missing, unknown | None, "MAYBE" |
| | host entries | with IP, without IP, not a mapping, process without connections or PID, `Files` with and without a name | one event per connection, 12 events in the flood case |
| | step, total_steps | inside the episode, -1, 500, float, string; total of 0, 2, -1, "500" | -1, 0, 499, 500 |
| | raw messages | absent, binary ints, bools, simulator arrays, wrong length, invalid bits | 7 and 8 bits; -1, 0, 1, 2, "0", 1.0, None |
| `ActionCatalog` | labels | empty, no Sleep, two Sleeps, unknown kind, only `[Invalid]` Sleep, valid | [], ["Monitor"], ["Sleep","Sleep"] |
| | action | usable, `[Invalid]`, unknown host, unknown subnet | each of the 9 usable kinds |
| `parse_label` | label | host, targetless, traffic, with `[Invalid]`, malformed | "", "   ", None, 5, "Analyse", "Analyse a b", "Sleep now" |
| `Move` | index, flags | index negative, bool, non-int; replaced and skipped both true | -1, True, 1.5, "4" |
| `Defender` | observation | idle (TRUE/FALSE/UNKNOWN), busy (IN_PROGRESS), other agent; policy returns usable, unusable, not an Action | the policy is asked 0 times when busy and once when idle |
| `AuditEntry` | step | negative, non-negative, bool, non-integer | -1, 0, True, False, 1.5, "0", None |
| | agent / reason | text, empty, whitespace-only, non-string | "", whitespace, None, 5, [] |
| | action / flags | valid Action, non-Action, broken Action; bool and non-bool flags; replaced, skipped, both | requested Analyse versus sent Sleep; skipped requires Sleep; traffic source subnets remain distinct |
| `AuditLog.record` | entry | valid entry, repeated entry, non-entry | empty log, first entry, repeated entry, rejected argument leaves prior entries intact |
| `AuditLog.entries` | snapshot | empty, populated, after another append, concurrent writers/readers | old snapshots stay unchanged; five writers record 50 entries each with no loss and preserve each writer's order |
| `PolicyParser.parse_with_errors` | text | good, syntax errors (1, several, lexer-only), semantic errors (1, several), empty, comment-only, garbage bytes | "", "@@@", "\x00\x01", a rule cut off at end of file, three broken rules on lines 1 to 3 |
| | rule meaning | duplicate name, host action with and without a host-binding condition, subnet action, phase 0, 1, 2 and 3, 7 | phase 2 / 3 |
| | name, text types | str, None, bytes, int | None, 5, b"rule" |
| `PolicyEngine` (expiry) | steps since Analyse finished | before the lifetime, exactly at it, long after | 19 / 20 steps (default), 4 / 5 steps (custom lifetime 5) |
| | analysis_ttl | valid, zero, negative, float, string, None, bool | 0, -1, 1.5, "20", None, True |
| | finished action | Analyse TRUE, Analyse FALSE, Restore | success TRUE vs FALSE |
| `PolicyEngine` (subnets) | flagged hosts | none, one per subnet, two in one subnet, two in each of two subnets | one vs two (the threshold of `>= 2`) |
| | blocked sources | none, one blocked, all blocked | first unblocked source, second source after the first block |
| | defender | one subnet, three subnets | agent 0 style and agent 4 style catalogs |
| `condition_uses_host/subnet` | tree | leaf with and without the placeholder, nested And/Or/Not, depth 0, 1, 2, 10, 200, not a Condition | depth 0 and 200 |
| `AttackPathFinder` | topology | empty, singleton, chain, branching, disconnected, directed cycle, self-link, repeated link; invalid mapping, name, neighbors or undeclared endpoint | 0, 1 and 9 subnets; duplicate links yield one path |
| `AttackPathFinder.find_paths` | endpoints | distinct, equal, unreachable, unknown or invalid | zero-edge path when source equals target; no path gives an empty tuple |
| | blocked routes | absent, one, all exits, reverse direction, duplicates, generator, non-edge; malformed pair or unknown endpoint | 0, 1 and 2 blocks; blocking A to B does not block B to A |
| | graph and blocks | every directed graph without self-links on three nodes, every blocked subset of the six possible directed links, every endpoint pair | 64 graphs x 64 block sets x 9 endpoint pairs = 36,864 oracle comparisons |
| `PolicyValidator` | policy against catalog | all ten example rules on a full catalog, Sleep-only on a minimal catalog; traffic action with no traffic labels, with only an `[Invalid]` label; host action missing from the catalog; subnet or host condition when the catalog has none; several problems at once | full catalog vs host-only vs minimal catalog |
| | action | usable host and traffic actions, outside the catalog, Monitor (not permitted), non-Action, non-catalog | Monitor, an action on another subnet's host |
| | validator in `PolicyEngine` | none given (default is used), a valid one, a stricter one, not a validator | None, "not a validator" |
| | target binding | compatible host/subnet, unrelated host/subnet, bound host with a different action, matching block/allow route, missing or mismatched block route | both source and destination must match for `AllowTraffic` |
| `StepPool` / `EpisodeRunner` | workers | serial, supported parallel counts, above the limit, nonpositive or non-integer | 0, 1, 4, 5 |

## Whitebox tests

- `test_check_rep.py`: corrupts the finder's immutable graph representation (container,
  entry shape, names, duplicate links and undeclared neighbors) and checks that search
  fails with an invariant assertion.
- `test_rep_exposure.py`: mutates the original graph and neighbor lists after construction,
  verifies that blocks and the topology are unchanged by search, and checks that results
  and the finder cannot be mutated. Later searches cannot change earlier results.
- `test_attack_paths_exhaustive.py`: compares recursive search with an independent oracle
  that enumerates permutations. Simultaneous searches on one finder use different block
  sets without sharing search state. Self-links and a nine-subnet chain have separate
  examples in `test_attack_paths.py`.
- `test_check_rep.py`: breaks the representation from inside and checks that every public
  method of `ActionCatalog`, `Observation`, `Action`, `Defender` and `ObservationBuilder`
  fails an assertion.
- `test_rep_exposure.py`: no field holds mutable data; getters return tuples; a list passed
  to a constructor is copied (`ActionCatalog`) or rejected (`Observation`); changing the raw
  dictionary after `build` leaves the Observation unchanged.
- `test_messages.py`: breaks a Message's sender and payload to check invariant assertions
  before encoding. Mutable lists passed into decoding or block operations are copied;
  decoded messages survive later changes to those inputs. Tests also unpack real
  ObservationBuilder results and handle the absent message field at reset. Message and
  MessageCodec are included in contract checks, and Message in immutable-field checks.
- `test_contracts.py`: every public function has Requires, Ensures, Args, Returns and
  Raises where they apply, and every ADT documents its abstraction function, rep invariant
  and exposure.
- `test_audit_log.py`: corrupts entry fields, nested Actions, the lock and private storage
  to check that invariant assertions fire. It also verifies immutable snapshots, equal
  logs for equal recording sequences, and records decisions from the real Defender.
- The contract checks include `AuditEntry` and `AuditLog`; the representation-exposure
  checks include `AuditEntry` alongside the existing immutable value objects.


## Run command and report (FR-23)

| Component | Input | Partitions | Boundary or observable result |
|---|---|---|---|
| `RunReport` | episode and audit snapshot | empty, populated, reordered, incomplete, invalid entries | zero steps; team score; Sleep counted for both replacements and skips; stable defender and action ordering |
| CLI | arguments, policy file, simulator | valid settings, help, missing argument, missing or malformed policy, simulator unavailable | minimum seed 0 and scenario length 3; workers 4 accepted, 0 and 5 rejected; real policy parser and runner used with a fake simulator |

## Policy rules (FR-25): `tests/test_policy_rules.py`

The policy file `policies/defender_rules.sentinel` holds 10 rules. The first matching rule
wins, so rule 1 would hide the others in a whole-file run. Each rule is therefore tested
alone (a policy holding only that rule, taken from the real file) on small observations
shaped like the real CybORG ones. Each rule has a case where it fires and at least one
case where it must not fire, placed just on the other side of its threshold.

| Rule | Fires when | Must not fire when | Boundary values |
|---|---|---|---|
| 1 `decoy_first` | a host has no decoy | every host has one | 0, 1 and 2 finished decoys |
| 2 `analyse_new` | a host alerts and was not analysed | already analysed; no alert | analysed or not |
| 3 `analyse_probe` | one host shows 3 or more different ports | 2 ports; 3 events on one port | 2 and 3 distinct ports |
| 4 `remove_flood` | more than 5 connections on port 22 | exactly 5; 6 on port 80 | 5 and 6 connections |
| 5 `remove_flagged` | host flagged and not removed | not flagged; already removed | removed or not |
| 6 `restore_pid` | flagged host with a PID in its alert | not flagged; alert without PID | PID or no PID |
| 7 `restore_again` | flagged and already removed | not removed yet; after a Restore | remove then restore |
| 8 `block_spread` | 2 or more flagged hosts, phase 0 or 2 | 1 flagged host; phase 1 | 1 and 2 flagged hosts; phases 0, 1, 2 |
| 9 `allow_clear` | subnet blocked, no flagged hosts | nothing blocked; hosts still flagged | blocked or not |
| 10 `rest` | the observation has no alerts | the observation has an alert | with and without events |

Whole-file checks: the file parses with no issues, holds the 10 rules in order, uses every
action name except Monitor, passes the validator for a real catalog, and rule order decides
(an alert on a fresh engine gives `DeployDecoy`, not `Analyse`).
