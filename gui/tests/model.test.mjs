import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { normalise, counts, agentState, kpis, activity, auditRows, filterAudit, subnetOwners, markers, pairWithSleep, AGENTS } from "../js/model.js";

const load = f => normalise(JSON.parse(readFileSync(new URL("../episodes/" + f, import.meta.url))));
const rules = load("rules-seed1234.json"), sleep = load("sleep-seed1234.json");

// format 1 files get replaced/skipped derived from the reason text
const c = counts(rules);
assert.equal(c.replaced, 0);                       // documented: 0 replaced
assert.ok(c.skipped > 400 && c.skipped < 540);     // documented: ~466 skipped per episode
assert.equal(auditRows(rules).length, 499 * 5);
assert.equal(counts(sleep).executed, 0);
assert.equal(sleep.team_total, -6455); assert.equal(rules.team_total, -1479);
assert.equal(rules.frames.at(-1).total, rules.team_total);

// totals per defender add up to the totals
let s = 0; for (const a of AGENTS) s += c.byAgent[a].executed; assert.equal(s, c.executed);
assert.equal(Object.values(c.byType).reduce((x, y) => x + y, 0), c.executed);

// step-limited counts grow monotonically
assert.ok(counts(rules, 10).executed <= counts(rules, 100).executed);
assert.equal(counts(rules, -1).executed, 0);

// agent states
assert.equal(agentState(rules, "blue_agent_0", 0), "ACTIVE");
assert.equal(agentState(rules, "blue_agent_0", rules.frames.length - 1), "COMPLETED");
assert.ok(rules.frames.some((f, t) => agentState(rules, "blue_agent_0", t) === "BUSY"));

// kpis; god-view fields are null when the file has no state
const k = kpis(rules, 50); assert.equal(k.step, 50); assert.equal(k.total, rules.frames[50].total); assert.ok(k.red >= 0);
const noState = normalise({ hosts: [], state_available: false, frames: [{ t: 0, reward: 0, total: 0, blue: [] }] });
assert.equal(kpis(noState, 0).red, null);

// ownership: every defender owns something, no subnet has two owners, contractor has none
const { owner } = subnetOwners(rules); assert.equal(owner.contractor_network, undefined); assert.ok(Object.values(owner).length >= 7);
assert.deepEqual(new Set(Object.values(owner)), new Set(AGENTS));

// audit filtering
const rows = auditRows(rules);
assert.ok(filterAudit(rows, { skipped: true, flag: "skipped" }).every(r => r.skipped));
assert.ok(filterAudit(rows, { agent: "blue_agent_3" }).every(r => r.agent === "blue_agent_3"));
assert.ok(filterAudit(rows, { from: 10, to: 20 }).every(r => r.step >= 10 && r.step <= 20));
assert.ok(filterAudit(rows, { text: "decoy" }).length > 0);
assert.equal(filterAudit(rows, { text: "no-such-thing" }).length, 0);
assert.equal(filterAudit(rows, { flag: "executed" }).length, rows.length - c.skipped - c.replaced);

// activity stream only holds real events at or before the step
assert.ok(activity(rules, 30).every(a => a.step <= 30));
assert.ok(markers(rules).length > 0);

// bad input is rejected, not guessed
assert.throws(() => normalise({}), /not a Sentinel episode/);
assert.throws(() => normalise(null));

// paired comparison needs the same seed AND length
const list = [{ policy: "sleep", seed: 1234, steps: 500, file: "s.json" }];
assert.ok(pairWithSleep(list, { seed: 1234, steps: 500 }));
assert.equal(pairWithSleep(list, { seed: 1234, steps: 100 }), null);
assert.equal(pairWithSleep(list, { seed: 7, steps: 500 }), null);
import { ACTION_COLOR } from "../js/model.js";
assert.equal(new Set(Object.values(ACTION_COLOR)).size, Object.keys(ACTION_COLOR).length, "every action needs its own colour");
assert.notEqual(ACTION_COLOR.REMOVE, 0xF0501A); assert.notEqual(ACTION_COLOR.REMOVE, 0xFF7A45); // not the defender-tower orange
console.log("model tests passed");
