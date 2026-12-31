# From the finished runs to the results

These scripts check the cases, hide the arms, start the judging sessions, ask the maintainer and compute the results. [The bars](../bars.md) hold the rules that they follow.

**The first test is [the small one](../small/README.md).** It uses these scripts through a command of its own. The steps below are those of the full test, which is set aside.

They need Python 3.11 or later and the standard library. The grader also needs a signed-in `codex` command, in the version that `grader.json` names. One check needs a signed-in `claude` command.

| File | What it does |
|---|---|
| `check_cases.py` | Compares the cases and keys with [the case brief](../case-brief.md), and writes the two lists of hashes |
| `run_checks.py` | Starts the checks of the cases and of the statements, and the judge of `investigate` |
| `make_handoff.py` | Makes the neutral copies, and one folder for each judging session |
| `run_grades.py` | Starts the grading sessions, checks each answer and retries once |
| `check_grades.py` | Checks a saved grading again, and counts the lost slots for every step |
| `draw.py` | Draws the six reader cases and the 15 marks |
| `ask.py` | Asks the maintainer for the answers of both checks, and about the doubtful labels |
| `score.py` | Computes the results and writes the report |
| `bars.py` | Holds the bars and the readings, in the order of the page |
| `rules.py` | Holds the lists and small rules that several scripts share |
| `sessions.py` | Starts one session, and reads what it did |
| `grader.json` | Holds the settings of the grader |
| `prompts/` | Holds the prompts of the three other judging sessions |
| `selftest_grading.py` | Tests all of it without a model. `selftest_scoring.py` and `made_up.py` belong to it |

## Three folders that must stay apart

| Folder | What it holds | Who may open it |
|---|---|---|
| The cases | One folder for each case | The two authors, and the sessions that check them |
| The keys | The keys, the neutral copies, every judging answer and the maintainer's answers | Nobody by hand, before the results are open |
| The output of the runs | The records, the outputs, and the tables that lead back to an arm | Nobody by hand, before the results are open |

The keys folder must stand outside this repository. The scripts refuse any other place. No script names a default for it, so no tracked file says where it is.

## The order of use

The maintainer may run every command here. An agent may run the ones that say so, because their screen shows no text and no result. A session that wrote or checked a case never grades.

| Step | Command | An agent may run it | What the screen shows |
|---|---|---|---|
| 1. Check the form of the cases | `check_cases.py CASES KEYS --author a`, then `b` | Yes | Counts, case names, claim numbers and broken rules |
| 2. Have each share checked | `run_checks.py cases a CASES KEYS --frozen FILE` and `run_checks.py cases b CASES KEYS --frozen FILE --cap DOLLARS` | Yes | Case names, claim numbers and rule names |
| 3. Write the lists of hashes | `check_cases.py CASES KEYS --write-hashes FILE` | Yes | The same as in step 1 |
| 4. Run the arms, and the checks of `investigate` | See [the runner](../runner/README.md) | Yes | Counts and costs |
| 5. Make the neutral copies | `make_handoff.py arms CASES KEYS OUT --frozen FILE --hashes FILE` | Yes | Three counts |
| 6. Grade | `run_grades.py KEYS OUT --frozen FILE` | Yes | Counts, and how many rules of which sort an answer broke |
| 7. Check the statements | `run_checks.py statements CASES KEYS OUT --frozen FILE` | Yes | Counts and packet names |
| 8. Judge `investigate` | `make_handoff.py investigate CASES KEYS OUT --frozen FILE --hashes FILE`, then `run_checks.py investigate KEYS OUT --frozen FILE` | Yes | The same as in step 6 |
| 9. The reader step | `draw.py reader KEYS OUT`, then `ask.py reader CASES KEYS OUT` | Only the draw | **Text of six cases**, and no arm |
| 10. The check of 15 marks | `draw.py marks KEYS OUT`, then `ask.py marks CASES KEYS OUT` | Only the draw | **Text of up to 15 outputs**, and the grader's marks at the end |
| 11. Only if more than 2 of 15 differ | `ask.py redo CASES KEYS OUT` | No | **Text of the outputs of part 1**, one after another |
| 12. The doubtful labels | `ask.py labels CASES KEYS OUT` | No | **The label and its passage**, and no arm, case name or run |
| 13. Compute the results | `score.py KEYS OUT REQUESTS STARTS --frozen FILE --requests-hashes FILE --report FILE` | Yes | One line. The results stand in the report |

- **The author corrects once.** After step 2, the corrections stand in `checks/corrections-a.json` or `corrections-b.json` in the keys folder. Give the author the name of that file, and do not open it.
- **The scripts read the runs as the batch does.** They refuse while the batch itself would stop, such as for a file that is missing or changed. They also refuse a part of the test.
- **The keys stay with their cases.** Every set of cases has the same names. So step 3 writes a hash of the list of cases into the private list of the keys, and step 5 compares the two before it copies anything.
- **Nothing may change after the handover.** The private table holds a hash of every handed folder and every case. Each script compares what it reads, before it sends or shows it.
- **Lost slots stop every step.** From step 6 on, each command first counts the lost slots of all handovers: runs without an output, and outputs whose judging is lost. Above two in any arm, it refuses. The replacement of a lost check counts together with the first test, each folder once. Only step 13 also counts the test of starting, because only that command gets its folder.
- **A statement comes with its limits.** A grader may copy "Open all day" where the document says "Open all day except Sundays". So step 7 sends each statement with every whole paragraph, table row and note in which it stands. A table row comes below its header row. The text comes from the neutral copy that the grader saw, without marks. In the list at the end of an annotated copy, the head of an entry is left out too. So is its quoted claim, if the text above holds the same words. A statement that does not stand in the copy is refused.
- **The reader's answers belong to one draw.** They are kept by the places of the six cases, so another order would give them to other arms. From the first case on, `reader.json` holds a hash of the draw. If `draws.json` is lost or changed after that, every step refuses. Put it back from a copy. Without a copy, the maintainer decides, because the order came from private chance. The 15 marks do not need this. The seed alone gives their order, and each answer names its output and its claim.
- **No script guesses what a label means.** A label counts by itself only where one status fills the head of a list item before the quoted claim, or a table cell under "Confidence". `read_label()` in `rules.py` holds these forms. Every other label with a status word goes to the maintainer in step 12, such as "Low or High" or "far from High". The maintainer gives one status, or none, once for each different label and passage. If a label stands in several places and nothing shows which one is meant, the question names the claim too. The file `labels.json` keeps each answer under a hash of the question, so a changed text needs a new answer. Step 12 comes last, so that it cannot influence the two checks. The head of an entry is shown without its warning, its basis and its gap word, because they would show the arm.
- **`score.py` refuses** until steps 7 to 12 are done, and until each lost check of `investigate` has its replacement.
- **Each script goes on after a stop.** Give the same command again.
- **The report counts the calls of a skill that the host did not know,** with their names, for each arm and for each list of the test of starting. Every attempt counts, also those in the output folder of a replacement. An attempt that the maintainer settled by hand can lack a record that can be read. The report says how many such attempts there are. These calls ran nothing, so they are no starts, and they change no bar.

## The clean start of the grader

A grading session must not see the maintainer's own instructions. No option of Codex skips the global ones. So `--codex-home FOLDER` gives the grading sessions a separate home folder, with its own sign-in. The maintainer makes that folder and signs in. No script does that, and none opens a sign-in file.

The settings in `grader.json` already keep out the skills that do not belong to the host, and the apps that are connected to the account. So a separate folder should be enough.

The scripts refuse a blank value, the ordinary folder `.codex`, and the folder that `CODEX_HOME` names in the same window. They compare the paths and open nothing. The records keep a hash of the path, so work that began with one folder never goes on with another.

Before the first grading, one harmless session shows what a session has in view.

| Given | What happens when something is in view that is not ours |
|---|---|
| `--codex-home` | The work stops, and the maintainer decides. The same command with `--accept-start` goes on |
| No separate folder | The work goes on. Each record and the report say what was in view |

**No later step uses such answers without the maintainer's yes,** with or without a separate folder. This holds for the gradings, the check of the statements and the judging of `investigate`. It holds for the check of the cases too, where the corrections are not written before that yes. To give the yes, repeat the command that made the answers, with `--accept-start`. It asks no session again. It writes the file `accepted` beside the answers, with a hash of each record that it covers.

The yes covers only the answers that were there when the command began. A later answer, or a changed record, needs a new yes. If a later answer had something in view that no accepted session had, the work stops at once. If it had only the same things in view, the work goes on, and the command says at its end how many answers wait for a yes. The report counts these sessions for each kind.

After each session, the script reads the events and the host's own log. A grading that called any tool has failed. An answer counts only if both can be read, and if the log holds our message.

## What counts as a try

| What happened | A try? |
|---|---|
| A sound answer | It counts, and the grading is done |
| An answer that breaks a rule, no answer, or 15 minutes without an end | Yes. After the second one, the output is lost |
| A tool call, also when the host failed after it | Yes |
| The host failed, or its events or its log do not show what the session did | No. The same command asks again |
| The script died before the session came to its end | No. The same command asks again |
| The script died, and the session still came to its end | The answer is checked and counts |

**A miscount is no broken rule.** The prompts ask for at most 10 words in a quote and 40 in a statement. The script fails an answer only above 20 and 60, because a grader miscounts by a word and does it again in the retry. The words of each quote must still stand in the output. The script ignores asterisks, underscores and backticks there. It reads curly, low and angled quotation marks as straight ones, and the usual dashes and the minus sign as a hyphen. A label and a statement must stand there letter for letter.

## What the check of author b's cases costs

Every session counts against `--cap`, also each first look. The host reports the total of a conversation, so each message counts with what it added. If a cost is not certain, all the money that the session was allowed stays charged. That is everything that was left under the cap, so the maintainer then gives a higher one.

## When files do not fit together

Each judging session leaves a record, `NAME.N.json`, and its events, `NAME.N.events.jsonl`. Beside them stands `NAME.N.events.stderr.txt`, with what its program wrote to the error stream. A script that died can also leave a half-written record, `NAME.N.json.new`. Each of these files shows that the number N was used.

A script refuses to go on if the record or the events of a used number are missing, or if a number is missing between others. The lost file could hide a try and its money. So put it back from a copy. If there is none, the maintainer decides:

- **The record is gone, and `NAME.N.json.new` is whole.** Give that file the missing name.
- **The record is gone.** Copy another record of the same folder under the missing name. Then correct the copy by the table below.
- **The events are gone.** Put an empty file in their place. The record stands as it is.
- **Both are gone.** Do both steps, with the state `failed`.

| Field of the copy | What it gets |
|---|---|
| `name` and `session` | Those of the missing record |
| `answer` and `cost_usd` | `null` |
| `state` | `failed` if the events show an answer or a tool call, and otherwise `outside` |
| `limit_usd` | What this very session was allowed: the cap of that command, less the cost of every session before it. If nobody can tell, take the whole cap |
| `before_usd` | The `cost_at_least_usd` of the message before it in the same conversation. It is 0 for a first message and for a first look |
| `cost_at_least_usd` | The largest total that its events show, and never less than `before_usd` |

**Never keep the last three from the copied record.** They differ from message to message, and the money that the lost session was allowed must stay charged. Only the check of author b's cases has them. A record of a Codex session has no limit and no cost, so there they can stay.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| 0 | Nothing is left to do | Go on with the next step |
| 1 or 2 | Refused. A session may have run before, and its record is kept | Read the reason |
| 3 | `check_cases.py` found a fault, a draw cannot be made, or a file named `stop` asked the script to stop | Read the line. After a stop, give the command again |
| 4 | The script broke. The screen names the kind of error and its place | Report the place |
| 5 | `--most` or `--cap` is used up | Give the command again, with a new number |
| 8 | Too much is lost: more than two slots of an arm, a share of the cases, or the check of a packet | The maintainer decides |
| 9 | Two sessions in a row had trouble outside the work, or ran out of time | Look into it, then give the command again |
| 10 | A session received something that is not ours, and that nobody has accepted yet | The maintainer decides. Without `--accept-start`, the same command stops again, and every later step refuses |

**When a share of the cases is lost,** the same command stops again. If the maintainer wants to go on, move the folder `checks/a` or `checks/b` out of the keys folder, and keep it. The same command then checks that share from its beginning. For author b, the money that was spent no longer counts, so lower the cap by it. The line of the stop names the amount.

To stop `run_grades.py` or `run_checks.py`, write an empty file named `stop` into the folder that it fills: `grades`, `statements`, `investigate`, `checks/a` or `checks/b` in the keys folder.

## The maintainer's decisions

Each of these options stands for a decision of the maintainer. An agent never adds one by itself.

| Option | The decision |
|---|---|
| `--allow-lost N` | Go on with up to N lost slots in an arm. Every later command needs it too |
| `--accept-start` | Go on although a session saw something that is not ours, and use the answers that are there now. The yes is saved, so later commands do not need the option |
| `--more-tries N` | Check the statements of a packet once more after two failures |
| `--cap DOLLARS` | What the check of author b's cases may cost |
| `--wrong-key a-3:claim:2` | A key proved wrong. The report then also gives the counts without that claim |
| `--second check` | This was the second run for that skill, so "Repeat" becomes "keep that skill thin" |
| `--replaces KEYS OUT` | A lost check of `investigate` was run once more, on a new case with its own folders. See below |

**The replacement of a lost check** needs its own cases folder, keys folder and output folder, as [the runner](../runner/README.md) says. Its case stands under the name of the lost one. Do step 8 with these folders, and add `--replaces KEYS OUT` to `make_handoff.py`, with the keys folder and the output folder of the first test. That command writes the replacement down in the first output folder, in `replaced-checks.json`, before anybody judges the new reply. `score.py` reads it there. A check gets one replacement. If that is lost too, the report says "unresolved, the maintainer decides". Its lost slot counts with those of the first test, so more than two in one form stop every step. A failed check is never replaced. The two checks of a new case need a whole share, so put it among the other cases of its author for them.

## What the scripts cannot guarantee

- **The blinding is partial.** The neutral copy changes only what the table in the protocol names. The form of an output can still tell its arm. So can the passage of a doubtful label in step 12.
- **The files are open to anyone on this computer.** The scripts keep text off the screen. They do not lock a folder.
- **The hosts keep their own logs.** Codex and Claude Code save each judging session in their home folders, with the text of the cases.
- **A quote proves little.** The script finds a quote in the output. It cannot say whether the quote supports the grader's answer.

## The self-test

```text
python evals/grading/selftest_grading.py
```

It takes about a minute on a quiet computer, and some minutes on a busy one. It calls no model and spends nothing. Its cases are nonsense, and they exist only while it runs. The results of the scoring were worked out by hand first.
