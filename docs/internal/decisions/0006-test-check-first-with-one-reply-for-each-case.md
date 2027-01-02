---
status: accepted
date: 2026-12-29
---

# Test `check` first, with one reply for each case

**In short:** The first test compares `check` with the plain prompt on 12 cases, once each. The full test of all three skills is set aside, and its scripts stay in the repository.

## Context and Problem Statement

The full test needs 150 replies, 60 short sessions and 252 gradings. Its scripts and pages came to about 12,000 lines, for a plugin of about 500. A review of the newest changes still found 11 faults in the scripts that read labels and documents. None of them touches the two main measures: wrong claims flagged, and sound claims approved. A narrow result of the full test would also change little, because the reader would go on checking every important claim. What is the smallest test that can still change the next step?

## Decision Drivers

- The result should be able to change what is built next.
- Fewer rules in scripts mean fewer faults that nobody sees.
- A user gets one reply, and no vote of three.
- The meaning of a result is fixed before any case exists, as [record 0004](0004-test-with-fixed-bars-and-no-stop-rule.md) asks.

## Considered Options

- One reply for each case from `check` and from the plain prompt, with statuses read by a person
- The full test as it stands
- The full test, with a second model session that rereads the doubtful labels
- No test, and two weeks of real use

## Decision Outcome

Chosen option: "One reply for each case from `check` and from the plain prompt, with statuses read by a person", because it answers the main question with the parts that a review found sound.

- [The page of the small test](../../../evals/small/bars.md) holds the bars and readings. Record 0004 still holds.
- A model still judges what a reader would do next, and the maintainer checks 15 of its marks.
- The maintainer reads the status of each claim in the 12 replies of `check`. No script reads one. The page fixes which statuses count, and the script asks once more about each Confirmed and High.
- If a lost slot alone explains a missed bar, the maintainer decides. It does not force a repeat, and it is never a pass. This was added on 2026-12-30, before the freeze.
- If both slots of a case are lost, the 15 marks come from the other cases. Before, the check of the marks stopped there. This was changed on 2026-12-30, after the first freeze and before any case existed. The files were then frozen again.
- The report begins with the wrong or unproven claims that a reader would rely on. If every bar passes, but `check` lets at least 2 more of them through than the plain prompt, the maintainer reads them before any real use. The bars alone would hide this, because a flag asks for the named problem too. The report also gives documents and code apart. Both were added on 2026-12-30, before the freeze, and no bar changed.

### Consequences

- Good, because the test needs 24 replies and 48 gradings.
- Good, because the scripts with the known faults are not used for any bar.
- Bad, because `annotate`, `investigate` and the automatic start stay untested. A setting that marks every document depends on the first and the last.
- Bad, because one unlucky reply counts for more. If each run of both arms finds 3 defects in 4, a lead of 4 appears by chance in about 12% of tests. With a vote of three such runs, it appears in about 8%.
- Bad, because a `check` that is really better can still miss a bar. The page gives the chances.
- Bad, because the maintainer made the plugin and also reads its statuses.
- Bad, because the timed step is gone in which the maintainer uses six replies as a reader. So no person shows whether a reply is quick to use.

### Confirmation

A self-test compares the page of the small test with its script. After the test, a decision record states the result, the fixed recommendation and the decision.

## Pros and Cons of the Options

### One reply for each case from `check` and from the plain prompt, with statuses read by a person

- Good, because it measures what one user sees once.
- Bad, because it does not show how much a reply varies.

### The full test as it stands

- Good, because it covers all three skills, and it can say whether the level words help.
- Bad, because its label and document scripts have known faults, and each round of fixes has shown new ones.

### The full test, with a second model session that rereads the doubtful labels

- Good, because it could catch forms that a script does not know.
- Bad, because the same model reads the same text again, so it can repeat the same mistake.

### No test, and two weeks of real use

- Good, because it uses real documents.
- Bad, because nobody would see what the skill missed, and a quiet week proves nothing.
