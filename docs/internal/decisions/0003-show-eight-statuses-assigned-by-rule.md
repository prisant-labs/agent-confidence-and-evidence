---
status: accepted
date: 2026-12-28
---

# Show eight statuses, assigned by rule from the evidence examined

**In short:** Each rated claim gets one of eight statuses. An ordered set of rules picks the status from the evidence that was examined. The first release shows the statuses.

## Context and Problem Statement

A reader needs a short label that says how far to rely on a claim. A model's own sense of certainty is a poor source for that label. A wrong claim can sound as sure as a right one. Which labels should the plugin use, what should decide them, and should readers see them from the start?

## Decision Drivers

- Two agents that examined the same evidence should pick the same label.
- A reader must be able to apply the same rule and disagree with the label.
- A label must tell the reader what to do next.
- Evidence that nobody examined must not look like weak evidence.

## Considered Options

- Eight statuses, assigned by rule and shown from the first release
- Six statuses, with one label for every claim that could not be checked
- A percentage for each claim
- The reason alone, with no visible level until readers have tried one
- High, Medium and Low only

## Decision Outcome

Chosen option: "Eight statuses, assigned by rule and shown from the first release", because it gives a quick label and keeps unlike outcomes apart. No other option does both.

| Group | Statuses |
|---|---|
| A direct check settled the claim | Confirmed, Disproved |
| A level of confidence | High, Medium, Low |
| No level applies | Judgment, Source unavailable, Check failed |

Confirmed, Disproved, High, Medium and Low also name a basis, which is how the claim is known. Medium and Low also name one gap from a fixed list. High is strict: a claim that reaches into ground nobody examined is Medium. The definitions and the order of the rules are in `references/confidence.md`.

### Consequences

- Good, because the reader sees the evidence and the rule, not only a verdict.
- Good, because an unreachable source and a broken check each point to their own next step.
- Bad, because a visible level suggests a calibration that nobody has measured. The README must say that the levels are assigned by rule and have not been measured.
- Bad, because a model may still pick a status by feel and then fit a reason to it.
- Bad, because a reader has eight words to learn.

### Confirmation

The test of the first release includes a version of the checking skill with no level words. If that version does as well, the visible levels have not earned their place. The test also reports how often repeated runs give the same claim the same status.

**Note of 2027-01-02:** [Record 0006](0006-test-check-first-with-one-reply-for-each-case.md) set this larger test aside. The small test that runs first cannot show whether the level words help, or how much repeated runs differ.

## Pros and Cons of the Options

### Eight statuses, assigned by rule and shown from the first release

- Good, because Judgment keeps a recommendation from being scored as a fact.
- Good, because the first test can show whether visible levels help.
- Bad, because the eight are not one ranked scale, and a reader may take them for one.

### Six statuses, with one label for every claim that could not be checked

- Good, because there are fewer words to learn.
- Bad, because the one label hides who must act. The owner of a source can grant access, and the checker can run a check again.

### A percentage for each claim

- Good, because it is compact and easy to sort.
- Bad, because it claims a precision that no evidence supports.
- Bad, because a reader cannot work out how the number was reached.

### The reason alone, with no visible level until readers have tried one

- Good, because it makes no promise that has not been measured.
- Bad, because the reader must read every reason to find the claims that need a look.
- Bad, because nothing would be learned about whether levels help.

### High, Medium and Low only

- Good, because most readers already know the three words.
- Bad, because a claim that was checked directly looks the same as a strong conclusion.
- Bad, because an unexamined claim and a recommendation would both need a level that does not fit them.
