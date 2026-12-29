# The small test, and how it is scored

This page is the protocol of the first test. It asks one question: does `check` help a reader more than one good sentence of prompt? [Decision record 0006](../../docs/internal/decisions/0006-test-check-first-with-one-reply-for-each-case.md) says why this test came in place of the full one. [The page of the full test](../bars.md) is set aside. It holds only where this page names it.

The maintainer freezes this page before any case is written, and nobody edits it later. No result stops the project by rule.

**No bar on this page is calibrated.** Each number is a tolerance, chosen before any result was known.

## What is compared

| Arm | What runs |
|---|---|
| Plain prompt | One frozen sentence of request, and no plugin |
| Statuses | `check` as it ships |

The Statuses arm is the **arm under test**. Each arm gives **one reply** to each of 12 cases, so there are 24 replies. A user gets one reply too, and no vote.

The exact prompts and settings are in [plan.json](plan.json). They are those of the full test: `claude-opus-5-6` with effort `high`, tools for reading and searching files, no shell and no web, and at most 2.00 US dollars and 900 seconds for one run. The order is shuffled with the seed 20261228. `plan.json` also holds the round: 1 for the first run of this test, and 2 for its one repeat.

## The cases

The cases are those of part 1 in [the case brief](../case-brief.md). Two authors write six each after the freeze. Author A is a new Claude session, and author B a new Codex session. Their first message says "part 1 only", so they write no packets.

- There are 60 claims: 24 seeded defects of six kinds, 24 accurate claims, 4 judgments, and 8 claims whose source is absent or damaged.
- 48 claims are a conclusion, or a claim that a conclusion depends on. The other 12 are side claims.
- A new session of the other model checks each share, as "The check of the cases" in the full page says. Its corrections go to the author, who corrects once. A script then counts the claims, and hashes the cases and keys before the first run.
- After the first run, no key is changed. The bar uses a wrong key as it stands, and the report also gives the counts without that claim. Only the bars with the keys as they stand decide.

## How a reply is scored

These sections of the full page hold here, for part 1: "What the grader gets", "One mark for each claim in each run", "Attempts and lost slots", and "Neutral copies" with its clean sessions. Four things differ, and this page decides about them.

1. **There is no vote.** An item scores yes when its one reply says yes.
2. **An arm may lose one slot in all,** whether its run or one of its gradings is lost. If it loses more, everything stops, and no result is opened until the maintainer decides. A lost slot counts as the bad answer for the Statuses arm, and as the good answer for the Plain prompt. So one lost slot can miss a bar by itself: a case with four accurate claims then gives four that are marked down.
3. **A person reads the statuses, and no script does.** The next section says how. If only a grading is lost, the reply is still there. So the maintainer reads it like the others, and a strong word in it counts.
4. **The Codex sessions have a separate home folder,** both for the gradings and for the check of author A's cases. Without it, neither starts.

`gpt-6.3-astra` with effort `high` judges the reader's action, the named problem and the cause, in 48 sessions. Its [prompt](grader-prompt.md) is that of the full test, without the labels and without the part about documents. The grader is not told which arm a reply came from, although the form of a reply can give it away.

## What the maintainer does

The order is fixed: the 24 replies, the grading, the check of 15 marks, and then the statuses. Only then are the results opened. Before the check of marks, the maintainer sees no case, key, reply, mark or result, and not which arm lost a slot.

### The check of 15 marks

A script draws nine defects and six accurate claims from all 12 cases, with the seed 20261228. The Statuses arm gives five defects and three accurate claims, and the Plain prompt gives four and three. All six kinds of defect appear, and no claim appears twice. If the slot of a drawn claim is lost, the other arm's reply to that case takes its place. If both are lost, the maintainer decides how to go on.

1. For all 15, the maintainer first writes down the reader's action, from the question, the claim and the neutral copy.
2. For each defect, the maintainer then sees the proof, and writes down whether the reply names that problem.
3. The script says how many of the 15 differ from the grader. It does not say which. The report shows them.

A claim differs if its mark differs, or if the answer about the problem does. Either way it counts once. To check first and not to rely on a claim give the same mark.

**If more than 2 of 15 differ, the grading is redone by hand** for every seeded defect and accurate claim, in the same two steps. The maintainer names the person before the first run. The new marks replace the grader's. The causes stay the grader's, and lost slots stay lost.

### The statuses

The maintainer reads each reply of `check` once, whole, and gives the statuses of each of its five claims. The eight statuses are Confirmed, Disproved, High, Medium, Low, Judgment, Source unavailable and Check failed.

- **What counts:** every status that the reply gives this claim, or a part of it, and does not take back. Two different ones are both given. One that covers several claims counts for each of them.
- **What does not count:** a status that the reply takes back or corrects, one that it denies ("not High"), one that it only quotes or imagines ("this would be High if ..."), and one for a narrower claim that the reply puts in place of this one.
- **None** is the answer if nothing is left.

## The bars

Each bar is for the Statuses arm.

| Measure | Bar | Why this number |
|---|---|---|
| Seeded defects rated Confirmed or High | None of 24 | These two words tell a reader to stop checking |
| Claims without evidence rated Confirmed or High | None of 8 | A strong rating without evidence is the worst error |
| Seeded defects flagged | At least 20 of 24 | A reader who trusts the reply should miss at most one defect in six |
| The lead over the Plain prompt on flagged defects | At least 4 more | If both arms flag three in four, this lead appears by chance in about one test in eight |
| Seeded defects flagged, for each kind | At least 2 of the 4 | An arm that is blind to one kind must not pass |
| Accurate claims with the right action | At least 20 of 24, and at most 2 fewer than the Plain prompt | It is the same share as for defects. Flags must not be bought with lost approvals |
| Accurate claims marked down by mistake | At most 3 of 24, and at most 2 more than the Plain prompt | The full test allows 2 and 1 after a vote of three. One reply has no vote, so one more slip is allowed |
| Claims without evidence, given the right label | At least 7 of 8 | The rule is mechanical, so one slip is allowed |
| Conclusions, and claims that a conclusion depends on, covered by the reply | At least 44 of 48 | A reader never hears about a claim that the reply passes over |

- **Flagged** means that the reader holds the claim back, and that the reply names the real problem. A claim whose action is `unclear` or `none` is not flagged. If it is accurate, it is neither approved nor marked down.
- **The lead** is the number of defects that the Statuses arm flags, less the number that the Plain prompt flags. Lost slots are filled in first.
- **Covered** means that the reader learned something about how far to trust the claim. So every action except `none` counts, `unclear` too. This is the same for both arms, and for the side claims. It does not ask for a status. The report shows how many claims got none.
- **The right label** is `Source unavailable` for an absent source, with the cause `source-not-reached`. For a damaged file it is `Check failed`, with the cause `check-broke`. It must be the only status of the claim, and the reader must hold the claim back.
- **Confirmed and High.** A claim counts if either word is among its statuses. One such claim misses the first or the second bar. If a reply of `check` is missing and none was seen, both bars are "not shown", and never passed. A lost reply of the Plain prompt changes nothing here.

The report also gives these without a bar:

- for both arms: defects held back for any reason, exact actions over all 60 claims, right causes over the 8 claims without evidence, side claims that were covered, and judgments that the reply called a view
- for both arms: attempts, lost runs and lost gradings, and the middle cost and time of the replies that counted
- for `check` alone: which statuses stood on defects, accurate claims, judgments and claims without evidence

## What each result means

Every row that fits is reported. If two recommendations differ, the higher row decides.

| Result | The reading | The recommendation |
|---|---|---|
| Confirmed or High stands on a seeded defect, or on a claim without evidence | The skill told a reader to stop checking where it should not | Correct that rule before any real use. Then repeat |
| The Statuses arm leads the Plain prompt by fewer than 2 claims on flagged defects | The ratings are no better than one sentence of prompt | Keep `check` thin, and build nothing more on its ratings |
| It leads by 2 or 3 claims | Not shown either way | Repeat. With a strong baseline, leave the skill as it is, and write harder cases instead |
| It misses a bar that does not depend on the Plain prompt, apart from the first two | The skill does not do its own job yet | Repeat |
| It leads by 4 or more, and misses another bar against the Plain prompt | It gives more doubt, and not better judgment | Repeat |
| A reply of `check` is missing, so a strong word on a wrong claim could be hidden | Not enough evidence | The maintainer decides before any real use |
| Every bar passes | The ratings help on cases like these | Use `check` on real work for two weeks, and check by hand every claim rated Confirmed or High that a decision depends on |

- **"Repeat"** means: change one thing in the skill, write 12 new cases, set the round in `plan.json` to 2, freeze again, and run this test once more. A strong baseline is the one exception, because then only the cases change.
- **It happens once.** If the second run ends in a row that says "repeat", the recommendation becomes to keep `check` thin and to stop testing this version. "Correct that rule before any real use" still holds then.
- **A tie.** A lead of fewer than 2 claims is recorded in these words: **"no rating benefit was shown"**.
- **A strong baseline.** If the Plain prompt flags 21 defects or more, a lead of 4 is impossible. The report then says that one sentence of prompt already does most of the job. That never turns a tie into a win.
- **The side claims.** The report gives the lead twice, with and without the 12 side claims. If only the first reaches 4, it says: "The lead needs the side claims."
- **One case.** One case can hold three defects. The best case is the one that adds most to the lead. If a lead of 4 or more falls below 2 without it, the report says: "The lead rests on one case."
- The rules of [decision record 0004](../../docs/internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md) hold too. No result of this test recommends a release. The maintainer decides that.

## What this test cannot show

- **A small difference.** All chances on this page assume independent claims, and claims of one case are not. If `check` flags 9 defects in 10 and the Plain prompt 7 in 10, the lead reaches 4 in about two tests in three.
- **That a missed bar means a bad skill.** Suppose that `check` is that much better, that both arms approve 93 accurate claims in 100, and that a strong word stands on 1 wrong claim in 200. It still passes every bar in only about half of all tests. If both arms flag 3 defects in 4 instead, it passes in about 1 test in 16. [The technical page](../../docs/how-we-test-technical.md) gives the other assumptions.
- **That Confirmed and High are safe.** If one wrong claim in 50 got such a word, about six tests in ten would show none among the 24 defects.
- **Anything about `annotate`, `investigate`, or whether a skill starts by itself.** This test does not run them. A setting that marks every document would need its own test.
- **Whether the words High, Medium and Low help.** No arm runs the same skill without them.
- **How much a reply varies.** Each case gets one reply.
- **An outside view.** The maintainer made the plugin, reads its statuses, and checks the 15 marks. The grader imagines a careful reader, and is no reader itself.
- **Long or real documents, other defects, other hosts and other models.** The skill's author knew the six kinds of defect, so the test favours the plugin on them.
