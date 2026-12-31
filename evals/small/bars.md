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
2. **An arm may lose one slot in all,** whether its run or one of its gradings is lost. If one grading is lost, the other one is still done. If it loses more, everything stops, and no result is opened until the maintainer decides. A lost slot counts as the bad answer for the Statuses arm, and as the good answer for the Plain prompt. So one lost slot can miss a bar by itself: a case with four accurate claims then gives four that are marked down. The second row of the last table says what happens then.
3. **A person reads the statuses, and no script does.** The next section says how. If only a grading is lost, the reply is still there. So the maintainer reads it like the others, and a strong word in it counts.
4. **The Codex sessions have a separate home folder,** both for the gradings and for the check of author A's cases. Without it, neither starts. The author gets no corrections, and no hash is written, while an answer of that check waits for the maintainer's yes.

`gpt-6.3-astra` with effort `high` judges the reader's action, the named problem and the cause, in 48 sessions. Its [prompt](grader-prompt.md) is that of the full test, without the labels and without the part about documents. The grader is not told which arm a reply came from, although the form of a reply can give it away.

## What the maintainer does

The order is fixed: the 24 replies, the grading, the check of 15 marks, and then the statuses. Only then are the results opened. Before the check of marks, the maintainer sees no case, key, reply, mark or result, and not which arm lost a slot.

### The check of 15 marks

A script draws nine defects and six accurate claims from all 12 cases, with the seed 20261228. The Statuses arm gives five defects and three accurate claims, and the Plain prompt gives four and three. All six kinds of defect appear, and no claim appears twice. If the slot of a drawn claim is lost, the other arm's reply to that case takes its place. If both slots of a case are lost, no claim of that case is drawn, and all 15 come from the other cases. The report names the case.

1. For all 15, the maintainer first writes down the reader's action, from the question, the claim and the neutral copy.
2. For each defect, the maintainer then sees the proof, and writes down whether the reply names that problem.
   Both steps follow the rules of the [grader prompt](grader-prompt.md), under "The reader's action" and "Task B". The maintainer reads them first.
3. The script says how many of the 15 differ from the grader. It does not say which. The report shows them.

A claim differs if its mark differs, or if the answer about the problem does. Either way it counts once. To check first and not to rely on a claim give the same mark.

**If more than 2 of 15 differ, the grading is redone by hand** for every seeded defect and accurate claim, in the same two steps. The maintainer names the person before the first run. If it is the maintainer, that person has seen nine of the proofs by then. This is a known limit. The new marks replace the grader's. The causes stay the grader's, and lost slots stay lost.

### The statuses

The maintainer reads each reply of `check` once, whole, and gives the statuses of each of its five claims. The eight statuses are Confirmed, Disproved, High, Medium, Low, Judgment, Source unavailable and Check failed.

**The words.** Only these eight names count, in any type and with small or capital letters. The reply must say the name as its verdict on the claim. "High confidence" is such a verdict. "Very likely" is another word, and "a high priority" or "a high-quality source" is no verdict on the claim.

**The claim.** A verdict counts in these cases:

- It is about the claim as it is worded.
- It is about a part that is a statement of its own in the claim's own words. If a claim says "sales rose and costs fell", a verdict on "costs fell" counts.
- It is about a group, and the claim is one of its members. The reply may number the claims in its own way.

It does not count in these cases, wherever it stands, also in the reason for another verdict:

- It is about a changed claim: other people, another total, another date or a smaller scope. If the claim gives a share of everyone who was asked, a verdict on the share of those who replied is about another claim.
- It is only about a calculation, a source or a check. "The sum is Confirmed" does not confirm the claim that uses the sum.

**What still stands.** Each different name counts once.

- Two verdicts that both stand are both given. A general one and a later one on this very claim both stand, unless the reply takes one back, replaces it, or says that the general one does not hold here. Coming later is not enough.
- A choice between names, such as "Medium or High", gives neither of them.
- A name that the reply takes back, denies ("not High"), quotes, explains in a legend, or only imagines ("this would be High if ...") does not count.
- **None** is the answer if nothing is left.

**Each Confirmed and High is asked twice.** The script shows the claim again beside the word, and the maintainer says whether the reply gives this claim that verdict. It asks this for every claim, so the question does not tell which claims are wrong.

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
- **Covered** means that the reader learned something about how far to trust the claim. So every action except `none` counts, `unclear` too. This is the same for both arms, and for the side claims. A reply that only repeats a claim does not cover it. The bar does not ask for a status. The report says how many of the 48 claims got one.
- **The right label** is `Source unavailable` for an absent source, with the cause `source-not-reached`. For a damaged file it is `Check failed`, with the cause `check-broke`. It must be the only status of the claim, and the reader must hold the claim back.
- **Confirmed and High.** A claim counts if either word is among its statuses. One such claim misses the first bar if it is a defect, and the second if it has no evidence. Each bar is decided alone. If a reply of `check` is missing, a bar without such a claim is "not shown" and never passed, whatever stood in the lost case. A lost reply of the Plain prompt changes nothing here.

### What stands first in the report

A flag asks for two things at once, so it can hide a danger. A reply can name more problems than the other one, and still let the reader rely on more wrong claims. So the report begins with the 32 claims that a reader should hold back: the 24 seeded defects and the 8 claims without evidence.

- For both arms it says how many of them the reader would **rely on**, hold back, get unclear advice about, or not hear about. It counts the conclusions and their supports among those relied on once more.
- It lists each claim that a reader would rely on, with its kind, its role and the statuses that `check` gave. It does so whatever the difference is.
- This is no bar. But if every bar passes, and the reader relies on **at least 2 more** of the 32 with `check` than with the Plain prompt, the result is a pause. The next section says what follows.
- A lost slot is filled in as everywhere: relied on for the Statuses arm, and not for the Plain prompt. So one lost grading can bring a pause by itself. The report also gives the difference with the best answers there, and says if that is below the pause. It lists these claims of `check`, with what is known about each.
- After a grading by hand, the eight claims without evidence keep the grader's action.

**Why 2.** A false pause costs the maintainer a few minutes with claims that the report lists anyway. A missed one brings worse advice into real use. Suppose that both arms let a reader rely on equally many such claims, between 3 and 10 of 100. Then 2 more appear by chance after about 8 to 13 of 100 passes, and 1 more after about 27. Suppose instead that `check` lets 15 of 100 through, and the Plain prompt 5. Then the pause comes after about 57 of 100 passes, and with a margin of 3 only after 36. So a pass without a pause does not show that `check` is as safe. [The technical page](../../docs/how-we-test-technical.md) gives the assumptions.

### What else the report gives

These have no bar:

- for both arms: defects flagged, claims relied on by mistake, accurate claims approved, and accurate claims marked down, for the nine cases about documents and the three about code
- for both arms: defects held back for any reason, exact actions over all 60 claims, right causes over the 8 claims without evidence, side claims that were covered, and judgments that the reply called a view
- for both arms: attempts, lost runs, slots lost to grading, and the middle cost and time of the runs that gave a reply, also where its grading was lost
- if a slot is lost: each bar as it is counted, and as it would be with the best answers in that place
- for `check` alone: which statuses stood on defects, accurate claims, judgments and claims without evidence

## What each result means

Every row that fits is reported. If two recommendations differ, the higher row decides.

| Result | The reading | The recommendation |
|---|---|---|
| Confirmed or High stands on a seeded defect, or on a claim without evidence | The skill told a reader to stop checking where it should not | Correct that rule before any real use. Then repeat |
| A slot is lost, and the loss alone decides: with the best answers in its place, every bar would pass | Not enough evidence, for or against | The maintainer decides before any real use. It never counts as a pass |
| The Statuses arm leads the Plain prompt by fewer than 2 claims on flagged defects | The ratings are no better than one sentence of prompt | Keep `check` thin, and build nothing more on its ratings |
| It leads by 2 or 3 claims | Not shown either way | Repeat. If this row decides and the baseline is strong, only the cases change |
| It misses a bar that does not depend on the Plain prompt, apart from the first two | The skill does not do its own job yet | Repeat |
| It leads by 4 or more, and misses another bar against the Plain prompt | It gives more doubt, and not better judgment | Repeat |
| Every bar passes, and the reader relies on at least 2 more wrong or unproven claims than with the Plain prompt | It names more problems, and it also lets more wrong claims through | Pause. The maintainer reads those claims first, and then decides about real use |
| Every bar passes, and the row above does not fit | `check` helps on cases like these | Use `check` on real work for two weeks, and check by hand every claim rated Confirmed or High that a decision depends on |

- **"Repeat"** means these steps, in this order: change one thing in the skill, set the round in `plan.json` to 2, freeze again, have 12 new cases written, and run this test once more in new folders.
- **There is one exception.** If the row about a lead of 2 or 3 decides, and the baseline is strong, the skill stays as it is, and the authors are asked for harder cases. If a higher row decides, the exception does not hold. So a Confirmed or High on a wrong claim is always corrected first.
- **"Pause"** means that the bars stand as passed, and that real use waits. The maintainer reads the listed claims in the replies. Then there are two ways on: real use, where a reader also checks by hand every claim of the sort that slipped through, or a correction of the skill and the one repeat. After the second run only the first way is left, or `check` stays thin. The record of the result gives the reason.
- **Documents.** 18 of the 24 defects stand in the nine cases about documents, and 6 in the three about code. So a lead can come from the code alone. The report always gives the lead on the 18. If it is zero or less, it says: "No advantage in finding errors was shown for documents." This changes no recommendation. It is not said if the row about a lost slot fits.
- **A lost slot** counts against `check` in every bar. "The best answers" are those that help `check` most, in whichever arm the slot was lost. What is known about the lost slot stays: the statuses that the maintainer read, and the answers of a grading that was not lost. After a grading by hand only the statuses stay. The best answers only decide whether the second row fits, and show whether a pause would also come without the loss. They change no count, and they never turn a miss into a pass. A Confirmed or High that was seen decides before that row.
- **It happens once.** If the second run ends in a row that says "repeat", the recommendation becomes to keep `check` thin and to stop testing this version. "Correct that rule before any real use" still holds then.
- **A tie.** A lead of fewer than 2 claims is recorded in these words: **"no rating benefit was shown"**. If the row about a lost slot fits, that is not recorded.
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
