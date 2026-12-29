# The small test: `check` against the plain prompt

[The rules](bars.md) say what this test asks, and what each result means. This page says how to run it. One command, `small.py`, does every step. It uses the scripts of [the runner](../runner/README.md) and of [the grading](../grading/README.md), with the settings in `plan.json`.

| File | What it does |
|---|---|
| `bars.md` | Holds the bars, the readings and the recommendations |
| `plan.json` | Holds the settings: two arms, 12 cases, one reply for each |
| `small.py` | Runs each step, and computes the results |
| `selftest_small.py` | Tests all of it without a model |

It needs what the full test needs: Python 3.11 or later, and signed-in `claude` and `codex` commands in the pinned versions. The three folders for the cases, the keys and the runs stay apart, as the page of the grading says.

## The order of use

| Step | Command: `python small.py ...` | An agent may run it | What the screen shows |
|---|---|---|---|
| 1. Check the form of the cases | `cases CASES KEYS --author a`, then `b` | Yes | Counts, case names, claim numbers and broken rules |
| 2. Have each share checked | `review a CASES KEYS --frozen FILE`, and `review b CASES KEYS --frozen FILE --cap DOLLARS` | Yes | Case names, claim numbers and rule names |
| 3. Write the lists of hashes | `cases CASES KEYS --write-hashes FILE` | Yes | The same as in step 1 |
| 4. Run the arms | `run CASES OUT --frozen FILE --hashes FILE --cap DOLLARS` | Yes | Counts and costs |
| 5. Make the neutral copies | `handover CASES KEYS OUT --frozen FILE --hashes FILE` | Yes | Three counts |
| 6. Grade | `grade KEYS OUT --frozen FILE --codex-home FOLDER` | Yes | Counts, and how many rules of which sort an answer broke |
| 7. The check of 15 marks | `marks KEYS OUT` | No | **Text of up to 15 replies**, and the grader's marks at the end |
| 8. Only if more than 2 of 15 differ | `redo KEYS OUT` | No | **Text of the replies**, one after another |
| 9. The statuses | `statuses KEYS OUT` | No | **The 12 replies of `check`** |
| 10. Compute the results | `score KEYS OUT --frozen FILE --report FILE` | Yes | One line. The results stand in the report |

- **Each step goes on after a stop.** Give the same command again. An exit code above 2 is explained on the page of the runner for step 4, and on the page of the grading for every other step.
- **The answers in step 9** are letters, such as `h` for High. Two letters give two statuses, and `n` gives none. After five claims the script shows what you typed, and you can type it again. It saves one reply at a time.
- **No step takes another one's place.** Step 9 refuses until steps 7 and 8 are done, and step 10 until step 9 is.
- **Use only this command for the small test.** The scripts of the full test read other settings, and they refuse this folder of runs.

## The freeze

The freeze file must hold every file that a step uses. Besides the files that the runner names, these are `bars.md`, `plan.json` and `small.py` in this folder. A missing one is named, and the step is refused.

## Check the scripts

```
python selftest_small.py
```

It takes a few seconds and spends nothing. Run it alone, because the other self-tests can slow it down.
