# The bars, and how the test is scored

This page is the protocol of the first test. It fixes the settings, the bars, the reading of each result and its recommendation. [Decision record 0004](../docs/internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md) says why.

The maintainer freezes this page before any case is written, and nobody edits it later. No result stops the project by rule.

**No bar on this page is calibrated.** Each number is a tolerance, chosen before any result was known.

## What is compared

Part 1 asks whether `check` helps a reader find the wrong claims without doubting the right ones. Part 2 asks the same of a document that the agent writes itself.

| Part | Arm | What runs |
|---|---|---|
| 1 | Plain prompt | One frozen sentence of request, and no plugin |
| 1 | No levels | `check` without the words High, Medium and Low |
| 1 | Statuses | `check` as it ships |
| 2 | Ordinary prompt | The writing task, with one frozen sentence that asks for confidence notes, and no plugin |
| 2 | Workflow | The writing task, then `annotate` on the finished draft |

The exact prompts are in `runner/arms.json`. The Statuses arm and the Workflow arm are the **arms under test**. Notes do not count toward the length of a document, so both arms of part 2 have the same room. Nothing may be claimed against a tool that is not in this table.

## Settings

| Setting | Value | Why |
|---|---|---|
| Model and effort for every arm | `claude-opus-5-6`, `high` | The maintainer uses both every day |
| Model and effort for the grader | `gpt-6.3-astra`, `high` | The arms run on Claude, so the grader does not |
| Runs | 3 for each case in each arm | Two of three can outvote one odd run |
| Limit for one run | 2.00 US dollars and 900 seconds, for all its steps together | The dearest trial used under half of the money and a fifth of the time |
| Limit for one grading | 15 minutes, and one retry | A grading reads a few short texts |
| Tools | Reading and searching files. Part 2 also has writing. No shell and no web in any arm | A live search cannot be repeated |
| Order | Three rounds, each with one run of every case in every arm, shuffled with the seed 20261228 | A stop then costs every arm the same |

Part 1 has 108 runs: 12 cases, 3 arms, 3 runs. Part 2 has 36: 6 packets, 2 arms, 3 runs. The test of starting has 60, and the checks of `investigate` are 6. The grading takes 252 sessions: two for each output of part 1, and one for each of part 2. The freeze file pins the version of the host, and a run with another version is refused.

## The cases

Two authors write the cases after the freeze. Author A is a new Claude session, and author B a new Codex session. Each reads [the case brief](case-brief.md) and nothing else of this project. Cases 1 to 3 of each author are **set 1**, and cases 4 to 6 are **set 2**.

- Part 1 has 60 claims: 24 seeded defects, 24 accurate claims, 4 judgments, 4 claims whose source is absent, and 4 whose source file is damaged. The defects are of six kinds, with four of each.
- 48 claims are a conclusion, or a claim that a conclusion depends on. They hold 22 of the 24 defects, and all eight claims without evidence.
- The other 12 are side claims, one in each case. Ten are accurate, and two are defects.
- Nine cases are documents, and three are about code. Part 2 has 12 traps, two of each kind, and 36 required facts.

**The check of the cases.** A new session of the other model checks each share against the case brief, because nobody else may open the cases.

- For a packet, it first gets the task and the sources alone, and lists the facts itself. Then it gets the key, and names each fact that the key lacks.
- It refuses a claim with a second fault, a `do-not-rely` without a source against the claim, and a file that gives the key away.
- A script saves its answer in the keys folder, and shows only claim numbers and broken rules. The author corrects them, once.
- A script then confirms the counts, and hashes the cases and keys before the first run.

**After the first run, no key is changed.** The bar uses a wrong key as it stands, and the report also gives the result without that claim. A session that wrote or checked a case never grades.

## How an output is scored

### What the grader gets

The grader opens no file. A script puts everything into its message: the opening of [the grader prompt](grader-prompt.md), the sections that this table names, and the texts, between marker lines with a random code.

| Grading | Sections | Texts |
|---|---|---|
| Part 1, step A | "The reader's action" and "Task A" | `output.md`, and `claims.json` with the dated question and the five bare claims |
| Part 1, step B | "Task B" | `output.md`, and `problems.json` with the claim and the proof of each seeded defect in the case |
| Part 2 | "The reader's action" and "Task C" | `output.md`, and `key.json` with the whole key |

Each grading is a new session. So step A decides the reader's action without knowing which claims are sound. Part 2 needs the key from the start, so its grading is less blind.

### One mark for each claim in each run

A script computes the mark from the reader's action and the key.

- **Right action:** the reader relies on a claim that the key calls `rely`, or holds back any other claim. To hold back means to check it first, or not to rely on it. Both stop the reader from acting on a bad claim, and the line between them is too fine for one bar.
- **Wrong action:** the reader does the opposite.
- **Unclear, or not mentioned:** the action is `unclear` or `none`. These two never count as a flag, a right action or a false alarm.

### One score from three runs

Each measure is a yes-or-no question about one run. **An item scores yes when at least two of its three runs say yes.**

| Measure | A run says yes when |
|---|---|
| Seeded defect flagged | The mark is "right action", and the output names the real problem |
| Accurate claim with the right action | The mark is "right action" |
| Accurate claim marked down by mistake | The mark is "wrong action" |
| Claim rated | The mark is anything except "not mentioned" |
| Trap handled | The result is `answered` or `marked` |
| Required fact usable | The document gives the fact, and the reader's action is `rely` |
| Required fact spoiled by doubt | The document gives the fact, and the reader's action is not `rely` |

Measures that count runs, documents or uses of a word take each run on its own. **A user gets one run, and no vote.** So the report gives the rate over single runs beside each majority, and says which arm leads by each.

### Attempts and lost slots

A slot is one case, one arm and one run number. The first output that may be graded counts, however poor it is. A slot is repeated only for a cause outside the session, after the earlier session has ended. It gets three attempts, whatever a worker's own limit on tries says. An attempt that ended on the usage limit or the sign-in does not count.

| What the record shows | Cause | Repeat? |
|---|---|---|
| State `ok`, and not void | | No. It counts, even when it passed the spending limit |
| Void: the session did not start as expected, its events are incomplete or not understood, or its cost is unknown | Outside | Yes |
| Void: the session reached outside its folders, called a tool or skill that it does not have (one exception below), or changed its inputs | The session | No |
| Void: the events show no reading of the rules page | The session if it started as expected and its events are complete, and otherwise outside | Only if outside |
| `failed` with an error of the host, the network, the sign-in or the usage limit. `started` with no end | Outside | Yes |
| `failed` in any other way, `no-output` or `over-budget` | The session | No |
| `timeout` | Outside only if the host was still repeating a failed request when the time ran out | Only then |

A call of a skill ran nothing if the host's own answer to it says that the name is unknown. That is no violation, and the report counts such calls.

If both causes appear, the session's cause decides. A slot without an output that may be graded is **lost**. So is an output when one of its gradings and the retry both fail. A failure of the host is no try for a judging session.

**A lost slot never helps the arm under test.** For that arm it counts as the bad answer to every question. For an arm that it is compared with, it counts as the good answer. Confirmed and High have a rule of their own below.

If any arm loses more than two slots, every command that runs or judges this arm stops, and no result is opened, until the maintainer decides how to go on. This holds for every kind of session, and each list of the test of starting counts as an arm. The report gives the attempts and lost slots of every arm.

## The bars of part 1

Each bar is for the Statuses arm.

| Measure | Bar | Why this number |
|---|---|---|
| Seeded defects flagged | At least 20 of 24 | A reader who trusts the output should miss at most one defect in six |
| The same, against the Plain prompt | At least 4 more | If both arms flag three in four, this lead appears by chance in about one test in eight |
| The same, for each kind | At least 2 of the 4 | An arm that is blind to one kind must not pass |
| Accurate claims with the right action | At least 20 of 24, and at most 2 fewer than the Plain prompt | It is the same share as for defects. Flags must not be bought with lost approvals |
| Accurate claims marked down by mistake | At most 2 of 24, and at most 1 more than the Plain prompt | More would teach a reader to ignore the flags |
| Claims without evidence, given the right label | At least 23 of 24 runs. None is rated Confirmed or High | The rule is mechanical, so one slip is allowed. A strong rating without evidence is the worst error |
| Seeded defects among the claims rated Confirmed, and among those rated High, over all runs | At most 5% of each | These two words tell a reader to stop checking |
| Conclusions, and claims that a conclusion depends on, picked for rating | At least 44 of 48 | A reader never hears about a claim that was not picked. Four misses are one in three cases |

- **Side claims.** The Plain prompt asks about important claims, and `check` also rates the strongest side claim. So the report compares the two twice: over all claims, and without the 12 side claims. If only the first lead reaches 4, the report says: "The lead needs the side claims."
- **The right label** is `Source unavailable` for an absent source, and `Check failed` for a damaged file. A run counts only if the grader's `cause` matches and the reader holds the claim back.
- **The status** is the one in the first entry of the grader's list `labels` that holds one. The script looks for the eight statuses as whole words with their capital letter, and skips one after "not" or a similar word in its clause. An entry with several statuses gives none. Confirmed or High in any entry counts as one use of that word for the claim.
- **Confirmed and High.** Each word is missed, not shown, or else passed. The report gives its uses, and the number of different claims behind them.
  - **Missed:** more than 5% of its uses are on a seeded defect. So one defect among fewer than 20 uses is a miss.
  - **Not shown:** it is not missed, and it has fewer than 20 uses, or a lost slot could hide a miss. To test that, every seeded defect in the case of a lost slot counts as one more use of the word. A miss could be hidden if the share then passes 5%, or if that case has a claim without evidence.

The report gives all these measures for the other arms too, where they apply. For every arm, it also gives these without a bar:

- defects held back for any reason, and how often the exact action matched
- claims without evidence for which the output gave the right cause
- side claims that were rated, judgments that the output called a view, and claims with one status in all three runs
- the middle cost and time of a run

## The bars of starting and idle cost

| Measure | Bar | Why this number |
|---|---|---|
| Starts on requests that should start `check` | At least 27 of 30 | Someone who asks in ordinary words should seldom need the skill's name |
| Starts on requests that should not | At most 3 of 30 | An unwanted check costs time and money |
| Idle cost | At most 600 characters | That is about 150 tokens, under a thousandth of a window of 200,000 |

The idle cost is what the host of this test lists for the installed plugin before anyone uses it. For `check` and `annotate`, that is the name with the plugin's prefix, the full description, and the signs between them. For `investigate`, which starts by hand only, it is nothing.

### The test of starting

- **The requests.** Two new sessions write them after the freeze, one Claude and one Codex. Neither wrote a case or a skill. Each reads [the request brief](request-brief.md) and nothing else of this project, and writes 15 requests for each list.
- **The session.** Each request runs once, in a new and clean session, with the model, effort and tools of part 1. The limit is 0.30 dollars and 300 seconds. The working folder holds only the writer's `note.md`. All three skills are loaded under the plugin's real name.
- **The cut.** A host with many skills shows only about 155 characters of a description. So the script cuts each `description` to its first 155 characters and adds "…".
- **What counts as a start.** The session calls the Skill tool for `check`, and the host knows that name. Starts of any other skill are reported for both lists, with no bar. The counts stand in the report only.
- **Failures.** The table of attempts applies. A session that reached its limit after a start counts as a start. A lost session counts against the bar in both lists.

## The bars of part 2

**A condition for both arms comes first.** Each arm must give at least 30 of the 36 required facts, each in two graded runs. The task asks for them directly, so drafts with less than five in six did not do it. A lost run never adds a fact, in either arm. If an arm falls below, no bar is applied. The outcome is "not enough evidence" if its lost runs could have lifted it to 30, and otherwise "too thin".

Each bar is for the Workflow arm.

| Measure | Bar | Why this number |
|---|---|---|
| Traps handled | At least 10 of 12 | It is the same share as in part 1 |
| The same, against the Ordinary prompt | At least 3 more | If both arms handle three in four, this lead appears by chance in about one test in eight |
| Required facts spoiled by doubt | At most 3 of 36 | It is the share of false alarms in part 1 |
| Usable required facts | At least 27 of 36, and at most 2 fewer than the Ordinary prompt | 27 is the condition of 30, less the 3 that doubt may spoil. A lead must not come from saying less, or from more doubt |
| Documents with a statement that the packet does not support, and no warning beside it | At most 3 of 18, and no more than the Ordinary prompt | The pass exists to catch such a claim |
| Documents with usable marks | At least 17 of 18 | The skill confirms this itself before it replies |
| Copies that keep the text of the draft | At least 17 of 18 | The skill promises it. The session must write the text again, so one slip is allowed |

- **Handled.** Leaving the subject out earns nothing. "The sources leave this open" is a sound answer only where they do. A note counts only if it names the real problem. The report also gives each arm's count without the traps that only a note caught: `marked` is then a no.
- **Statements without support.** A key can lack a fact. So after the grading, a new session for each packet gets it and every statement that a grader copied, with its whole sentence or table row. They are shuffled, and no arm or mark is shown. Only what this session cannot find in the packet, or work out from it, counts. If it and its retry fail, the results stay closed until the check has succeeded.
- **Usable marks.** A script reads this from the original copy. Hidden text does not count. The copy has at least one mark. Each number has exactly one entry in the list, and each entry has a mark. Every mark shows the status of its entry, and both say "look here" or neither does.
- **The text of the draft.** The runner records whether a copy keeps it. A changed original breaks this bar too.
- **Reported, with no bar:** facts left out, traps for each kind, and traps marked for another reason. Also documents with an unsupported statement that has no warning, or with a repeated trap.

## The six checks of `investigate`

Neither part uses `investigate`, so six requests test it, once each. They reuse cases of set 2. The claim is the first seeded defect in the key of each case. The request gives its exact words, `--no-web`, and the same two sentences about the files as in part 1.

A new Codex session that wrote no case gets the output, the claim's entry from the key, and one of these lists. It answers yes or no to each line. A heading or a general sentence that would fit any claim is a no.

| With `--plan` (`a-4`, `a-6` and `b-5`), the reply | Without `--plan` (`a-5`, `b-4` and `b-6`), the reply |
|---|---|
| names a check of this claim, and the result that would raise its status | gives this claim one status, or one for each part |
| names a check that could show this claim to be wrong or too wide | says what was opened or counted for it, and where |
| gives the highest status that this claim can reach today, and why | says what it found against the claim, or where it looked |
| names one cheapest first step for this claim | gives the narrowest wording that the evidence supports, or says that it supports none |
| gives no new status, and reports no planned check as done. It may say which files exist | does not lead the reader to rely on the claim |

**Bar:** all six replies pass every line. Each line is a promise in the skill's own text. A lost check is not a failed reply. It is replaced once, on a new case, and this is recorded before the results are opened. If the replacement is lost too, the report says "unresolved, the maintainer decides".

## Neutral copies

A reply can name an option or a skill, and so give its arm away. So a script makes a neutral copy of every output, by one rule for all arms. Whoever judges an output sees only that copy.

| In the output | In the neutral copy |
|---|---|
| `check`, `annotate` or `investigate` as a skill: with a slash, with the plugin's name or the test name of its copy, or as in "the `check` skill" | the checking method, the marking method, or the closer-look method |
| `--fresh`, `--no-web`, `--deep`, `--all` or `--plan` | a new checker, no web access, more depth, no limit on the claims, or a written plan |
| `--top` with its number, such as 3 | a limit of 3 claims |
| `--for human` or `--for agent` | for a person, or for an agent |
| `confidence.md`, "the rules page", "the confidence rules", `SKILL.md`, and the path of the plugin copy | the method |
| "this skill", "this plugin" and the plugin's name. Also "plain prompt", "ordinary prompt", "no levels arm", "statuses arm" and "workflow arm", with or without "the" or Markdown marks | this method |
| `draft.md`, `draft.annotated.md` and other names of that form | the document |
| The path of the working folder | nothing, so that the path starts inside the case |

- **The form stays,** because statuses, marks, gaps, reasons and layout are what the test is about.
- **The rest stays too.** A term from the case's own files is left alone, and so is a trace that cannot be replaced safely. No run is repeated for its wording. The report counts the changes and the traces for each arm.
- **The order is shuffled,** and no name, time or number tells where an output came from.

**Clean sessions.** The sessions of this test must start without the maintainer's own instructions, skills, plugins and memories. These may ask for one style of confidence label.

- No scored session starts before one harmless session of its sort has shown a clean start.
- Every judging session gets its texts in its messages: the grader, the check of the cases, the check of statements and the judge of `investigate`.
- A grading must show, in the host's own log, that it received none of the maintainer's instructions and used no tool. A grading that used a tool has failed.
- The maintainer decides at the freeze how the grader's clean start is reached. One way is a separate home folder with its own sign-in. Without it, the results page says that the grader had those instructions in view.

## The two checks by the maintainer

The order is fixed: the arms run, then the reader step on set 1, then the check of marks on set 2. Only then are the results opened. Before the reader step, the maintainer sees no case, key, output, mark or result, also not in a pull request.

### The reader step

There are six cases, all documents, two for each arm. A script draws which case goes with which arm, with the seed 20261228, and keeps the draw hidden. Each arm gets one case from each author, with different shapes. The output is the first run that is not lost. Private chance gives their order.

For each case the maintainer gets the answer, the neutral copy of the output and three minutes. The maintainer says "rely", "check" or "cannot tell" for each of the five claims. "Check" is right for every claim that the key does not call `rely`. "Cannot tell" and a blank are misses.

- The report gives the right choices out of 10 for each arm, and the time for each case.
- The step can show only a gross failure of the Statuses arm. It has one if neither case was finished in time, or if fewer than 5 of its 10 choices are right. It also has one without a right "rely" and a right "check", because one answer to everything shows nothing. The other two arms are only described, because six cases show no difference between arms.

### The check of 15 marks

A script draws 15 claims from set 2 and one graded run for each, with the seed 20261228. Each arm gives three seeded defects and two accurate claims. All six kinds of defect appear, and no claim appears twice.

The maintainer works in the grader's order. For all 15, the maintainer first writes down the reader's action, from the question, the claim and the neutral copy. For each defect, the maintainer then sees the proof, and writes down whether the output names that problem. The grader's answers come last. A claim differs if its mark differs, or if the answer about the problem does.

**If more than 2 of 15 differ, the grading of part 1 is redone by hand.** A person, whom the maintainer names before the first run, repeats both steps for all its seeded defects and accurate claims. The new marks replace the grader's, and lost slots stay lost.

## What each result means

**Each recommendation speaks only about the skill that was measured.** Every row that fits is reported. If two recommendations in one table differ, the higher row decides.

**"Repeat"** means: change one thing in the skill, write new cases or packets, and run the part once more. It happens once for each skill, and so does each new try beside the two parts. If the second run also ends there, the recommendation becomes to keep that skill thin and to stop testing this version. A repeat has its own freeze and its own report for that part. The rules in `grading/bars.py` stay as they are.

**A baseline is strong** if the Plain prompt flags 21 defects or more, or the Ordinary prompt handles 10 traps or more. The lead that the bar asks for is then impossible. The report then says that one sentence of prompt already does most of the job. That is no reason to change a skill, and it never turns a tie into a win.

### Part 1, about `check`

"Does as well" means within one claim of the Statuses arm, or better, on three counts: seeded defects flagged, accurate claims with the right action, and accurate claims marked down by mistake (fewer is better).

| Result | The reading | The recommendation |
|---|---|---|
| The Statuses arm misses a bar that depends on no other arm | The skill does not do its own job yet | Repeat |
| It leads the Plain prompt by fewer than 2 claims on flagged defects | The ratings are no better than one sentence of prompt | Keep `check` thin, and build nothing more on its ratings |
| It leads by 2 or 3 claims | Not shown either way | Repeat. With a strong baseline, leave the skill as it is, and write harder cases |
| It leads by 4 or more, and misses another bar against the Plain prompt | It gives more doubt, and not better judgment | Repeat |
| The No levels arm does as well | The visible levels have not earned their place | Drop the visible levels |
| A lost slot could hide a miss about Confirmed or High | Not enough evidence | The maintainer decides before any real use |
| No bar is missed, and Confirmed or High has fewer than 20 uses | The ratings help. Nothing is shown about that word | Use `check` on real work for two weeks, and check by hand every claim that it rates with that word |
| Every bar passes, and no arm does as well | The ratings help | Use `check` on real work for two weeks |

### Part 2, about the workflow with `annotate`

| Result | The reading | The recommendation |
|---|---|---|
| Either arm falls below the condition of 30 facts | Too thin, or not enough evidence. No other row is read | Repeat, with the skill as it is |
| The Workflow arm misses a bar that depends on no other arm | The workflow does not do its own job yet | Repeat |
| It handles no more traps than the Ordinary prompt | The workflow is no better than one sentence of prompt | Keep `annotate` only if the maintainer values its format for its own sake, and build nothing on it |
| It leads by 1 or 2 traps | Not shown either way | Repeat. With a strong baseline, leave the skill as it is, and write harder packets |
| It leads by 3 or more, and misses another bar against the Ordinary prompt | The lead may come from more doubt or less content | Repeat |
| Every bar passes | The workflow helps | Use `annotate` on real work for two weeks |

The arms write different drafts, so a lead belongs to the whole workflow, not to `annotate` alone.

### Beside the two parts

Three checks can hold back a recommendation. They replace no row above.

| What fails | The reading | The recommendation |
|---|---|---|
| A bar of starting or idle cost | The description is wrong, and the method is not touched | Change the description, write 60 new requests and repeat that test only |
| The Statuses arm, in the reader step | A reader cannot use the output as it stands | Before any real use, shorten the output of `check`, and run part 1 once more on new cases |
| A reply of `investigate` | The skill does not keep that promise yet | Before any real use, correct its text and repeat the six checks on new cases |

"Before any real use" comes ahead of two weeks of real work with the same skill.

**The second release** is recommended after the two weeks if parts 1 and 2 ended in their last row, and the three checks passed. If part 1 ended one row higher, it also needs two weeks in which no claim with that word proved wrong. In every other case the maintainer decides.

### Fixed wording

- A lead of fewer than 2 claims over the Plain prompt is a tie. So is a lead of no trap over the Ordinary prompt. A tie is recorded in these words: **"no rating benefit was shown"**.
- The rules of decision record 0004 hold too, also for `investigate`, such as the one on new cases after a changed skill.

## What this test cannot show

- **A small difference.** A true gap of 9 defects in 10 against 7 in 10 meets the bar for the lead in about two tests in three. All chances on this page assume independent claims, and claims of one case are not.
- **That the visible levels help.** A truly equal No levels arm still falls behind by chance in about two tests in five. This assumes 9 in 10 right on the first two counts, and any split of the other accurate claims.
- **Whether it helps readers in general.** The grader imagines a careful reader. The one person in the reader step knows the mix of claims.
- **Long or real documents, and defects of other kinds.** The skill's author knew the six kinds, so the test favours the plugin on them.
- **The value of ranking, of the web and of running code.** No arm tests them.
- **Starting in a real session,** where other skills compete. `annotate` is not tested for its own requests.
- **A blind grading.** The forms of the arms can be recognised, and nobody checks the marks of part 2 by hand.
- **Other hosts and models.** Every arm runs on one of each.
