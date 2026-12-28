# The case runner

`run_case.py` runs one case in one arm, one time. It needs Python 3.11 or later, the standard library and a signed-in `claude` command. It was tried with Claude Code 2.1.358 on Windows.

The settings in `arms.json` are provisional until they are frozen.

| File | What it does |
|---|---|
| `run_case.py` | Prepares one run, starts its sessions and writes the record |
| `judge.py` | Decides from the event stream whether a run may be graded |
| `arms.json` | Holds every setting: arms, prompts, model, limits and isolation |
| `freeze.py` | Prints the hashes of the files that you name, and the version of the host |
| `selftest.py` | Tests the runner without calling a model |

## The layout of a case

A case is one folder that holds exactly two entries.

| Part | Entries | What they are |
|---|---|---|
| Part 1: check a finished answer | `answer.md` and `sources/` | The AI answer to check, and the files behind it |
| Part 2: write a document | `task.md` and `sources/` | The writing task, and the material for it |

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

Every part 1 arm gets the same two sentences about where the answer and its sources are. The two skills also get `--no-web`.

A step in `arms.json` has a `prompt`. Two more fields are optional:

- `skill` names the skill that the prompt starts. Only such a step loads the plugin copy.
- `makes` names the document that the step must leave behind. The file must not exist before the step.

So the `workflow` arm writes its draft without the plugin, as the `ordinary` arm does. The second step resumes the conversation and loads the plugin. It starts only when the first step was sound, left a draft that is not blank, and gave its cost.

The runner keeps the exact bytes of the draft. After the second step it records two facts under `draft`. One is whether the original changed. The other is whether the copy still holds the same text once its marks and its last section are taken away. A difference never keeps a run out of grading, because it is a result.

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

The same case folder name, arm and run number start only once in one output folder. A failed run is therefore never repeated unless you pass `--repeat`.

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

The runner writes the record before the first session starts, with the state `started`. It replaces the record in one move after that. A record that still says `started` belongs to a run that is going on, or to a runner that died. Its cost is then unknown.

### The fields of a record

| Field | Meaning |
|---|---|
| `id` | A random name for this run. The output file has the same name |
| `slot`, `attempt` | The slot is a hash of the case name, the arm and the run number. `attempt` counts from 1, and `--repeat` raises it |
| `case`, `arm`, `part`, `run` | What was run. `case` is the name of the case folder |
| `state` | How the run ended. See the next table |
| `error` | Why the state is not `ok`, when `steps` does not show it |
| `void`, `void_reasons` | Whether the judge keeps the run out of grading, and every reason |
| `output` | The path of the output for grading, or `null` when there is none |
| `started`, `seconds` | The start in UTC, and the length of the run |
| `model`, `effort`, `limit_usd`, `timeout_seconds` | The settings in force, after any option |
| `cost_usd` | The cost of the whole run, or `null` when the host did not give it |
| `cost_at_least_usd` | The part of the cost that is known. It equals `cost_usd` when that is known |
| `over_limit_usd` | How far the known cost passed the limit |
| `tokens` | The usage of the whole conversation, or `null` when it is unknown |
| `steps` | For each step: its state, `void`, skill, exit code, the ending that the host gave, turns, and the total cost so far |
| `refused_calls` | The tools of the calls that the host refused |
| `skills_called` | The skills that the model started itself. A skill in the prompt is not listed |
| `draft` | The two facts about the draft, for a two-step run |
| `names_found` | Words in the output that could tell a grader the arm. It is a flag, and it removes nothing |
| `left_running` | `true` when a session could not be stopped. It may still spend, so a batch must stop here |
| `host_version` | The version that `claude --version` gave |
| `config_sha256`, `runner_sha256` | Hashes of `arms.json`, `run_case.py` and `judge.py`, as they were used |
| `plugin_sha256`, `case_sha256` | Hashes of the plugin copy and the case copy, taken before the session |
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

**The stream.** Each line must be readable JSON. The stream must begin with its only first event and end with its only result. Every call needs exactly one answer. An event of an unknown kind voids the run, and so does a hook event. One kind is allowed that no trial has shown yet: the notice that the host repeats a failed request.

**The first event.** It must show the expected model, permission mode, tools, working folder, extra folders, host version and output style. The plugins with their paths, the skills and the conversation id must match exactly. No MCP server may appear.

**The calls.**

- The session called a tool that the arm does not have, even if the call was refused.
- A file tool used or reported a path outside the case copy and the plugin copy. A pattern counts by where it can lead.
- A call lacks a field that the judge needs.
- The session called a skill that its own plugin copy does not hold.
- A step with a plugin did not read the rules page.

**What is left.** The session changed its inputs or its plugin copy. The usage names a second model. The result gives no usable cost.

An outside call is excused only when the stream shows that the host refused it and did not run it. An error alone is no excuse, because an error can follow a read. A failed read inside the folders is normal, and it voids nothing.

A new Claude Code version may add a built-in plugin or skill. Every run is then void until the list in `arms.json` is updated.

Compare the number of void runs in each arm before you compare results. An arm that is often void loses runs that may not be typical.

## Money and time

- The host counts the cost of the whole conversation, so the second step reports the total of both.
- The host applies a limit to the new session only. So the second step gets the limit minus the cost so far.
- The host checks the limit between model calls, so a run can pass it by the price of one call. A run that finished anyway still counts, and the record shows the overrun.
- A missing cost is unknown, and it is never zero. A session that was stopped has no reported cost.
- One clock covers all steps. No step starts after the deadline, and stopping a session takes about a minute at most.

## What the runner cannot guarantee

- **The runner is not the barrier.** The host's `--restricted` mode confines the file tools. The runner checks the events afterwards.
- **It trusts the event stream.** Anything that the host loads or reads without an event is invisible here.
- **The first event does not show everything.** It lists no instruction file, no effort level and no second model. The usage in the result should name a second model that took part, but no trial has shown one.
- **Something is left in a clean session.** The host's system prompt stays. The host also tells the model about the account and the spending limit.
- **The reply is the last text only.** Text that the model wrote before its last tool call is in the events, and not in the output.
- **Blinding is partial.** The marks and reply forms of the skills are recognisable, whatever the words say.
- **Each run saves no conversation, except a two-step run.** The second step has to resume it, so the host keeps it on this computer.
- **Hashes identify files, not behaviour.** The model behind a name can still change.

## The self-test

```
python selftest.py
```

It puts a small stand-in in place of `claude`, so it calls no model and costs nothing. It prints each result as it comes. It ends within a minute, even when a child process hangs. Exit code 1 means that a check failed or did not finish.
