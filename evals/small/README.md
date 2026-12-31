# The small test: `check` against the plain prompt

[The rules](bars.md) say what this test asks, and what each result means. This page says how to run it. One command, `small.py`, does every step. It uses the scripts of [the runner](../runner/README.md) and of [the grading](../grading/README.md), with the settings in `plan.json`.

| File | What it does |
|---|---|
| `bars.md` | Holds the bars, the readings and the recommendations |
| `plan.json` | Holds the settings: two arms, 12 cases, one reply for each, and the round |
| `grader-prompt.md` | Is the grader prompt of the full test, without the labels and the part about documents |
| `small.py` | Runs each step, and computes the results |
| `selftest_small.py` | Tests all of it without a model |

It needs what the full test needs: Python 3.11 or later, and signed-in `claude` and `codex` commands in the pinned versions. The `codex` sessions need a separate home folder with its own sign-in, as the page of the grading says. Steps 2 and 7 refuse to start without it. They also refuse a blank value, the ordinary folder, and the folder that `CODEX_HOME` names in the same window.

## Before the first step

1. **The maintainer approves the pass marks and names the person for step 9.** That can be the maintainer, who has seen nine of the proofs by then.
2. **Freeze, before any case is written.** Run these from the root of the repository, because the printed paths start there. The third command compares the file with everything that the later steps need.

   ```
   python evals/small/small.py files
   python evals/runner/freeze.py FILE... > FREEZE_FILE
   python evals/small/small.py files --frozen FREEZE_FILE
   ```

3. **Make three new folders outside the repository:** for the cases, for the keys and for the runs. None lies inside another. The freeze file, the list of hashes and the report get paths of their own, outside the folders for the cases and the keys.
4. **Start the two authors.** Author A is a new Claude session and gets cases `a-1` to `a-6`. Author B is a new Codex session and gets `b-1` to `b-6`. Each gets [the case brief](../case-brief.md), the words "part 1 only", and the paths for its own cases and keys.

## The order of use

| Step | Command: `python small.py ...` | An agent may run it | What the screen shows |
|---|---|---|---|
| 1. Check the form of the cases | `cases CASES KEYS --author a`, then `b` | Yes | Counts, case names, claim numbers and broken rules |
| 2. Have each share checked | `review a CASES KEYS --frozen FILE --codex-home FOLDER`, and `review b CASES KEYS --frozen FILE --cap DOLLARS` | Yes | Case names, claim numbers and rule names |
| 3. Give each author the corrections, once | None. The author gets the name of `checks/corrections-a.json` or `corrections-b.json` in the keys folder, and corrects its own files. Then repeat step 1. No script can tell whether an author did it | Yes, without opening the file | Nothing |
| 4. Write the lists of hashes | `cases CASES KEYS --write-hashes FILE` | Yes | The same as in step 1 |
| 5. Run the arms | `run CASES OUT --frozen FILE --hashes FILE --cap DOLLARS` | Yes | Counts and costs for each arm |
| 6. Make the neutral copies | `handover CASES KEYS OUT --frozen FILE --hashes FILE` | Yes | Three counts |
| 7. Grade | `grade KEYS OUT --frozen FILE --codex-home FOLDER` | Yes | Counts, and how many rules of which sort an answer broke |
| 8. The check of 15 marks | `marks KEYS OUT --frozen FILE` | No | **Text of up to 15 replies**, and how many marks differ |
| 9. Only if more than 2 of 15 differ | `redo KEYS OUT --frozen FILE` | No | **Text of the replies**, one after another |
| 10. The statuses | `statuses KEYS OUT --frozen FILE` | No | **The replies of `check`**, at most 12 |
| 11. Compute the results | `score KEYS OUT --frozen FILE --report FILE` | Yes | One line. The results stand in the report |

- **Each step goes on after a stop.** Give the same command again. An exit code above 2 is explained on the page of the runner for step 5, and on the page of the grading for every other step.
- **An answer that saw something else needs the maintainer's yes.** Steps 2 and 7 name what a session had in view that is not ours. In step 2 the corrections wait for that yes, and step 4 refuses without it. The same command with `--accept-start` gives it for the answers that are there.
- **A case that step 2 cannot get checked stops it with exit code 8.** That happens after two unusable answers about one case. The same command then stops again. If the maintainer wants to go on, the folder `checks/a` or `checks/b` is moved out of the keys folder and kept. The same command then checks that share from its beginning. For author b, the money that was spent no longer counts, so lower the cap by it. The line of the stop names the amount.
- **Keep steps 5 to 7 off the maintainer's screen until step 10 is done.** The screen of step 5 names the arms, and even a count of losses can show which arm lost a slot. An agent that runs them says only whether a step is finished, and what it cost. The one exception is a stop that needs the maintainer's decision.
- **Each arm may lose one slot,** and not two as in the full test. The exit code 8 of the pages above then means "more than one". If both slots of a case are lost, step 8 draws all 15 marks from the other cases.
- **Steps 8 and 9 follow the grader's rules.** Read "The reader's action" and "Task B" in [the grader prompt](grader-prompt.md) first. After each letter, the script says what you chose. Press Enter to keep it. Anything else asks the question again. An answer that you kept cannot be changed.
- **The answers in step 10** are letters, such as `h` for High. Two letters give two statuses, and `n` gives none. The screen says what counts. After five claims the script asks once more about each Confirmed and High. Then it shows what you typed, and you can type it again. It saves one reply at a time.
- **No step takes another one's place.** Step 4 refuses until both shares were checked under the same freeze file. Step 6 refuses the keys of another set of cases. Step 10 refuses until steps 8 and 9 are done, and step 11 until step 10 is.
- **Read the first part of the report first.** It lists the wrong or unproven claims that a reader would rely on. If the result is a pause, [the rules](bars.md) say what the maintainer does next.
- **If a key proves wrong after the first run,** add `--wrong-key a-3:claim:2` to step 11, once for each such claim. The report then also gives the counts without it. The bars do not change.
- **For the one repeat of the test,** go in this order: change the skill if the result says so, set `round` in `plan.json` to 2, freeze again, and only then have 12 new cases written. Use new folders for the cases, the keys and the runs. The report takes the round from the freeze, so nobody can choose it after the result.
- **Use only this command for the small test.** The scripts of the full test read other settings, and they refuse this folder of runs.

## The freeze

The freeze file must hold every file that a step uses, and the pages that say what to do after a stop. "Before the first step" shows how to make and compare it. A step that misses a file names it and is refused. Even a small correction to one of these pages then needs a new freeze, so read them before.

## Check the scripts

```
python selftest_small.py
```

It takes about 15 seconds and spends nothing. Run it alone, because the other self-tests can slow it down.
