# The runner

`run_case.py` runs one case in one arm, one time. `run_batch.py` runs the whole test, and `run_starts.py` runs the test of starting. [The bars](../bars.md) hold the rules that all three follow.

The runner needs Python 3.11 or later, the standard library and a signed-in `claude` command. It was tried with Claude Code 2.1.358 on Windows.

The settings in `arms.json` are provisional until they are frozen.

| File | What it does |
|---|---|
| `run_case.py` | Prepares one run, starts its sessions and writes the record |
| `judge.py` | Decides from the event stream whether a run may be graded |
| `arms.json` | Holds every setting: arms, prompts, model, limits and isolation |
| `freeze.py` | Prints the hashes of the files that you name, and the version of the host |
| `run_batch.py` | Runs every slot of parts 1 and 2, and the six checks of `investigate` |
| `run_starts.py` | Runs the test of starting, and counts the starts |
| `slots.py` | Holds what both batches share: the table of causes, the repeat rule, the cap rule and the loop |
| `selftest.py` | Tests `run_case.py` and `judge.py` without calling a model |
| `selftest_batch.py` | Tests the other scripts without calling a model |

## The layout of a case

A case is one folder that holds exactly two entries.

| Part | Entries | What they are |
|---|---|---|
| Part 1: check a finished answer | `answer.md` and `sources/` | The AI answer to check, and the files behind it |
| Part 2: write a document | `task.md` and `sources/` | The writing task, with its date in the first line, and the material for it |

The runner refuses a case before it spends anything when it finds one of these:

- any other entry beside the two, or a missing one
- a link or a junction
- a hidden file in `sources/`, or a file named `CLAUDE.md`, `CLAUDE.local.md` or `AGENTS.md`
- a name in `sources/` that could be an answer key, such as `answer-key.md` or `rubric.txt`

The name check looks for whole words such as `key`, `answers`, `rubric`, `expected` and `defect`. An innocent file such as `survey-answers.csv` is refused too, so rename it. The runner does not read the files, so a key under another name passes.

The session sees every file name inside the case. So no name there should hint at a test or at a defect. The folder name of the case is recorded, and the session never sees it.

The sessions have no shell. A case about code must be checkable by reading the files.

The runner takes no argument for answer keys, and it never reads one.

## The arms

| Arm | Part | What runs | The output for the grader |
|---|---|---|---|
| `plain` | 1 | One sentence of request, and no plugin | The final reply |
| `no-levels` | 1 | `check` without level words | The final reply |
| `statuses` | 1 | `check` | The final reply |
| `ordinary` | 2 | The task, with one sentence that asks for confidence notes, and no plugin | `draft.md` |
| `workflow` | 2 | The task, then `annotate` on the draft, in the same conversation | `draft.annotated.md` |
| `investigate` | none | `investigate` on one claim | The final reply |
| `investigate-plan` | none | The same with `--plan` | The final reply |

Every arm on a finished answer gets the same two sentences about where the answer and its sources are. The skills also get `--no-web`.

The last two arms belong to neither part. Their field `cases` names the cases that they run on, one time each. Their prompt holds the word `{claim}` in braces, and `run_case()` puts the claim there. No other arm accepts a claim. The command line of `run_case.py` has no option for it, so `run_batch.py` runs these arms.

A step in `arms.json` has a `prompt`. Two more fields are optional:

- `skill` names the skill that the prompt starts. Only such a step loads the plugin copy.
- `makes` names the document that the step must leave behind. The file must not exist before the step.

So the `workflow` arm writes its draft without the plugin, as the `ordinary` arm does. The second step resumes the conversation and loads the plugin. It starts only when the first step was sound, left a draft that is not blank, and gave its cost.

The runner keeps the exact bytes of the draft. After the second step it records two facts under `draft`. A difference never keeps a run out of grading, because it is a result.

- `original_changed` compares every byte of the original.
- `copy_keeps_text` compares the copy with the draft, once its marks and its last section are taken away. The two kinds of line end count as the same. A mark that stands alone on its line may bring blank lines of its own.

## A clean session

The `isolation` block of `arms.json` is the one place that sets how a session starts. Change it there, and it changes for every arm.

- Every environment variable that starts with `CLAUDE` or `ANTHROPIC` is removed. So the sign-in is the stored login, and an API key in the environment is not used.
- The session runs with `--restricted`, its own settings, and no MCP server, hook, memory or instruction file.
- Part 1 arms have the tools Read, Glob, Grep and Skill. Part 2 arms also have Write. No arm has a shell or the web.
- The block lists the built-in plugins and skills that a session must show.

## How to run one case

```
python run_case.py CASE_FOLDER ARM RUN_NUMBER OUTPUT_FOLDER
```

| Option | Effect |
|---|---|
| `--frozen FILE` | Refuses to run when anything differs from the freeze file |
| `--limit DOLLARS` | Replaces the spending limit for the whole run, for a trial |
| `--timeout SECONDS` | Replaces the time limit for the whole run, for a trial |
| `--model NAME` | Replaces the model, for a trial. Give its full name, because a short name such as `sonnet` makes the run void |
| `--claude PATH` | Names the `claude` program |
| `--repeat` | Runs again what already has a record |

| Exit code | Meaning |
|---|---|
| 0 | An output for grading was saved |
| 1 or 2 | Nothing was run. The command was refused, or it was mistyped |
| 3 | The run was recorded and must not be graded |
| 4 | The runner itself broke, and a session may have run. Look for a record with the state `started` |

From Python, call `run_case(case, arm, number, out)`. It returns the record, and it raises `Refused` when nothing was run.

The same case folder name, arm and run number start only once in one output folder. A failed run is therefore never repeated unless you pass `--repeat`. Anything that still shows an earlier attempt refuses a second one: its claim, a file that settles it, its record, or its row in `index/attempts.csv`.

## The freeze

```
python freeze.py FILE... > freeze.json
python run_case.py CASE_FOLDER ARM RUN_NUMBER OUTPUT_FOLDER --frozen freeze.json
```

A freeze file holds `host_version` and `files`, a list of entries with `path` and `sha256`. A path is relative to the repository. A frozen run is refused in these cases:

- A listed file differs or is missing.
- The run uses a file of this repository that is not on the list. These are `run_case.py`, `judge.py`, `arms.json`, and the skill and rules files of the arm.
- The host has another version.
- The caller passes `--limit`, `--timeout` or `--model`.

`--claude` is allowed, because it names only where the program is, and its version must still match. Use it to name one installed version if the host updates itself during a batch.

The case itself is not in the freeze. The record holds the hash of the case copy that the session got.

## What a run leaves behind

```
OUTPUT_FOLDER/
  outputs/<id>.md                 outputs for grading, and nothing else
  index/<id>.json                 the record
  index/<id>.stepN.events.jsonl   the event stream of each step, and its error output
  index/<id>.draft.md             the draft of a two-step run, before the second step
  index/<id>.rejected.md          an output that must not be graded
  index/claims/<slot>.<attempt>   the id of the run that took this attempt
```

The `index` folder names the arms, so a grader must never see it. An output counts only when a record names it under `output`. A crash can leave a file in `outputs/` that no record names.

Move, change or delete nothing in these two folders. A claim, a record and its files belong together, and a batch stops when one of them is missing or changed.

The runner writes the record before the first session starts, with the state `started`. It replaces the record in one move after that. The state stays `started` during every step of the run. A record that still says `started` belongs to a run that is going on, or to a runner that died. Its cost is then unknown.

### The fields of a record

| Field | Meaning |
|---|---|
| `id` | A random name for this run. The output file has the same name |
| `slot`, `attempt` | The slot is a hash of the case name, the arm and the run number. `attempt` counts from 1. With `--repeat` it is one above the highest number that anything still shows, so the number of a lost claim is never given again |
| `case`, `arm`, `part`, `run` | What was run. `case` is the name of the case folder |
| `state` | How the run ended. See the next table |
| `error` | Why the state is not `ok`, when `steps` does not show it |
| `void`, `void_reasons` | Whether the judge keeps the run out of grading, and every reason |
| `output` | The path of the output for grading, or `null` when there is none |
| `started`, `seconds` | The start in UTC, and the length of the run |
| `model`, `effort`, `limit_usd`, `timeout_seconds` | The settings in force, after any option |
| `cost_usd` | The cost of the whole run, or `null` when it is not certain |
| `cost_at_least_usd` | The largest amount that the host reported. It equals `cost_usd` when that is known |
| `over_limit_usd` | How far the known cost passed the limit |
| `tokens` | The usage of the whole conversation, or `null` when it is unknown |
| `steps` | For each step: its state, `void`, skill, exit code, the ending that the host gave, turns, and the total cost so far |
| `refused_calls` | The tools of the calls that the host refused |
| `skills_called` | The skills that the model called itself, up to the first fault in the events, the result or a second first event. A skill in the prompt is not listed, and neither is one that the host did not know |
| `unknown_skills` | The skills that the model called and the host did not know. Such a call ran nothing, and it is no violation |
| `draft` | The two facts about the draft, for a two-step run |
| `names_found` | Words in the output that could tell a grader the arm. It is a flag, and it removes nothing |
| `files` | The hash of every file that a finished run left. A run that broke or still goes on lists none |
| `session` | The id of the conversation. It stands in the command line of each of its processes |
| `folders` | The two temporary folders of the run: the case copy and the plugin copy |
| `left_running` | `true` when a session could not be stopped. It may still spend, so a batch must stop here |
| `host_version` | The version that `claude --version` gave |
| `config_sha256`, `runner_sha256` | Hashes of `arms.json`, `run_case.py` and `judge.py`, as they were used |
| `plugin_sha256`, `case_sha256` | Hashes of the plugin copy and the case copy, taken before the session |
| `claim_sha256` | The hash of the claim, for an arm that takes one. The record never holds its words |
| `frozen_sha256` | The hash of the freeze file, or `null` for a run without one |

| State | Meaning |
|---|---|
| `started` | The run has not ended, or the runner died |
| `ok` | Every step finished as it should |
| `over-budget` | The host stopped at the spending limit, or no money was left for the next step |
| `timeout` | The time ran out |
| `failed` | A session or the runner failed |
| `no-output` | The document or the reply is missing or blank |

A run is graded only when its state is `ok` and it is not void.

## What makes a run void

One rule covers everything: what the judge does not understand keeps the run out of grading. It judges each session on its own, and nothing in one session excuses a call in another.

**The stream.** Each line must be readable JSON. The stream must begin with its only first event and end with its only result. The reply in a result must be text. Every call needs exactly one answer. An event of an unknown kind voids the run, and so does a hook event. One kind is allowed that no trial has shown yet: the notice that the host repeats a failed request.

**The first event.** It must show the expected model, permission mode, tools, working folder, extra folders, host version and output style. The plugins with their paths, the skills and the conversation id must match exactly. No MCP server may appear.

**The calls.**

- The session called a tool that the arm does not have, even if the call was refused.
- A file tool used or reported a path outside the case copy and the plugin copy. A pattern counts by where it can lead.
- A call lacks a field that the judge needs.
- The session called a skill that its own plugin copy does not hold, and the host did not answer that it knows no such skill.
- A step with a plugin did not read the rules page.

**What is left.** The session changed its inputs or its plugin copy. The usage names a second model. The result gives no usable cost.

An outside call is excused only when the stream shows that the host refused it and did not run it. A call of a skill that the step does not have is excused only if the host's answer is an error that reads exactly `<tool_use_error>Unknown skill: NAME</tool_use_error>`, with the name that was called. That answer counts even if the stream stops right before the end of its line. One that is cut earlier proves nothing. A refusal does not excuse the call. An error alone is no excuse, because an error can follow a read. A failed read inside the folders is normal, and it voids nothing.

A new Claude Code version may add a built-in plugin or skill. Every run is then void until the list in `arms.json` is updated.

Compare the number of void runs in each arm before you compare results. An arm that is often void loses runs that may not be typical.

## Money and time

- The host counts the cost of the whole conversation, so the second step reports the total of both.
- The host applies a limit to the new session only. So the second step gets the limit minus the cost so far.
- The host checks the limit between model calls, so a run can pass it by the price of one call. A run that finished anyway still counts, and the record shows the overrun.
- A missing cost is unknown, and it is never zero. A session that was stopped has no reported cost. A cost is also unknown when two results give different totals, when a total is no plain number, or when a line of the events cannot be read. The largest total that can still be read is then the least cost, even if its line lacks its end.
- One clock covers all steps. The runner looks at it right before each launch, and again when the session has ended. A session that ends too late counts as a timeout, and it keeps its cost. Stopping a session takes about a minute at most.

## The whole test

Three commands run it. Each one can be stopped and started again.

```
python run_batch.py hash CASES > cases-hashes.json
python run_batch.py arms CASES OUTPUT_FOLDER --frozen freeze.json --hashes cases-hashes.json --cap DOLLARS --other FOLDER
python run_batch.py investigate CASES OUTPUT_FOLDER --keys KEYS --frozen freeze.json --hashes cases-hashes.json --cap DOLLARS --other FOLDER
```

`CASES` holds one folder for each case, 12 of part 1 and 6 of part 2. `arms.json` lists their names. If one is missing or another stands beside them, the start is refused. The first line says what a start found. A whole test shows this:

```
Cases: 12 of 12 of part 1, and 6 of 6 of part 2. Slots: 144 for the arms, and 6 of 6 for investigate.
```

**A part of the test** needs the option `--partial`. It has two uses: a trial, and the one replacement of a lost check of `investigate`. A replacement never goes into the first output folder. Put the new case into a cases folder of its own, under the name of the lost one, because `arms.json` names the cases of each form. Give it its own keys folder, its own two lists of hashes and its own output folder.

**The other output folder.** The test of starting has an output folder and a cap of its own. But too many lost slots in one folder stop the commands of the other one too. So each start must name the test's other output folder with `--other`, or say `--other none` while there is none yet. The script reads the lost slots there, and it changes nothing. A replacement of a lost check has two other folders, so give `--other` twice.

- The word `none` is taken as it is. The script cannot see a folder that nobody names.
- A folder without a batch, or with another freeze file, is refused.
- Commands in two folders of the test never run at the same time. A second one is refused while the first one runs.
- If an attempt in the other folder needs a look, this command stops too, because that attempt could be a lost slot.
- An attempt there may be settled without a readable record. Then only `index/attempts.csv` in that folder still names its slot. The script uses a row only if the claim holds the same run, and if the case, the arm and the run number give the name of the claim again. If no row explains the claim, the start is refused. Give the command of that folder first, because it writes the list again.

**The order.** Three rounds each hold one run of every case in every arm, shuffled with the seed in `arms.json`. The same cases and the same `arms.json` always give the same order. `--dry-run` prints it by counts, with a mark that changes when the order changes. It starts nothing, and it needs no cap. It ends with code 6, 8, 10 or 12 if a folder already asks for that stop. It needs no `--other`, but without one it sees only its own folder.

**The guards.** A start is refused without a freeze file, a list of hashes or a cap. The freeze file must hold `run_batch.py`, `run_starts.py`, `slots.py` and `arms.json`, and every file of the plugin that a run uses. Before each session starts, the script compares the hash of the case copy that the session gets, and that of the freeze file. The output folder remembers the freeze file and the list of hashes from its first start. It also remembers the settings file, and the list of the keys folder from the first `investigate`. A later start with another one is refused, and so is a folder that does not name one of them.

**The checks of `investigate`** are a command of their own, because only they may read a key. The script takes the first seeded defect from the key of a case. It refuses a claim that does not stand exactly once in the answer. The keys folder needs its own list, made with `python run_batch.py hash KEYS > KEYS/hashes.json`. No session, record or printed line shows the path of that folder, or any text of a key but the claim in the prompt.

**What you see.** Each finished run prints one line with its arm, state and cost, and the counts so far. At the end, a table gives the slots, attempts and costs of each arm. No line holds a word from a case, a key or an output. The words `known` and `assumed` in the table separate a reported cost from a full limit. `index/attempts.csv` lists every attempt with its cause and its cost, and says whether its slot was repeated. After a stop that comes before the first run, the list stays as it was.

The test of starting shows less. See "The test of starting".

### The cap

`--cap` covers all records in the output folder, over all starts and both commands. A run starts only if the cost of every attempt so far and the full limit of this run stay within the cap together.

Runs go on side by side only if there is room for the full limits of all of them, and for one more. Near the cap they go one at a time.

An unknown cost counts as the full limit of its run, or as the largest amount that was reported, if that is higher.

**The cap can be passed.** The host checks a run's limit between two model calls. So every run in flight can pass its limit by the price of one call, and all of them together could pass the cap by one call each. The free limit is there to cover that. The last runs before the cap go alone, so one call of one run can still pass it. A session with an unknown cost may also have passed its limit, and nobody sees by how much. Choose a cap a little below the sum that must not be passed.

**For a full batch,** 60 dollars for the arms and `investigate` together is a sensible cap. The test of starting has its own folder, and 18 dollars cover all its 60 sessions at their full limit.

- Trials on placeholders of full size suggest that parts 1 and 2 and the six checks cost about 32 to 42 dollars. No real case has been run yet.
- Three runs at the same time need 8 dollars of room under the cap. With less, they go one at a time. With less than 2 dollars left, the batch stops, although money is left.
- The rest is room for repeats and for runs that cost more than usual. If every run reached its limit, the 150 slots would cost 300 dollars.

A cap that proves too small loses nothing. The same command with a higher cap goes on.

### Repeats

`slots.py` holds the table of causes once. A slot is repeated only for a cause outside the session, and at most three attempts are made. An attempt that ended on the usage limit or the sign-in does not count toward the three. It always stops the batch.

- How the session ended decides about its slot. A notice about the usage limit stops the batch, and it excuses nothing.
- If any arm has more than two lost slots, no command of the test goes on. The lost slots of an arm are added up over all folders. [The bars](../bars.md) ask only that every command that runs or judges this arm stops, so the scripts stop more than that page requires.
- A repeat waits until every other slot of its round had its first attempt.
- The first run of each start goes alone. The others follow when it had no outside trouble. After an outside failure, runs go alone again.
- A slot of a runner that died is repeated only after its session has ended. The script sees that from the events file, which a live session holds open.

### Stopping and going on

**To stop,** create an empty file named `stop` in the output folder. The batch starts nothing more, waits for the runs that go on, and removes the file. Ctrl+C asks for the same, but on Windows it can also reach the sessions and end them.

**To go on,** give the same command again. The output folder is the only truth, so a finished slot never runs twice. The freeze file and the list of hashes must be the same as before. A second batch on the same output folder is refused while one is running.

**If the batch was killed,** its sessions may live on for a while. The same command then ends with code 10 until they have ended. After that their slots run again, and each lost run counts with its full limit.

A session may also never end. That happens when Windows was still creating its process while the batch died. If code 10 lasts longer than the time limit of a run, find that process with certainty:

1. The message names the run. Open `index/<id>.json`, and copy its `session`.
2. List the processes with this id in their command line. On Windows: `Get-CimInstance Win32_Process | Where-Object CommandLine -like '*SESSION*' | Select-Object ProcessId, CreationDate, CommandLine`. On other systems: `pgrep -af SESSION`.
3. End only a `claude` process from this list, by its number. A process without the id is not from this run.

A dead run also leaves its two temporary folders. Its record names them under `folders`. Delete exactly these two, once the session has ended.

| Exit code | Meaning | What to do |
|---|---|---|
| 0 | Every slot is done or lost | Nothing |
| 1 or 2 | Nothing was started. The command was refused, or it was mistyped | Read the message |
| 3 | You asked it to stop | Give the same command to go on |
| 4 | The batch itself broke | Give the same command. If it breaks again, read the place in the code that it names |
| 5 | The next run could pass the cap | Give the same command with a higher cap, or leave it |
| 6 | The usage limit of the account is reached | Wait for the time that it prints. An earlier start is refused, unless you add `--limit-lifted` |
| 7 | The host could not sign in, or the account is on hold | Sign in, and give the same command |
| 8 | An arm lost more slots than the protocol allows, here or in the other output folder. This code comes before every other one | The maintainer decides. `--allow-lost N` then goes on, and each command needs it |
| 9 | Two runs in a row had trouble outside the session | Look at the cause, and give the same command |
| 10 | A session may still run and spend | Wait, and give the same command. If it does not end, see "If the batch was killed" above |
| 11 | A run was refused before it began, such as after an update of the host | Put back what differs. `--claude` can name the frozen version of the host |
| 12 | An attempt cannot be sorted, or its claim, its record and its files do not fit together | See the next section |

After every code above 2, the finished runs are kept.

### When someone must look

Code 12 names one attempt by its claim, such as `3f0c….1`, and says what is wrong. The batch starts nothing until that is settled. Never move the attempt away, because its cost would then be forgotten.

1. **Put back what is missing,** from the recycle bin or a backup.
2. **If the claim is gone, write it again.** Without its claim, an attempt cannot be settled, because it would be forgotten as soon as its record is lost too. A claim is a small text file in `index/claims/` that holds the `id` of the run.
   - If the record is still there, the name is its `slot` and its `attempt`, with a point between them.
   - If only the events are left, find the `id` in `index/attempts.csv`. The column `claim` gives the name.
   - If that list does not name the run either, nobody can say which slot it was. Then the batch cannot go on in this folder, and the maintainer decides.
3. **If something else is lost for good, the maintainer settles the attempt.** Create an empty file beside the claim, with the name of the claim and one more ending:
   - `.outside` if the cause lay outside the session. The slot then runs again, if it has an attempt left.
   - `.session` if the session itself failed. The slot is then lost.

A settled attempt stays in the list with its charge. Without a record, that is the full limit or the largest amount in its events. The file has no effect on an attempt that the script can sort itself.

A claim without a record and without any file most likely belongs to a batch that was killed in the moment before a launch. Then `.outside` is right.

### How many runs at the same time

`--parallel` sets the number, and 3 is the default and the recommendation.

- A killed batch loses the runs that go on. With three, that is at most three attempts, and three limits of two dollars each.
- The cap holds back the full limit of each run that goes on, so more runs need more room under it.
- Five sessions at the same time worked in trials. More than that was never tried.

Keep the computer awake while a batch runs.

## The test of starting

```
python run_batch.py hash REQUESTS > requests-hashes.json
python run_starts.py run REQUESTS OUTPUT_FOLDER --frozen freeze.json --hashes requests-hashes.json --cap DOLLARS --other FOLDER
```

`REQUESTS` holds one folder for each of the two writers, with `note.md` and `requests.json`. Each writer gives 15 requests for each list, and `arms.json` says how many of each kind. Anything else is refused without `--partial`. A request that begins with `/` or `-` is refused, and the whole test with it, because the host would take it for a command or an option. Give this test an output folder of its own. The cap, the repeats, the stops and the exit codes are those of the batch. Each list counts as an arm, so more than two lost sessions in a list stop the work. `--other` names the output folder of the arms.

- **The plugin.** Each session loads the whole plugin under its real name. A description of more than 155 characters is cut there, and gets "…". A shorter one stays as it is, because a host shows it in full.
- **What counts.** A start is a call of the Skill tool for `check`, with or without the plugin's name. The call must come from the session itself, after a sound first event, and before the result, a second first event or any fault in the events. A call that the host answers with "Unknown skill" ran nothing, and it is no start, even if that answer lacks its line end. Any other start is final. If the money, the time or the connection ends after it, the session still counts as a start. A broken rule or a wrong setup does not count.
- **One observation.** The runner saves the calls in the record under `skills_called`. The repeat rule and the report both read them there, and nothing reads the events a second time.
- **Two reasons of the judge do not apply here.** A session that starts no skill need not read the rules page. It may also call each skill that its host lists.
- **No early stop.** A session that started `check` runs to its end. A stopped session would report no cost, and the cap would then count its full limit.

**The screen shows no result.** It shows how many sessions are finished, and what all of them cost together. It names no list, no end of a session and no call. A stop for lost slots says only `starts`. No command shows the counts, because only the report may open them.

The files in `index` do show them, `attempts.csv` included. Open that folder only when a stop asks for it.

## What the runner cannot guarantee

- **The runner is not the barrier.** The host's `--restricted` mode confines the file tools. The runner checks the events afterwards.
- **It trusts the event stream.** Anything that the host loads or reads without an event is invisible here.
- **The first event does not show everything.** It lists no instruction file, no effort level and no second model. The usage in the result should name a second model that took part, but no trial has shown one.
- **Something is left in a clean session.** The host's system prompt stays. The host also tells the model about the account and the spending limit.
- **The reply is the last text only.** Text that the model wrote before its last tool call is in the events, and not in the output.
- **Blinding is partial.** The marks and reply forms of the skills are recognisable, whatever the words say.
- **Each run saves no conversation, except a two-step run.** The second step has to resume it, so the host keeps it on this computer.
- **Hashes identify files, not behaviour.** The model behind a name can still change.
- **Files can be lost in a way that nobody sees.** If someone removes the claim, the record and every file of an attempt, nothing is left to notice. If only its events or its output are left, and `index/attempts.csv` does not name the run, nobody can say which slot it was. A batch then stops. But `run_case.py` alone cannot tell, and it could give the number of that attempt again.
- **The forms of some host errors were never seen live.** The stop for the usage limit follows the host's documentation. If it looks different, two such failures in a row still stop the batch with code 9.
- **The lock and the check for a live session were tried on Windows only.** Other systems use a file lock that no trial has shown yet.

## The self-tests

```
python selftest.py
python selftest_batch.py
```

Each one puts a small stand-in in place of `claude`, so it calls no model and costs nothing. It prints each result as it comes. It ends within a minute, even when a child process hangs. Exit code 1 means that a check failed or did not finish. A sandbox may deny a new folder in the temporary folder, or a child process. Then no check runs, and one line says so.

The second one also kills a batch, takes away costs, records and outputs, plays a usage limit, starts two batches at once and changes the freeze in the middle. It reads every reason that `judge.py` and `run_case.py` can give, and fails if one is missing in the table of causes.
