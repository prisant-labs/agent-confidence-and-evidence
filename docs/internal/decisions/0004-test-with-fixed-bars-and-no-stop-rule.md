---
status: accepted
date: 2026-12-28
---

# Test with fixed bars and fixed readings, and no rule that stops the project

**In short:** The bars, the reading of each result and the recommendation that follows are fixed before the first test run. No result stops the project by rule. The maintainer decides when the result is in.

## Context and Problem Statement

The plugin must show that it helps more than a plain prompt that asks for confidence and reasons. A small test can be read to fit a hope, unless its meaning is fixed in advance. A small test can also be wrong, so an automatic stop could end useful work by accident. How should the result of the test be tied to what happens next?

## Decision Drivers

- The meaning of a result must not change after the result is known.
- The test is small, so a narrow difference is a hint and not a proof.
- The bars are tolerances that nobody has calibrated.
- A later reader must be able to tell a passed test from an overruled one.

## Considered Options

- Fixed bars and fixed readings, and the maintainer decides
- Fixed bars, and a rule that stops the project when one is missed
- No bars, and the maintainer judges the outputs
- A larger study with independent readers before any release

## Decision Outcome

Chosen option: "Fixed bars and fixed readings, and the maintainer decides", because it keeps the result honest. It also denies a small test the power to end the project.

Three things are fixed before the first run, and nobody edits them afterwards:

- the bar for each measure
- the reading of each result
- the recommendation that goes with each reading

These rules apply to every run:

- A tie with the plain prompt is recorded in these words: "no rating benefit was shown".
- A failed accuracy test is never renamed a passed convenience test.
- Failed results are kept.
- If a skill changes after a run, the next run uses new cases. A changed description alone needs only new requests for the test of starting, because every other test starts a skill by its name.

### Consequences

- Good, because a missed bar is reported as a missed bar, whatever happens next.
- Good, because the maintainer can weigh things that the test does not measure.
- Bad, because nothing forces the project to stop when the plugin shows no benefit.
- Bad, because the bars may prove too strict or too loose, and they cannot be changed for that run.

### Confirmation

The bars and readings are committed before any test case is written. After the test, a decision record states the result, the fixed recommendation and the decision. If the decision goes against the recommendation, the record gives the reason.

## Pros and Cons of the Options

### Fixed bars and fixed readings, and the maintainer decides

- Good, because the decision and the measurement stay separate, and both are written down.
- Bad, because it relies on the maintainer to record an overruling honestly.

### Fixed bars, and a rule that stops the project when one is missed

- Good, because nobody can argue with the result.
- Bad, because one uncalibrated number could end the project by chance.
- Bad, because it gives a reason to set the bars low.

### No bars, and the maintainer judges the outputs

- Good, because it needs the least preparation.
- Bad, because a person who hopes for a result can find it in almost any output.

### A larger study with independent readers before any release

- Good, because it could show whether the plugin helps people other than the maintainer.
- Bad, because recruiting enough readers is out of reach for one maintainer before a first release.

This option remains the right one before any public claim that the plugin helps readers in general.
