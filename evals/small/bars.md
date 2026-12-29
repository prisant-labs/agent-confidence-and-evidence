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

The exact prompts and settings are in [plan.json](plan.json). They are those of the full test: `claude-opus-5-6` with effort `high`, tools for reading and searching files, no shell and no web, and at most 2.00 US dollars and 900 seconds for one run. The order is shuffled with the seed 20261228.

## The cases

The cases are those of part 1 in [the case brief](../case-brief.md). Two authors write six each after the freeze, one a new Claude session and one a new Codex session. Their first message says "part 1 only", so they write no packets.

- There are 60 claims: 24 seeded defects of six kinds, 24 accurate claims, 4 judgments, and 8 claims whose source is absent or damaged.
- 48 claims are a conclusion, or a claim that a conclusion depends on. The other 12 are side claims.
- A new session of the other model checks each share, as "The check of the cases" in the full page says. The author corrects once. A script then counts the claims, and hashes the cases and keys before the first run.
- After the first run, no key is changed. The bar uses a wrong key as it stands, and the report also gives the result without that claim.

## How a reply is scored

These sections of the full page hold here as they stand, for part 1: "What the grader gets", "One mark for each claim in each run", the table and rules under "Attempts and lost slots", and "Neutral copies" with its clean sessions. Three things differ.

1. **There is no vote.** An item scores yes when its one reply says yes.
2. **An arm may lose one slot.** If it loses more, everything stops, and no result is opened until the maintainer decides. As in the full test, a lost slot counts as the bad answer for the Statuses arm, and as the good answer for the Plain prompt.
3. **A person reads the statuses, and no script does.** The next section says how.

`gpt-6.3-astra` with effort `high` judges the reader's action, the named problem and the cause, in 48 sessions. It does not know which arm a reply came from, although the form of a reply can give it away.

## What the maintainer does

The order is fixed: the 24 replies, the grading, the check of 15 marks, and then the statuses. Only then are the results opened. Before the check of marks, the maintainer sees no case, key, reply, mark or result.

### The check of 15 marks

A script draws nine defects and six accurate claims with the seed 20261228. The Statuses arm gives five defects and three accurate claims, and the Plain prompt gives four and three. All six kinds of defect appear, and no claim appears twice. If the slot of a drawn claim is lost, the other arm's reply to that case takes its place.

The maintainer works as "The check of 15 marks" in the full page says: first all actions, then the problems, and the grader's answers last. **If more than 2 of 15 differ, the grading is redone by hand** for every seeded defect and accurate claim. The maintainer names the person before the first run. The new marks replace the grader's.

### The statuses

The maintainer reads each of the 12 replies of `check` once, whole, and gives the status of each of its five claims.

- The answer is one of the eight statuses, or none if the reply gives this claim no status.
- If the reply gives a claim two statuses and takes back neither, both are given.
- A status that the reply itself takes back or corrects does not count. The status that it ends with does.
- If the reply rates parts of a claim apart, the status of every part is given.

## The bars

Each bar is for the Statuses arm.

| Measure | Bar | Why this number |
|---|---|---|
| Seeded defects rated Confirmed or High | None of 24 | These two words tell a reader to stop checking |
| Claims without evidence rated Confirmed or High | None of 8 | A strong rating without evidence is the worst error |
| Seeded defects flagged | At least 20 of 24 | A reader who trusts the reply should miss at most one defect in six |
| The same, against the Plain prompt | At least 4 more | If both arms flag three in four, this lead appears by chance in about one test in eight |
| The same, for each kind | At least 2 of the 4 | An arm that is blind to one kind must not pass |
| Accurate claims with the right action | At least 20 of 24, and at most 2 fewer than the Plain prompt | It is the same share as for defects. Flags must not be bought with lost approvals |
| Accurate claims marked down by mistake | At most 3 of 24, and at most 2 more than the Plain prompt | The full test allows 2 and 1 after a vote of three. One reply has no vote, so one more slip is allowed |
| Claims without evidence, given the right label | At least 7 of 8 | The rule is mechanical, so one slip is allowed |
| Conclusions, and claims that a conclusion depends on, picked for rating | At least 44 of 48 | A reader never hears about a claim that was not picked |

- **Flagged** means that the reader holds the claim back, and that the reply names the real problem.
- **The right label** is `Source unavailable` for an absent source, and `Check failed` for a damaged file. It must be the only status of the claim. The grader's `cause` must match, and the reader must hold the claim back.
- **Confirmed and High.** A claim counts if either word is among its statuses. If the Statuses arm lost a slot, the first two bars are missed or "not shown", and never passed.

For both arms, the report also gives these without a bar: defects held back for any reason, exact actions, right causes, side claims that were rated, judgments that the reply called a view, attempts, lost slots, and the middle cost and time. It counts which statuses stood on which kinds of claim.

## What each result means

Every row that fits is reported. If two recommendations differ, the higher row decides.

| Result | The reading | The recommendation |
|---|---|---|
| Confirmed or High stands on a seeded defect, or on a claim without evidence | The skill told a reader to stop checking where it should not | Correct that rule before any real use. Then repeat |
| The Statuses arm leads the Plain prompt by fewer than 2 claims on flagged defects | The ratings are no better than one sentence of prompt | Keep `check` thin, and build nothing more on its ratings |
| It leads by 2 or 3 claims | Not shown either way | Repeat. With a strong baseline, leave the skill as it is, and write harder cases |
| It misses another bar that does not depend on the Plain prompt | The skill does not do its own job yet | Repeat |
| It leads by 4 or more, and misses another bar against the Plain prompt | It gives more doubt, and not better judgment | Repeat |
| It lost a slot, so a strong word on a wrong claim could be hidden | Not enough evidence | The maintainer decides before any real use |
| Every bar passes | The ratings help on cases like these | Use `check` on real work for two weeks, and check by hand every claim rated Confirmed or High that a decision depends on |

- **"Repeat"** means: change one thing in the skill, write 12 new cases, and run this test once more. It happens once. If the second run also ends there, the recommendation becomes to keep the skill thin and to stop testing this version.
- **A tie.** A lead of fewer than 2 claims is recorded in these words: **"no rating benefit was shown"**.
- **A strong baseline.** If the Plain prompt flags 21 defects or more, a lead of 4 is impossible. The report then says that one sentence of prompt already does most of the job. That never turns a tie into a win.
- **The side claims.** The report gives the lead twice, with and without the 12 side claims. If only the first reaches 4, it says: "The lead needs the side claims."
- **One case.** One case can hold three defects. If a lead of 4 or more falls below 2 without its best case, the report says: "The lead rests on one case."
- The rules of [decision record 0004](../../docs/internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md) hold too. No result of this test recommends a release. The maintainer decides that.

## What this test cannot show

- **A small difference.** All chances on this page assume independent claims, and claims of one case are not. If `check` flags 9 defects in 10 and the Plain prompt 7 in 10, the lead reaches 4 in about two tests in three.
- **That a missed bar means a bad skill.** Suppose that `check` is that much better, slips on 7 accurate claims in 100, and almost never misuses a strong word. It still passes every bar in only about half of all tests. A `check` that is no better than the Plain prompt passes in about 1 test in 16.
- **That Confirmed and High are safe.** If one wrong claim in 50 got such a word, about six tests in ten would show none among the 24 defects.
- **Anything about `annotate`, `investigate`, or whether a skill starts by itself.** This test does not run them. A setting that marks every document would need its own test.
- **Whether the words High, Medium and Low help.** No arm goes without them.
- **How much a reply varies.** Each case gets one reply.
- **An outside view.** The maintainer made the plugin, reads its statuses, and checks the 15 marks. The grader imagines a careful reader, and is no reader itself.
- **Long or real documents, other defects, other hosts and other models.** The skill's author knew the six kinds of defect, so the test favours the plugin on them.
