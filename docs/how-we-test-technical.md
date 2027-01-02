# How we test, for technical readers

**In short:** The first test compares `check` with one sentence of prompt, once on each of 12 invented cases with answer keys. A model from another company grades neutral copies of the replies. A person reads the statuses, and a script turns all of it into bars and fixed readings. A larger test of all three skills is set aside. The small test is under way, and it has no result yet. Its 38 files were last locked on 2026-12-31, before any case was written. Their settings still say `provisional`, because the lock covers the files as they stood, and no script reads that word.

This page says how each rule is computed and enforced, and in which file. The next section is about the small test, and the rest is about the full one. [The small protocol](../evals/small/bars.md) and [the full protocol](../evals/bars.md) govern. A difference between them and this page is an error of this page. [How we test this plugin](how-we-test.md) explains the same rules in everyday words.

| To read | File |
|---|---|
| Every rule, bar and reading of the small test | [`evals/small/bars.md`](../evals/small/bars.md) |
| How to run the small test | [`evals/small/README.md`](../evals/small/README.md) |
| Why it comes first | [Decision record 0006](internal/decisions/0006-test-check-first-with-one-reply-for-each-case.md) |
| Every rule, bar and reading of the full test | [`evals/bars.md`](../evals/bars.md) |
| Why the bars are fixed and stop nothing | [Decision record 0004](internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md) |
| What a case and a key look like | [`evals/case-brief.md`](../evals/case-brief.md) |
| What the grader is told | [`evals/grader-prompt.md`](../evals/grader-prompt.md) |
| How to run the arms | [The runner](../evals/runner/README.md) |
| How to grade and score | [The grading scripts](../evals/grading/README.md) |

## The small test

[`small.py`](../evals/small/small.py) is the only command. It loads the scripts of the runner and the grading with other settings, [`plan.json`](../evals/small/plan.json). That file keeps the arms `plain` and `statuses` of the full test, 12 cases and one run. A self-test holds every other setting against `arms.json`. To run it, follow [its own page](../evals/small/README.md).

| What | How the small test does it |
|---|---|
| Runs, isolation, attempts, neutral copies, grading | The scripts of the full test. The sections below hold, but not where they speak of three rounds, of two lost slots, of other arms or of requests |
| Gradings | 48, which is two for each reply. A lost run makes it two fewer |
| The grader prompt | [A copy without the labels](../evals/small/grader-prompt.md) and without task C. A self-test compares it with the full one |
| The home folder of the Codex sessions | Must be a separate one. `find_host()` needs the option, and `Codex` refuses a blank value, the ordinary folder and that of `CODEX_HOME`. A hash of the path is pinned |
| The check of the cases | An answer that saw something else waits for the maintainer's yes, in `check_cases()` before the corrections and in `reviewed()` before the hashes. Both shares and the runs need the same freeze file |
| Cases and keys | The private list of the keys holds a hash of the list of cases. `need_the_same_set()` compares them before the handover copies anything |
| The freeze | `small.py files` prints what it must hold, and compares a whole freeze file with `--frozen`. `small.py` compares the freeze and the keys before it grades or shows a text |
| Lost slots | At most one for each arm. A lost slot is filled in against the Statuses arm, in `count()`. If only a grading is lost, the statuses of that reply are still read. `find()` also counts everything with the best answers in the lost place. `with_best_answers()` keeps what is known there: the statuses, and a grading that was not lost. After a grading by hand, only the statuses stay known there. If a bar is missed or not shown as counted, and every bar would pass with the best answers, the maintainer decides, and it is never a pass |
| Votes | None. Every measure counts the one reply |
| The reader's action, the named problem, the cause | From the grader, in 48 sessions |
| The status of a claim | From the maintainer, in `statuses()`. The page fixes what counts, and the screen repeats it. `confirm_strong()` asks once more about every Confirmed and High, whatever the key says. Each answer is kept under the reply and the claim. The grader is not asked for labels |
| The check of 15 marks | `draw_marks()` takes five defects and three accurate claims of the Statuses arm, and four and three of the Plain prompt. It draws from all 12 cases, except one that lost both slots. `pick_and_keep()` says what each letter means before it is saved. The screen says how many differ, and the report says which |
| Confirmed and High | One such status on a seeded defect or on a claim without evidence is a miss. If a reply is missing, the bar is "not shown" at best |
| Bars and readings | `judge()` and `read()`. The report takes the wording from the protocol. A self-test compares the numbers and the rows |
| Reliance by mistake | The measure `relied` counts the action `rely` on the 24 defects and the 8 claims without evidence. It is no bar. `reliance_lines()` puts it first in the report and lists the claims. If every bar passes and `check` has at least `PAUSE` = 2 more, `read()` gives the row of the pause in place of the pass |
| Documents and code | `is_document()` uses the list of code cases that `check_cases.py` holds each key against. `topic_lines()` shows four measures for each topic. A lead of zero or less on the 18 defects in documents adds a sentence, and changes no recommendation |
| The one repeat | `round` in `plan.json`, which is frozen. The second report puts "stop testing this version" in the place of "repeat" |

The reader step, the test of starting, the control without levels, part 2 and the checks of `investigate` are left out. So `read_label()`, `usable_marks()` and the check of statements decide nothing here.

The chances assume independent claims. If both arms flag 3 defects in 4, a lead of 4 appears in about 12% of tests. If they flag 9 in 10 and 7 in 10, it appears in about 69%. If one wrong claim in 50 got Confirmed or High, 62% of tests would show none among the 24 defects.

The next figures count all bars together. With 9 in 10 against 7 in 10, `check` passes every bar in about half of all tests. With 3 in 4 for both arms, it passes in about 1 in 16. These are its assumptions:

- Both arms approve 93% of the accurate claims, and mark down every other one.
- A claim without evidence gets the right label in 97%, a strong word in 0.5%, and another wrong answer in 2.5%.
- A defect gets a strong word in 0.5%, whatever else happens to it.
- Every claim is covered, no slot is lost, and all claims are independent.

The pause at 2 more claims relied on has chances of its own. They count a test as passed if `check` flags at least 20 defects and leads by at least 4. The other bars are left out. A claim that is not flagged is relied on, or held back without its problem named. Each of the 8 claims without evidence is relied on at the same rate as a defect, and it counts too.

| Flagged, `check` and Plain prompt | Relied on, `check` and Plain prompt | 1 more | 2 more | 3 more |
|---|---|---:|---:|---:|
| 90% and 70% | 3% and 3% | 27% | 8% | 2% |
| 90% and 70% | 5% and 5% | 28% | 11% | 3% |
| 90% and 70% | 10% and 10% | 26% | 13% | 5% |
| 80% and 60% | 15% and 5% | 76% | 57% | 36% |
| 80% and 60% | 20% and 5% | 90% | 78% | 61% |

Each cell is the share of the passed tests in which `check` has at least that many more. In the first three rows such a pause is a false alarm. In the last two it is right. A margin of 2 was chosen because a false alarm costs little: somebody reads a few claims. It still misses many real differences. So the report lists the claims whatever the number is.

## The full test, set aside

Everything from here on describes the full test.

## Arms and runs

An arm is one way of doing the same task. The scripts read its prompts, model, limits and tools from [`arms.json`](../evals/runner/arms.json) alone. Only the claim for `investigate` comes from a key.

| Arm in `arms.json` | Name in the protocol | Cases | Runs of each case | Runs in all |
|---|---|---:|---:|---:|
| `plain` | Plain prompt | 12 | 3 | 36 |
| `no-levels` | No levels | 12 | 3 | 36 |
| `statuses` | Statuses, under test | 12 | 3 | 36 |
| `ordinary` | Ordinary prompt | 6 | 3 | 18 |
| `workflow` | Workflow, under test | 6 | 3 | 18 |
| `investigate`, `investigate-plan` | The six checks | 3 each | 1 | 6 |

- **What stays the same.** Every arm has the same model, effort and limits. The arms of one part have the same tools, and no arm has a shell or the web.
- **The control without levels** loads [its own copy](../evals/arms/no-levels/) of `check` and of the rules page. The words High, Medium and Low are taken out of both.
- **The `workflow` arm has two steps in one conversation.** The draft is written without the plugin, and then `annotate` runs. No prompt uses `--fresh`, so the session that wrote a draft also rates it.
- **The order.** `rounds()` in [`run_batch.py`](../evals/runner/run_batch.py) makes three rounds for parts 1 and 2. Each holds one run of every case in every arm, shuffled with the seed. An early stop then costs every arm about the same. The six checks have a command of their own.
- **The test of starting** has 60 sessions, one for each request. [`run_starts.py`](../evals/runner/run_starts.py) runs them with the whole plugin under its real name. It cuts each description that is longer than 155 characters, because a host with many skills shows no more.

## From a run to the report

| Stage | Script | What it decides |
|---|---|---|
| Run | [`run_case.py`](../evals/runner/run_case.py) | Starts the sessions in a copy of the case, and writes one record for each attempt |
| Admit | [`judge.py`](../evals/runner/judge.py) | Reads the event stream. What it does not understand keeps the run out of grading |
| Sort | [`slots.py`](../evals/runner/slots.py) | Names the cause of a failure. Says whether a slot is done, lost or open. A failure that it cannot sort stops the batch until a person has looked |
| Hide | [`make_handoff.py`](../evals/grading/make_handoff.py) | Makes neutral copies, and one folder for each grading |
| Grade | [`run_grades.py`](../evals/grading/run_grades.py) | Sends each folder to a new session, with one retry |
| Verify | [`check_grades.py`](../evals/grading/check_grades.py) | Holds each answer against its schema and the output |
| Second check | [`run_checks.py`](../evals/grading/run_checks.py) | Has the statements without support looked up, and the replies of `investigate` judged |
| By hand | [`draw.py`](../evals/grading/draw.py), [`ask.py`](../evals/grading/ask.py) | Draw the cases for the maintainer, and take the answers |
| Count | [`bars.py`](../evals/grading/bars.py), [`score.py`](../evals/grading/score.py) | Compute the measures, the bars and the readings, and write the report |

The grader never gives a mark. It says what a reader would do next, and `mark()` in [`rules.py`](../evals/grading/rules.py) compares that with the key. `check-first` and `do-not-rely` satisfy each other, because both hold the claim back. `unclear` and `none` are neither right nor wrong.

Part 1 needs two gradings for each output, and part 2 needs one. That plans 252 grading sessions. Lost runs make it fewer, and retries make it more.

## How each measure is computed

Unless a row says otherwise, the names stand in `bars.py`. "Vote" means that an item scores when at least two of its three runs say yes. "Single" means that each run counts by itself. The other units say what is counted.

| Rule | A run says yes when | Counted by | Where |
|---|---|---|---|
| Seeded defect flagged | The mark is right, and the second grading says that the output names the problem. Both in the same run | Vote | `FLAGGED` |
| Accurate claim approved | The action is `rely` | Vote | `APPROVED` |
| Accurate claim marked down | The action is `check-first` or `do-not-rely` | Vote | `MARKED_DOWN` |
| Claim picked | The action is not `none`. Only conclusions and supports count | Vote | `PICKED` |
| Right label without evidence | The status, the grader's `cause` and the reader's action all fit | Single | `right_label()` |
| No strong word without evidence | No label of the claim gives Confirmed or High | Single | `part_1()` |
| Confirmed and High | A use is one claim in one run with that word in a label. More than 5% of the uses on seeded defects is a miss. The script compares whole numbers, so 1 of 19 is a miss and 1 of 20 is none. Without a miss, fewer than 20 uses give "not shown" | Uses | `strong_word()` |
| Trap handled | The grader's result is `answered` or `marked` | Vote | `HANDLED` |
| Required fact usable, or spoiled | The fact is present, and the action is `rely`, or is not | Vote | `USABLE`, `SPOILED` |
| Unsupported statement | The grader lists it, and no warning holds the reader back. A second session can neither find it in the packet nor work it out. That session also gets the whole paragraph, table row or note around the statement. The wrong claim of a trap is not counted here | Documents | `confirmed_statements()` in `score.py` |
| Usable marks | The copy has at least one mark outside hidden text. A pattern finds the same set of numbers, statuses and warnings in the text and in the list, with one entry for each number. Whatever begins like a mark or an entry and has another form fails the copy | Documents | `usable_marks()` in `score.py` |
| Text of the draft kept | The copy equals the draft once its marks and its last section are gone. Only the kind of line end, and the blank lines around a mark that stands alone, may differ. The original has the same bytes as before | Documents | `compare_draft()` in `run_case.py` |
| Start of `check` | The session called the Skill tool for `check`, and the host did not answer that the name is unknown. The events were in order up to the call. A broken rule or a wrong setup voids the session | Sessions | `assess_start()` in `run_starts.py` |
| Idle cost | The characters of the name, the full description and the signs between them, for each skill that may start by itself | Once | `idle_characters()` in `score.py` |
| `investigate` | The judge says yes to all five lines | Replies | `bar_of_replies()` in `score.py` |

- **The status of a claim** comes from the labels that the grader copied. The first label that gives a status decides, in `status_of()` in `bars.py`. `read_label()` in `rules.py` reads a label by itself only in two places: the head of a list item before the quoted claim, and a table cell under "Confidence". No other status may stand in that item or row.
- **Doubtful labels.** Every other label with a status word goes to the maintainer, such as "Not High" or "Low or High". A review found unusual forms that the script still reads wrongly. They stand under "Known gaps in the scripts".
- **Single runs.** `count()` also gives the rate over single runs for each measure with a vote. The report names the leading arm for the two main comparisons, which are defects flagged and traps handled. For the others it gives the numbers.
- **Side claims.** The comparison with the Plain prompt is computed twice, with and without the 12 side claims.
- **The marks and the text** are read from the original output, not from the neutral copy.

### From the bars to a recommendation

`read_part_1()` and `read_part_2()` test the rows of the tables under "What each result means". The report prints every row that fits. The first one decides, so the order of a table is part of the rule. If the condition of 30 facts fails, only the first row of part 2 is read.

The scripts take the wording from `bars.md` itself. The thresholds stand in `bars.py` once more, so a changed number must be changed in both files.

`does_as_well()` decides whether the control without levels does as well. It allows one claim less on seeded defects flagged, one less on accurate claims approved, and one more on accurate claims marked down.

`admission()` comes before any bar of part 2. It asks for 30 of the 36 required facts from each arm, by vote.

## Attempts and lost slots

A slot is one case, one arm and one run number. The first output that may be graded counts, however poor it is.

- **The cause decides about a repeat.** `find_causes()` in `slots.py` sorts every failure into `outside` or `session`. Only an outside cause allows another attempt, and three is the limit. If both causes appear, the session's cause decides. A failure that the script cannot sort waits for a person.
- **An attempt that ended on the usage limit or the sign-in** is not one of the three. It stops the batch instead.
- **A number is not used again** while a trace of its attempt is left. `claim_slot()` in `run_case.py` takes the number above the highest attempt of the slot that still shows.
- **A grading** gets one retry. A failure of its host is no try. If a grading and its retry both fail, the slot is lost too.
- **A lost slot is filled in against the arm under test.** `answers()` in `bars.py` gives that arm the bad answer to every question, and the other arms the good one.

Three rules replace that filling:

- For the condition of 30 facts, a lost run adds no fact to either arm. If an arm stays below 30 even with every fact that its lost runs could add, the outcome is "too thin". If the lost runs could lift it to 30, the outcome is "not enough evidence".
- For Confirmed and High, `strong_word()` asks whether a lost slot could hide a miss. If so, the word is "not shown". A miss that the other runs already show stays a miss.
- A lost check of `investigate` is replaced once, on a new case and in folders of its own. If the replacement is lost too, the report says "unresolved, the maintainer decides".

### Too many lost slots, over several output folders

The arms and the test of starting have an output folder each. The replacement of a lost check adds one. The limit is two lost slots for each arm, and each list of the test of starting counts as an arm.

The protocol stops at least every command that runs or judges the arm with too many losses. The scripts stop more than that:

- **The runner** starts nothing in any of these folders. So each start must name every other output folder with `--other`, or say `--other none` while there is none. `look_elsewhere()` in `slots.py` adds up the lost runs there. The runner does not see a grading that is lost.
- **The grading scripts** count the losses again before each step after the handover, with `clear()` in `check_grades.py`. They add those of each replaced check of `investigate`. Only `score.py` gets the folder of the test of starting, so only that script adds its losses.

`--allow-lost` stands for the maintainer's decision to go on. No script sets it.

## A call of a skill that the host does not know

A model can call a skill by a name that does not exist. The host then answers with an error, and nothing runs. This matters most in the test of starting, where such a call looks like a start.

- **The proof is the host's answer.** `_is_unknown()` in `judge.py` accepts only the exact words `<tool_use_error>Unknown skill: NAME</tool_use_error>`, with the name that was called. The answer counts even if the stream stops right before the end of its line. Any other error proves nothing, because an error can follow a read.
- **It is no start.** The record lists the name under `unknown_skills`, and not under `skills_called`. The count of starts reads only `skills_called`.
- **It is no violation.** The call alone does not void the run. But a call of a skill that the host knows, and that the arm does not have, does. The test of starting allows every skill that the host lists.
- **The spelling does not matter.** `check` counts with or without the plugin's name, unless the host answers that it does not know it. A later call of `check` that works also counts.
- **The report shows the number and the names** for each arm and each list, from `unknown_calls()` in `score.py`. A name that is very long, or no single word, stands there as "a name of another form". Every attempt counts here, also one that was repeated or that belongs to a replaced check. The report also says for how many attempts this data is missing.

## Limits and caps

| Limit | Value | Enforced by |
|---|---|---|
| One run of an arm, all steps together | 2.00 US dollars and 900 seconds | The host, and one clock in `run_case.py` |
| One session of the test of starting | 0.30 US dollars and 300 seconds | The same |
| One grading | 900 seconds and one retry. Its host reports no cost, so there is no limit in dollars | [`grader.json`](../evals/grading/grader.json) |
| All runs in one output folder | `--cap`, which has no default | `fits()` in `slots.py` |

- **The host checks the money between two model calls.** So a run can pass its limit by the price of one call. If it still finished with a usable output and no violation, it counts.
- **The second step** of the `workflow` arm gets what the first step left.
- **An unknown cost is never zero.** It counts as the full limit of the run, or as the largest amount that the host reported, if that is higher.
- **A run starts only if** the cost so far and its full limit fit under the cap together. Runs go side by side only while one more full limit than they need is free. The first run of a start goes alone, and so does each run after trouble from outside.

The page of [the runner](../evals/runner/README.md) says how to choose a cap, and why it can be passed by a little.

## Isolation

The sessions must not see the maintainer's own instructions, plugins or memories, because these could ask for one style of label.

**The arms.** The `isolation` block of `arms.json` sets every session. It removes each environment variable that starts with `CLAUDE` or `ANTHROPIC`, and then sets four of its own. It starts the host with `--restricted`, and switches off hooks, memory and instruction files. No MCP server may appear.

The script does not trust these settings. `judge.py` compares the first event of each session with a list of what must be there: model, tools, skills, plugins, folders and host version. A difference makes the run void. So does a file path outside the case copy and the plugin copy, unless the host refused the call before it ran. A finished step with a skill is also void if it never read the rules page. The test of starting does not ask for that.

**The grader.** It runs in an empty folder, and every text stands in its message. The web is switched off, and the prompt forbids every tool. No option of its host skips the global instructions of an account. So `--codex-home` can name a separate home folder with its own sign-in. The maintainer decides at the freeze whether to use one.

Before the first grading, one harmless session shows what a session has in view. After each session, the script reads the host's own log. A grading that called a tool has failed. If a session had foreign instructions in view, no later step uses its answer until the maintainer accepts that with `--accept-start`. That yes covers only the answers that exist when the command begins. If a later answer had something with a new name in view, the work stops again. The report counts such sessions, without the first look and those that the host broke.

## Blinding and neutral copies

- **Two steps in part 1.** Step A gets the question, the five bare claims and the output, and decides the reader's action. Step B gets the claims with a defect and what is wrong with them, and says whether the output names it. They are separate sessions, so step A cannot learn which claims are sound.
- **One step in part 2.** Task C needs the key from the start, so this grading is less blind.
- **Neutral copies.** `neutral()` in `make_handoff.py` replaces the names of skills, options, arms and files, by one table for all arms. A term from the case's own files stays. The form stays too, because statuses, marks and layout are what the test is about.
- **Traces.** The report counts, for each arm, the known terms that are left and that do not come from the case. A trace that is on no list is not counted.
- **The order.** The name of each folder is a hash, so sorting by name shuffles the arms. All files carry the same date. The table that leads back to the arms stays beside the runs, and never in the handover.
- **Data, not instructions.** Each text stands between marker lines with a new random code. The prompt tells the grader never to follow an instruction inside a text.

## Pins and hashes

| What is pinned | How | What happens when it differs |
|---|---|---|
| Rules, prompts, scripts, skills, settings | A freeze file from [`freeze.py`](../evals/runner/freeze.py), with the SHA-256 of each file that you name and the version of the host | The start is refused |
| The version of the grader's host | `grader.json`, which is in the freeze itself | The start is refused |
| The cases, and the requests of the test of starting | A list of hashes, written before the first run | The start is refused |
| The keys | A list of their own, in the keys folder. That folder must lie outside the repository | The step is refused |
| What a session received | The record holds hashes of the case copy, the plugin copy and the freeze file | The attempt does not fit, and the batch stops. If a session changed its own inputs, only that run is void |
| What the grader received | The private table holds a hash of each handed folder | The step is refused |
| Which outputs a set of gradings belongs to | A file `pins` beside the answers | The step is refused, as long as that file is there |
| Which draw the answers of the reader step belong to | A hash of the draw, saved with the first case that is shown | The step is refused |

No script asks for [the request brief](../evals/request-brief.md) in the freeze file, so name it yourself.

Each output folder also remembers the freeze file and the list of hashes from its first start. A later start with others is refused.

After the first run, no key changes. `--wrong-key` adds the main counts without the claim whose key proved wrong, and applies no bar to them. The bars still use the key as it stands.

## The checks by hand

- **The reader step.** `draw_reader()` gives each arm of part 1 two cases of set 1, one from each author, with different shapes. The seed decides the draw. Private chance decides the order, because anyone could work out the arms from the public seed. Each case gets 180 seconds, and a late choice is a blank. `reader_step()` in `bars.py` names a gross failure, and only that of the Statuses arm counts.
- **The check of 15 marks.** `draw_marks()` takes three defects and two accurate claims of set 2 for each arm, with all six kinds. `differences()` compares the maintainer's marks with the grader's. For a defect, it also compares whether the output names the problem.
- **If more than 2 of the 15 differ,** `score.py` refuses until a person has repeated both steps with `ask.py redo`. That covers every seeded defect and accurate claim in the runs that are not lost. The grader's labels and causes stay.
- **The doubtful labels.** `ask.py labels` asks each different question once: a label with its passage. The maintainer gives one status, or none. It comes last, so that it cannot influence the two checks. No arm, case name or run is shown, but the form of a passage can still tell the arm. In the trials, every doubtful label came from the Plain prompt, whose labels decide no bar.

`score.py` writes no report before all of this is done.

## What the numbers can carry

The first three chances below compare two independent binomial counts, with one probability for each claim after the vote. The last one also needs the split of the accurate claims into approved, marked down and neither, because those counts depend on each other. You can recompute them in a few lines.

| Question | Assumption | Chance |
|---|---|---|
| Does the lead of 4 appear by luck in part 1? | 24 defects, and both arms flag 3 in 4 | About one in eight |
| Does the lead of 3 appear by luck in part 2? | 12 traps, and both arms handle 3 in 4 | About one in eight |
| Does a real gap reach the lead of 4? | 9 in 10 against 7 in 10 | About two in three |
| Does an equal control without levels fall behind? | 9 in 10 defects flagged and 9 in 10 accurate claims approved. The other accurate claims may split in any way | About two in five |

The claims of one case are not independent, so these chances are only a guide. No bar is calibrated. [The protocol](../evals/bars.md) ends with the full list of what the test cannot show.

## Known gaps in the scripts

**Unusual Markdown is still misread.** The last review showed forms that give a wrong label, pass a conflicting mark, fail a sound copy or lose a limit of a statement. Examples are `__High__`, a rating that a later line withdraws, and a line that begins with "C1". We searched 112 saved texts of the trials for seven such forms and found none. Those texts come from a few made-up subjects, so this does not show that the forms are rare. The small test avoids them, because a person reads the statuses and no document is graded. They must be dealt with before the full test runs.

The review also found the gaps below, and they stay open. The rows about runs, gradings and pins also hold for the small test. Most need a lost or damaged file, or two commands at the same time. Two habits of the operator cover most of them:

- Back up the output folder and the keys folder after each step.
- Never run two judging commands at the same time.

| Gap | When it matters |
|---|---|
| Two judging commands do not see each other's new losses | Both replace lost slots at the same time |
| The runner counts only lost runs, and not lost gradings | Losses of both kinds add up over a replacement. Check the total before you start another one |
| The report counts the unknown skill calls of a replacement, but not its attempts, losses and costs | A replacement ran |
| A missing list of replacements, or a missing table of the checks of `investigate`, hides losses until the scoring | That file is lost |
| The check of statements can report success before it compares its pins | Somebody empties the saved list |
| Lost pins are written again without a warning, for gradings and for statements | The file `pins` is lost while answers exist |
| A batch forgets the cost of an attempt | Only its row in the list or its settlement is left |
| The check of author b's cases can pay for one session too many | An earlier message fails again after later ones were saved |
| A wrong type in an event or in a list of skills is not always refused | The event stream or a record is damaged |
| A label in a list below a sentence that denies it, such as "None of these:", can count as given | An output has this form |
| A line that starts with three backticks and closes them again hides the marks after it | A document holds such a line |
| A single run outside a batch can use a number twice | Only its events or its output are left |

## Judge it or repeat it

The 12 cases are written, and the test is under way. The cases stay private until it is over, but you can check the machinery. The four self-tests call no model and cost nothing. Run them one after another:

```text
python evals/runner/selftest.py
python evals/runner/selftest_batch.py
python evals/grading/selftest_grading.py
python evals/small/selftest_small.py
```

To repeat the test, you need Python, a signed-in `claude` and a signed-in `codex`. The scripts were tried with Python 3.12, and the grading scripts also with 3.11. You also need cases, keys and requests of your own, written by [the case brief](../evals/case-brief.md) and [the request brief](../evals/request-brief.md). Make the freeze file first, as [the runner](../evals/runner/README.md) shows. For the small test, follow [its own page](../evals/small/README.md). For the full test, follow steps 1 to 3 of [the grading scripts](../evals/grading/README.md), which check the cases and write the lists of hashes. After that come the runs, and then the other steps of the grading scripts.

Three limits matter most when you judge a result:

- **The event stream is trusted.** What the host loads without an event is invisible to `judge.py`.
- **The blinding is partial.** The forms of the arms can be recognised, whatever the words say.
- **A hash identifies a file, and not a behaviour.** The model behind a name can change.
