# Evaluation results

All numbers come from `Evaluator` (src/sentinel/report/evaluation.py) running the real CC4
simulator through our own runner. Scenario: EnterpriseScenarioGenerator with red agent
FiniteStateRedAgent, green agent EnterpriseGreenAgent, 500 steps (499 played). Rewards are
penalties, so a higher (less negative) total is better. The team total counts the shared
reward once, not five times.

## Sleep baseline versus the 10 rules (10 seeds)

Seeds: 1234, 1, 2, 3, 4, 5, 6, 7, 8, 9

| policy | mean | std dev | best | worst | gain over sleep | wins |
|---|---|---|---|---|---|---|
| sleep | -6074.4 | 1185.5 | -4126 | -8417 | - | - |
| rules | -1105.7 | 374.6 | -453 | -1596 | +4968.7 | 10/10 |

Team total per seed:

| seed | 1234 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| sleep | -6455 | -8417 | -5866 | -6111 | -6402 | -4691 | -5388 | -4126 | -6776 | -6512 |
| rules | -1479 | -804 | -1596 | -1244 | -833 | -1369 | -726 | -1300 | -1253 | -453 |

Average actions sent per episode, over all five defenders:

- sleep: SLEEP 2495.0
- rules: ANALYSE 177.2, DEPLOY_DECOY 103.4, REMOVE 31.4, RESTORE 30.8, SLEEP 2152.2

Replaced actions (an unusable action swapped for Sleep): 0 in every episode.
Skipped decisions (defender still busy with Remove or Restore): about 466 per episode.

Reading the result: the rules beat doing nothing on every seed. Even the worst rules
episode (-1596) scores better than the best Sleep episode (-4126). The rules are also steadier
(std dev 374.6 against 1185.5).

## Check: rules 8 and 9 (block_spread, allow_clear)

`BlockTraffic` and `AllowTraffic` are never sent. The rules are shadowed: any flagged host
already triggers rule 5 (remove_flagged) or rule 7 (restore_again), which return an action
first, so rule 8 is never reached, and rule 9 only matters after a block.

We tested making them reachable (seeds 1234, 1, 2, 3, rules only):

| variant | mean | std dev | BLOCK_TRAFFIC per episode |
|---|---|---|---|
| current file | -1280.8 | 349.9 | 0 |
| A: block/allow before remove_flagged | -1602.5 | 585.8 | 33.0 |
| B: block/allow as the first two rules | -1620.2 | 519.2 | 69.8 |
| C: B with threshold 3 flagged hosts | -1280.8 | 349.9 | 0 |

Blocking traffic made the score worse by about 320 to 340 points, so we kept the policy file
unchanged. The two rules stay as a safety net that does not currently fire. This is a small
sample (4 seeds) and a first look, not a full tuning study.

## How to reproduce

    cd Sentinel
    <path to cage-challenge-4>\venv\Scripts\python.exe scripts\run_evaluation.py

(The CybORG virtual environment is needed because the script runs the real simulator.)

Runs are repeatable: the same seed gives the same episode and the same score.