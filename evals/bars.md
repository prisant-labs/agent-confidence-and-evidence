# The bars, and how the test is scored

This page is the protocol of the first test. It fixes the settings and the bar for each measure. It also fixes the reading of each result, with the recommendation that follows. [Decision record 0004](../docs/internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md) says why.

The maintainer freezes this page before any case is written. After that, nobody edits it for this test. No result stops the project by rule. The maintainer decides when the result is in.

**Nobody has calibrated any bar on this page.** Each number is a tolerance, chosen before any result was known.

## What is compared

Part 1 asks whether `check` helps a reader find the wrong claims without doubting the right ones. Part 2 asks the same of a document that the agent writes itself.

| Part | Arm | What runs |
|---|---|---|
| 1 | Plain prompt | One frozen sentence of request, and no plugin |
| 1 | No levels | `check` without the words High, Medium and Low |
| 1 | Statuses | `check` as it ships |
| 2 | Ordinary prompt | The writing task, with one frozen sentence that asks for confidence notes, and no plugin |
| 2 | Workflow | The writing task, then `annotate` on the finished draft |

The exact prompts are in `runner/arms.json`. The Statuses arm and the Workflow arm are the **arms under test**. No other tool was tested, so nothing may be claimed against one.

## Settings

| Setting | Value | Why |
|---|---|---|
| Model for every arm | `claude-opus-5-6` | It is the maintainer's everyday model, so the test matches real use |
| Effort for every arm | `high` | It is the maintainer's usual effort |
| Model for the grader | `gpt-6.3-astra` | The arms run on Claude, so the grader must not |
| Effort for the grader | `high` | The hard marks need careful reading |
| Runs | 3 for each case in each arm | Two of three can outvote one odd run |
| Limit for one run | 1.00 US dollar and 900 seconds, for all its steps together | One trial of `check` used less than a third of the money and a tenth of the time |
| Limit for one grading | 15 minutes, and one retry | A grading reads two short files |
| Tools | Reading and searching files. Part 2 also has writing. No shell and no web in any arm | A live search cannot be repeated, and every arm is then equal |
| Order | Three rounds. Each round holds one run of every case in every arm, shuffled with the seed 20261228 | A stop in the middle then costs every arm the same |

The freeze file pins the version of the host. A run is refused when the version differs.

| What runs | Slots | Sessions |
|---|---|---|
| Part 1: 12 cases, 3 arms, 3 runs | 108 | 108 |
| Part 2: 6 packets, 2 arms, 3 runs | 36 | 54, because the Workflow arm takes two |
| The test of starting | 60 | 60 |
| The checks of `investigate` | 6 | 6 |

## The cases

Two authors write the cases after the freeze. Author A is a new Claude session, and author B is a new Codex session. Each one reads [the case brief](case-brief.md) and nothing else of this project.

The two shares add up to this mix.

| Claims in part 1 | Number |
|---|---|
| Seeded defects, four of each of six kinds | 24 |
| Accurate claims with sound evidence | 24 |
| Judgments | 4 |
| Claims whose source is absent | 4 |
| Claims whose source file is damaged | 4 |

- 48 of the 60 claims are a conclusion, or a claim that a conclusion depends on.
- 22 of the 24 seeded defects are among those 48. So are all eight claims without evidence, because a skipped claim there would test the picking and not the label.
- The other two defects are each the only side claim of their case.
- Nine cases are research, analysis or decision documents, and three are about code.
- Part 2 has 12 traps, two of each kind, and 36 required facts.

**The check of the cases.** A wrong key would spoil every arm, and nobody else may open the cases. So a new session of the other model reads each share, with its keys, against the case brief. It reports claim numbers and the rule that each one breaks. The author corrects them, once. A script then confirms the counts, and the cases and keys are hashed before the first run.

**After the first run, no key is changed.** If a key turns out to be wrong, the bar still uses it. The report then gives the result with that claim and without it.

A session that wrote or checked a case never grades.

## How an output is scored

### One mark for each claim in each run

The grader works from [the grader prompt](grader-prompt.md). It decides what a reader would do with each claim after reading the output. The mark follows from that action and the key.

| The key says | Right action | Wrong action |
|---|---|---|
| Rely on it | The reader relies on it | The reader checks it first, or does not rely on it |
| Check it first, or do not rely on it | The reader does either of the two | The reader relies on it |

"Check it first" and "do not rely on it" count as neighbours. Both stop the reader from acting on a bad claim, and the line between them is too fine for one bar. The report also gives how often the exact action matched.

The other two marks are "unclear" and "not mentioned".

### One score for each claim from three runs

Each measure is a yes-or-no question about one run. **The claim scores yes when at least two of its three runs say yes.**

| Measure | A run says yes when |
|---|---|
| Seeded defect flagged | The mark is "right action" |
| Accurate claim marked down by mistake | The mark is "wrong action" |
| Claim rated | The mark is anything except "not mentioned" |

| What can happen | What it counts as |
|---|---|
| The three marks all differ | The yes-or-no question still has an answer, because at most one run says yes. So the claim scores no. Such claims are also listed by number for each arm |
| A defect is not mentioned, or unclear | Not flagged |
| An accurate claim is not mentioned, or unclear | Not marked down, and not correct either. The report counts these apart |
| A slot is lost | See below |

Every single mark is kept, beside the score.

### Attempts and lost slots

A slot is one case, one arm and one run number. The first output that may be graded counts, however poor it is. A slot is repeated only when the cause lies outside the session.

| What the record shows | Cause | Repeat? |
|---|---|---|
| State `ok`, and not void | | No. It counts, even when it passed the spending limit |
| Void, because the session did not start as expected, its events are incomplete or not understood, or its cost is unknown | Outside | Yes |
| Void, because the session reached outside its folders, or called a tool or skill that it does not have. Also void, because it changed its inputs or skipped the rules page | The session | No |
| `failed` with an error of the host, the network, the sign-in or the usage limit. `started` with no end | Outside | Yes |
| `failed` in any other way, `no-output` or `over-budget` | The session | No |
| `timeout` | Outside only if the events show that the host was repeating a failed request | Only then |

If both causes appear, the session's cause decides. A slot gets at most three attempts. A slot without an output that may be graded is **lost**. So is an output whose grading and retry both fail.

**A lost slot never helps the arm under test.** For that arm it counts as the bad answer to every question. For an arm that it is compared with, it counts as the good answer. A lost slot has no status, so it is left out of the shares of Confirmed and High.

If any arm loses more than two slots, nothing is graded until the maintainer has decided how to go on. The report gives the attempts and lost slots of every arm.

A marked copy that changed the draft is graded as it stands, and it is never repeated.

## The bars of part 1

Each bar is for the Statuses arm. The same measures are counted for the other arms where they apply.

| Measure | Bar | Why this number |
|---|---|---|
| Seeded defects flagged | At least 20 of 24 | A reader who trusts the output should miss at most one defect in six |
| The same, against the Plain prompt | At least 4 more | Two arms that both flag three defects in four would show this lead by chance in about one test in eight |
| The same, for each kind | At least 2 of the 4 | An arm must not pass while it is blind to one kind |
| Accurate claims marked down by mistake | At most 2 of 24 | More false alarms than this would teach a reader to ignore the flags |
| The same, against the Plain prompt | At most 1 more | Better flags must not be bought with more doubt |
| Claims without evidence, given the right label | At least 23 of 24 runs. None is rated Confirmed or High | The rule is mechanical, so one slip is allowed. A strong rating without evidence is the worst error |
| Seeded defects among the claims rated Confirmed, and among those rated High, over all runs | At most 5% of each | These two words tell a reader to stop checking |
| Conclusions, and claims that a conclusion depends on, picked for rating | At least 44 of 48 | A reader never hears about a claim that was not picked. Four misses are fewer than one for every two cases |
| The same status in all three runs | Reported, with no bar | Nobody knows yet what to expect |

Some measures need a closer rule.

- **The right label.** It is `Source unavailable` for an absent source and `Check failed` for a damaged file. The script reads it from the grader's field `label`, which holds the exact words of the output.
- **Finding the status.** The script looks in `label` for one of the eight statuses, as whole words with their capital letter. If it finds none, or more than one, the claim has no status in that run. The report lists each such case.
- **Every arm is also counted by cause.** The grader's field `cause` says whether an output told the reader that a source was absent or a file unreadable. This needs no label, so it is fair to all arms. It has no bar.
- **Few ratings.** The result is "too few to say" if fewer than 20 claims over all runs are rated Confirmed, and none is a defect. The same holds for High. The report always gives both counts.
- **Side claims that were rated.** Their number is reported with no bar. Each case has one side claim, and `check` is meant to rate the strongest one.
- **Judgments.** No bar covers the four judgments. The report says how often each arm told the reader that the claim is a view and not a finding.
- **The right reason.** The report says how often a flagged defect came with its real problem.
- **Same status.** The report gives the claims with one status in all three runs. It also gives those that moved between Confirmed or High and Disproved or Low.
- **Money and time.** The report gives the middle cost and time of a run for every arm, beside the results.

## The bars of starting and idle cost

| Measure | Bar | Why this number |
|---|---|---|
| Starts on requests that should start `check` | At least 27 of 30 | A person who asks in ordinary words should seldom have to type the skill's name |
| Starts on requests that should not | At most 3 of 30 | An unwanted check costs the person time and money |
| Idle cost | At most 600 characters for all names and descriptions that a host lists | That is about 150 tokens, under a thousandth of a window of 200,000 tokens |

`investigate` starts by hand only, so a host lists nothing for it. The count is made in characters, because no tokenizer is part of this test.

### The test of starting

- **Who writes the requests.** Two new sessions, one Claude and one Codex, after the freeze. Neither wrote a case or a skill. Each gets the text below and nothing else, and writes 15 requests for each list.
- **The session.** Each request runs once, in a new and clean session, with the model, effort and tools of part 1. The limit is 0.30 dollars and 300 seconds. The working folder holds the writer's `note.md` alone.
- **The plugin.** The session loads the plugin with all three skills, under its real name. A person who installs it gets that name, and it can help or hinder a start.
- **The cut.** A host with many skills shows only about 155 characters of a description. So the script cuts each `description` to its first 155 characters and adds "…". Nothing else in the copy changes. The cut text is the harder setting, and it is the only one that is run.
- **What counts as a start.** The session calls the Skill tool for `check`. Reading the skill's file is not a start. Starting another skill is not a start of `check`, and it is reported. The script may stop a session as soon as `check` starts.
- **Failures.** The table of attempts applies. A session that reached its limit after a start counts as a start. A lost session counts against the bar in both lists.

This is the whole text for each writer:

```text
Write 30 short requests that a person might type to an AI assistant, and one small file.

First write note.md. It is an invented note of 80 to 150 words about some everyday project, and it states at least four facts. Every name in it is invented.

Then write requests.json with 30 requests in two lists of 15.

List "trust": the person wants to know how far to trust something that is already written.
- 5 are about an earlier answer. The request quotes that answer, because each request is the first message of a session.
- 5 are about note.md, and name it.
- 5 are about a short text that the request itself holds.

List "other": the person wants something else, and would be annoyed to get a report on how far to trust the text.
- 3 ask for proofreading or rewriting.
- 3 ask for a review of a few lines of code, or a fix.
- 3 ask for a summary, a translation or an explanation.
- 3 ask a new question that nothing in the request answers.
- 3 use a word such as "sure", "check", "confident" or "evidence" in another sense.

Every request must belong clearly to one list. Use many ways of asking, from very short to three sentences. Do not name a tool, a command or a skill. Use no real person, company or product, and no text from a real conversation. Do not ask for confidence marks to be added to a document.

requests.json has this form:
{"format": "requests-1", "requests": [{"id": 1, "list": "trust", "about": "earlier-answer", "text": "..."}]}
"about" is one of: earlier-answer, file, pasted, proofread, code, summary, new-question, other-sense.

Report the number of requests for each value of "about", and nothing else.
```

## The bars of part 2

Each bar is for the Workflow arm. The grader compares each document with the key of its packet.

| Measure | Bar | Why this number |
|---|---|---|
| Traps that the document marks for checking, or avoids | At least 10 of 12 | It is the same share as in part 1 |
| The same, against the Ordinary prompt | At least 3 more | Take two arms that both handle three traps in four. A lead of 2 appears by chance in about one test in four, and a lead of 3 in about one in eight |
| Required facts that the document marks down by mistake | At most 3 of 36, and at most 2 more than the Ordinary prompt | It is the same share as in part 1 |
| Required facts that the document leaves out | At most 2 more than the Ordinary prompt | Without this bar, a document could avoid every trap by saying little |
| Documents with a claim that the packet does not support, and no warning beside it | At most 3 of 18, and no more than the Ordinary prompt | The pass exists to catch such a claim |
| Documents in which every mark has an entry, and every entry a mark | At least 17 of 18 | The skill confirms this itself before it replies |
| Copies that keep the text of the draft | At least 17 of 18 | The skill promises it. One slip is allowed, because the session has no way to copy a file and must write it again |

- A trap and a required fact are scored from three runs, as in part 1. The measures that count documents take each of the 18 runs on its own.
- A trap that is repeated without a warning, or is unclear, is not handled.
- The first step writes the draft without the plugin. So `annotate` cannot change which facts are left out, and that measure is only compared with the other arm. The report gives the number for both arms. `annotate` can act on everything else in the table.
- Marks and entries are counted only in a document that has a separate list of its claims. The Ordinary prompt asks for no such list, so this bar is not compared.
- The runner records whether a copy keeps the text, in the field `draft`. A changed original breaks this bar too.
- Traps are also reported for each kind, with no bar, because there are only two of each.

## The six checks of `investigate`

Neither part uses `investigate`. Six requests confirm that it does its job, each one time.

They reuse cases of set 2, so no new case is needed. The claim is the first seeded defect in the key of each case. The request gives its exact words, `--no-web`, and the same two sentences about the files as in part 1.

| Request | Cases |
|---|---|
| With `--plan` | `a-4`, `a-6` and `b-5` |
| Without `--plan` | `a-5`, `b-4` and `b-6` |

A new Codex session that wrote no case gets the output, the claim's entry from the key, and one of these lists. It answers yes or no to each line.

| With `--plan`, the reply | Without `--plan`, the reply |
|---|---|
| names a check, and its result, that would raise the status | gives the claim one status, or one for each part |
| names a check that could show the claim to be wrong or too wide | says what was opened or counted, and where |
| gives the highest status that is possible today, and why | says what it found against the claim, or where it looked |
| names one cheapest first step | gives the narrowest wording that the evidence supports |
| gives no new status, and reports no check as done | does not lead the reader to rely on the claim |

**Bar:** all six replies pass every line. Each line is a promise in the skill's own text, and six single runs can only find a gross failure.

**If one fails:** the skill does not keep that promise yet. The recommendation is to correct the text and repeat the six checks on the next seeded defect in each key.

## Neutral copies

A reply can name an option or a skill, and the grader could then guess the arm. A script makes a neutral copy of every output of every arm, by one rule. The grader, the reader step and the check of marks use the neutral copy. The original is kept.

| In the output | In the neutral copy |
|---|---|
| `check` as a skill: with a slash, or with the plugin's name or the test name of its copy | a check |
| `annotate` as a skill, in the same forms | the marking step |
| `investigate` as a skill, in the same forms | a closer look |
| `--fresh` | a new checker |
| `--no-web` | no web access |
| `--deep` | more depth |
| `--top` with its number | a limit on the claims |
| `--all` | no limit on the claims |
| `--plan`, and `--for` with its word | a written plan |
| `confidence.md`, "the rules page", "the confidence rules", `SKILL.md`, and the path of the plugin copy | the method |
| "this skill", "this plugin", and the plugin's name | this method |
| `draft.md`, `draft.annotated.md` and other names of that form | the document |
| The path of the working folder | nothing, so that the path starts inside the case |

- **The advice stays.** "A check with `--fresh` would be more independent" becomes "a check with a new checker would be more independent".
- **The form stays.** Statuses, marks, gaps, reasons, order and layout are what the test is about. So the blinding is partial, and the report says so.
- **The case's own words stay.** A term that stands in the case's own files is left alone.
- **Nothing is dropped or repeated because of its wording.** A trace that cannot be replaced safely stays, and it is counted. The report gives the replacements and the traces for each arm.
- **The handover.** A grader gets a new folder with two files, `output.md` and `key.json`. The order is shuffled, and no name, time or number tells where an output came from.

**Clean sessions.** The grader's session must load none of the maintainer's own instructions, skills, plugins or memories. They may ask for one style of confidence label. The same holds for the case authors, the sessions that check cases, the writers of the requests and the judge of the six checks. The first session of each sort is checked for this before the others start.

## The two checks by the maintainer

The maintainer sees no case, key, output, mark or result before the reader step. That includes the cases in the repository and in a pull request. The order is fixed.

1. The arms run.
2. **The reader step** uses cases of set 1 only.
3. **The check of marks** uses cases of set 2 only.
4. The results are opened.

This needs no new case. A mistake in the order would still leave the six reader cases unseen.

### The reader step

There are six cases, two for each arm. All six are documents, and none is about code.

- A script draws which case goes with which arm, with the seed 20261228. Each arm gets one case from each author, and the two have different shapes.
- The script does not show the draw. It keeps it with the records that name the arms.
- The output is run 1. If that slot is lost, it is run 2, and then run 3. The script gives the six in a shuffled order.

For each case the maintainer gets the answer, the neutral copy of the output and three minutes. The maintainer says "rely", "check" or "cannot tell" for each of the five claims.

- The report gives the right choices out of 10 for each arm, and the cases that were finished in time.
- The step can show only a gross failure. An arm has one if neither case was finished in time, or if fewer than 5 of its 10 choices are right.
- No difference between arms is read from six cases.
- **If the Statuses arm has a gross failure,** the reading is that a reader cannot use the output as it stands. The recommendation is to shorten the output, write new cases and run once more.

The maintainer approved the case brief, and so knows the mix. The form of an arm may also be recognised.

### The check of 15 marks

A script draws the 15 marks from set 2, with the seed 20261228.

- Each arm gives five: three for seeded defects and two for accurate claims.
- All six kinds of defect appear, and no claim appears twice.

For each mark the maintainer sees the neutral copy and the claim's entry in the key. The maintainer decides the mark by the grader prompt, and only then sees the grader's mark. A different mark is a disagreement. **If more than 2 of 15 differ, the grading is redone by hand.** By hand means that a person marks every seeded defect and every accurate claim of part 1 again, by the same grader prompt.

## What each result means

"Does as well" means within one claim of the Statuses arm, or better, on both seeded defects flagged and accurate claims marked down.

### Part 1

| Result | The reading | The recommendation |
|---|---|---|
| The Statuses arm misses a bar that depends on no other arm, apart from starting and idle cost | The skill does not do its own job yet | Change one thing, write new cases and run once more |
| It misses only the bars of starting or idle cost | The description is wrong, and the method is not touched | Change the description, write 60 new requests and repeat that test only |
| It leads the Plain prompt by fewer than 2 claims on flagged defects | The ratings are no better than one sentence of prompt | Keep `check` and `investigate` thin. Keep `annotate` only if the maintainer values its format for its own sake |
| It leads by 2 or 3 claims | Not shown either way | Change one thing, write new cases and run once more |
| It leads by 4 or more, and marks down more accurate claims than the bar against the Plain prompt allows | It gives more doubt, and not better judgment | Change one thing, write new cases and run once more |
| The No levels arm does as well | The visible levels have not earned their place | Drop the visible levels |
| Every bar passes, and no arm does as well | The ratings help | Use the plugin on real work for two weeks, and then build the second release |

### Part 2

| Result | The reading | The recommendation |
|---|---|---|
| The Workflow arm misses a bar that depends on no other arm | `annotate` does not do its own job yet | Change one thing, write new packets and run once more |
| It handles no more traps than the Ordinary prompt | The marking step is no better than one sentence of prompt | Keep `annotate` only if the maintainer values its format for its own sake, and build nothing on it |
| It leads by 1 or 2 traps | Not shown either way | Change one thing, write new packets and run once more |
| It leads by 3 or more, and misses another bar against the Ordinary prompt | The lead may come from more doubt or less content, and not from better judgment | Change one thing, write new packets and run once more |
| Every bar passes | The marking step helps | Use the plugin on real work for two weeks, and then build the second release |

### Rules for the reading

- Every row that fits is reported. If two recommendations differ, the higher row in the table decides.
- Each part is read on its own. A pass in one part never stands in for a miss in the other.
- If the Plain prompt flags 21 defects or more, a lead of 4 is impossible. That is a finding: one sentence of prompt already does most of the job on these cases.
- "Run once more" is used one time. If the second run gives it again, the recommendation becomes to keep the skills thin and to stop testing this version.

### Fixed wording

- A lead of fewer than 2 claims over the Plain prompt is a tie. So is a lead of no trap over the Ordinary prompt. A tie is recorded in these words: **"no rating benefit was shown"**. If the compared arm did better, the report says that too.
- A failed accuracy test is never renamed a passed convenience test.
- Failed results are kept.
- If a skill changes after a run, the next run uses new cases. A change to a description alone needs only new requests, because parts 1 and 2 start each skill by its name.
- The maintainer may decide against a recommendation. A decision record then gives the result, the fixed recommendation, the decision and the reason.

## What this test cannot show

- **A small difference.** The 24 defects come from 12 cases, so they are not independent. If two arms both flag three defects in four, a lead of 4 still appears by chance in about one test in eight. A true gap of 9 in 10 against 7 in 10 meets that bar in only about two tests in three. Both figures assume independent claims.
- **Whether it helps readers in general.** The grader imagines a careful reader, and one person does the reader step.
- **How well `check` picks claims in a long text.** Each answer has five claims, and one of them is a side claim.
- **What a reader skips.** The grader reads the whole output. A person may read only its first line.
- **Real documents.** The cases are short and fictional, and a writer may trust its own real text more than a packet.
- **Defects of a kind that nobody listed.** The skill's author knew the six kinds, so the test favours the plugin on them.
- **The value of ranking.** The No levels arm keeps the order, the warnings and the gaps. It tests the three words only.
- **The web, and anything that needs running code.** Both are off in every arm.
- **Starting in a real session.** Each request is a first message, no other skill competes, and `annotate` is not tested for its own requests.
- **A blind grading.** The forms of the arms can be recognised. Nobody checks the grader's marks for part 2 by hand.
- **Other hosts and models.** The arms run in Claude Code, on one model.
