# Open items and messages to send

## Still open after this branch

| Item | Who | What to do |
|---|---|---|
| OI-15: what to hand in for Assignment 2 | Instructor | Send message 1. |
| Armaghan's "19 rules" | Armaghan | Send message 2. Main holds one rules file with 10 rules. Keep one canonical policy file. |
| `revert-24-feature/audit-log` branch | Ahmed, Armaghan | Send message 3. Main still has the audit log; do not merge a revert by accident. |
| Assignment 2 report (Word) | Armaghan | Open `Assign2_corrected.docx`; check that the grammar and policy text boxes are not cut off; check reference [4] against the Wiley page. |
| Graphical interface (FR-27) | Team | Built and merged into main. Update SRS and UML to v0.7 (`docs/v0.7-changes.md`). |
| Presentation date and format | Instructor | Ask in message 1. |

Done: graphical interface (merged), Phase 3 report (`docs/phase3-report.md`), SRS and UML v0.6 (`docs/Sentinel_SRS_v0.6.pdf`, `docs/Sentinel_UML_v0.6.pdf`); messaging
checked on the real simulator (seeds 1234, 1, 2: talking = silent, 2495 messages each).

## Message 1: instructor

> Dear Dr. Sidra Sultana, thank you for confirming that rule-based agents are acceptable for our
> SE314 project (Sentinel). One more question: what exactly should we submit for the project and
> for Assignment 2 (for example the repository link, the policy file, a written report, a demo),
> and is there a marking sheet we should follow? We are adding the graphical interface you asked
> for; could you also confirm the date and length of the presentation? Regards, Muhammad Hamza Khalid

## Message 2: Armaghan

> Armaghan, you mentioned 19 rules in the DSL folder. On main I only find
> `policies/defender_rules.sentinel` with 10 rules (35 tests), and the 19 matches the number of
> parser tests. Is there another rules file on a branch you have not pushed? If so please push it
> to a branch and tell me the file path. Also please check the grammar and policy text boxes in
> Assign2_corrected.docx in Word (they looked cut off in my render) and confirm reference [4]
> (AI Magazine, vol. 46, no. 3, e70021) on the Wiley page.

## Message 3: team chat

> Someone opened a branch `revert-24-feature/audit-log` (a revert of the audit-log PR). Main
> still has the audit log and our tests depend on it. Who opened it, and can we close that PR
> without merging?
