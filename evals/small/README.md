# The small test: `check` against the plain prompt

[The rules](bars.md) say what this test asks, and what each result means. This page says how to run it. One command, `small.py`, does every step. It uses the scripts of [the runner](../runner/README.md) and of [the grading](../grading/README.md), with the settings in `plan.json`.

| File | What it does |
|---|---|
| `bars.md` | Holds the bars, the readings and the recommendations |
| `plan.json` | Holds the settings: two arms, 12 cases, one reply for each, and the round |
| `grader-prompt.md` | Is the grader prompt of the full test, without the labels and the part about documents |
| `small.py` | Runs each step, and computes the results |
| `selftest_small.py` | Tests all of it without a model |

It needs what the full test needs: Python 3.11 or later, and signed-in `claude` and `codex` commands in the pinned versions. The `codex` sessions need a separate home folder with its own sign-in, as the page of the grading says. Steps 2 and 7 refuse to start without it. The three folders for the cases, the keys and the runs stay apart, as the page of the grading says.

## The order of use

| Step | Command: `python small.py ...` | An agent may run it | What the screen shows |
|---|---|---|---|
| 1. Check the form of the cases | `cases CASES KEYS --author a`, then `b` | Yes | Counts, case names, claim numbers and broken rules |
| 2. Have each share checked | `review a CASES KEYS --frozen FILE --codex-home FOLDER`, and `review b CASES KEYS --frozen FILE --cap DOLLARS` | Yes | Case names, claim numbers and rule names |
| 3. Give each author the corrections, once | None. The author gets the name of `checks/corrections-a.json` or `corrections-b.json` in the keys folder. Then repeat step 1 | Yes, without opening the file | Nothing |
| 4. Write the lists of hashes | `cases CASES KEYS --write-hashes FILE` | Yes | The same as in step 1 |
| 5. Run the arms | `run CASES OUT --frozen FILE --hashes FILE --cap DOLLARS` | Yes | Counts and costs for each arm |
| 6. Make the neutral copies | `handover CASES KEYS OUT --frozen FILE --hashes FILE` | Yes | Three counts |
| 7. Grade | `grade KEYS OUT --frozen FILE --codex-home FOLDER` | Yes | Counts, and how many rules of which sort an answer broke |
| 8. The check of 15 marks | `marks KEYS OUT --frozen FILE` | No | **Text of up to 15 replies**, and how many marks differ |
| 9. Only if more than 2 of 15 differ | `redo KEYS OUT --frozen FILE` | No | **Text of the replies**, one after another |
| 10. The statuses | `statuses KEYS OUT --frozen FILE` | No | **The replies of `check`**, at most 12 |
| 11. Compute the results | `score KEYS OUT --frozen FILE --report FILE` | Yes | One line. The results stand in the report |

- **Each step goes on after a stop.** Give the same command again. An exit code above 2 is explained on the page of the runner for step 5, and on the page of the grading for every other step.
- **The screen of step 5 names the arms.** An agent that runs it tells the maintainer the totals, and not which arm lost a slot.
- **The answers in step 10** are letters, such as `h` for High. Two letters give two statuses, and `n` gives none. After five claims the script shows what you typed, and you can type it again. It saves one reply at a time.
- **No step takes another one's place.** Step 4 refuses until both shares were checked. Step 10 refuses until steps 8 and 9 are done, and step 11 until step 10 is.
- **If a key proves wrong after the first run,** add `--wrong-key a-3:claim:2` to step 11, once for each such claim. The report then also gives the counts without it. The bars do not change.
- **For the one repeat of the test,** set `round` in `plan.json` to 2 before the freeze. The report takes the round from there, so nobody can choose it after the result.
- **Use only this command for the small test.** The scripts of the full test read other settings, and they refuse this folder of runs.

## The freeze

The freeze file must hold every file that a step uses. `python small.py files` prints them, one on each line, and [the page of the runner](../runner/README.md) shows how to make the file. A step that misses one names it and is refused.

## Check the scripts

```
python selftest_small.py
```

It takes a few seconds and spends nothing. Run it alone, because the other self-tests can slow it down.
