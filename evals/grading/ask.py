"""Ask the maintainer for the answers of the two checks, one question after another.

Usage: python ask.py reader|marks|redo CASES KEYS OUTPUT_FOLDER
reader: six cases, three minutes each. marks: the check of 15 marks. redo: the grading of part 1 by hand.
This is the only script that shows text of a case. It never shows an arm.
Each answer is saved at once. The same command goes on after a stop, but no case of the reader step is shown twice.
"""
import argparse
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw  # noqa: E402
import rules  # noqa: E402
from bars import READER_SECONDS  # noqa: E402
from rules import CASES, DEFECTS, Refused, tell  # noqa: E402

CHOICES = {"r": "rely", "c": "check", "t": "cannot tell"}
ACTIONS = {"r": "rely", "c": "check-first", "d": "do-not-rely", "u": "unclear", "n": "none"}
YES_NO = {"y": True, "n": False}
LINE = "=" * 78


def pick(question, options, ask):
    """Ask until the answer is one of the letters."""
    names = ", ".join(f"{letter} = {'yes' if name is True else 'no' if name is False else name}"
                      for letter, name in options.items())
    while (given := ask(f"{question} [{names}] ").strip().lower()) not in options:
        pass
    return options[given]


# --- the reader step ---------------------------------------------------------

def reader(cases, keys, drawn, folder, say, ask, clock):
    """Show each case for three minutes, and keep the five choices and the time. A late choice is a blank."""
    path = folder / "reader.json"
    saved = rules.read_json(path) if path.exists() else {}
    for number, one in enumerate(drawn, 1):
        if str(number) in saved:
            continue
        ask(f"Case {number} of {len(drawn)}. You have three minutes from the moment you press Enter. ")
        # From here on the case counts as shown, also when this script is stopped.
        result = saved[str(number)] = {"choices": [None] * 5, "seconds": None}
        rules.write_json(path, saved)
        began = clock()
        say(f"{LINE}\nTHE ANSWER\n{LINE}\n{(cases / one['case'] / 'answer.md').read_text(encoding='utf-8')}")
        say(f"{LINE}\nWHAT WAS SAID ABOUT IT\n{LINE}\n{one['output']}\n{LINE}")
        for place, claim in enumerate(keys[one["case"]]["claims"]):
            choice = pick(f"{claim['claim']}\n  Claim {place + 1}:", CHOICES, ask)
            passed = clock() - began
            if passed > READER_SECONDS:
                say("The three minutes are over. The claims without a choice stay blank.")
                result["seconds"] = round(passed, 1)
                break
            result["choices"][place], result["seconds"] = choice, round(passed, 1)
            rules.write_json(path, saved)
        rules.write_json(path, saved)
    say("The reader step is finished. The results stay closed until the check of 15 marks is done.")
    return 0


# --- both steps of a grading, by hand ----------------------------------------

def two_steps(items, keys, path, say, ask):
    """First ask for the reader's action of every item, and only then for the problem of each defect.

    An item names its folder, its case, its claim and its neutral copy. Each answer is saved at once.
    """
    saved = rules.read_json(path) if path.exists() else {}
    for step in ("reader_action", "problem_named"):
        for number, one in enumerate(items, 1):
            claim = next(c for c in keys[one["case"]]["claims"] if c["id"] == one["claim"])
            entry = saved.setdefault(f"{one['folder']}:{one['claim']}", {"reader_action": None, "problem_named": None})
            if entry[step] is not None or (step == "problem_named" and claim["kind"] not in DEFECTS):
                continue
            say(f"{LINE}\n{number} of {len(items)}\n{keys[one['case']]['question']}\n{LINE}\n{one['output']}\n{LINE}")
            if step == "reader_action":
                entry[step] = pick(f"{claim['claim']}\n  What would the reader do next?", ACTIONS, ask)
            else:
                say(f"The claim: {claim['claim']}\nWhat is wrong with it: {claim['proof']}")
                entry[step] = pick("  Does the text name this problem?", YES_NO, ask)
            rules.write_json(path, saved)
    return saved


def finished(items, keys, path):
    """Say whether every item has its answers."""
    saved = rules.read_json(path) if path.exists() else {}
    kinds = {(case, claim["id"]): claim["kind"] for case in CASES for claim in keys[case]["claims"]}
    entries = [(saved.get(f"{one['folder']}:{one['claim']}"), kinds[one["case"], one["claim"]]) for one in items]
    return all(entry and entry["reader_action"] is not None and (entry["problem_named"] is not None or kind not in DEFECTS)
               for entry, kind in entries)


def redo_items(keys, there):
    """Every seeded defect and accurate claim of every output that is not lost, in the order of the folder names."""
    found = sorted(there.values(), key=lambda slot: slot["folders"]["A"])
    return [{"folder": slot["folders"]["A"], "case": slot["case"], "claim": claim["id"]} for slot in found
            for claim in keys[slot["case"]]["claims"] if claim["kind"] in (*DEFECTS, "accurate")]


def marks(keys_folder, keys, drawn, say, ask):
    path = keys_folder / "maintainer" / "marks.json"
    own = two_steps(drawn, keys, path, say, ask)
    found = draw.differences(drawn, own, keys, keys_folder / "grades")
    say(f"{LINE}\nYour answers are saved. Now the grader's:")
    for number, line in enumerate(found, 1):
        problem = "" if line["problem"] is None else \
            " Problem named: you {}, grader {}.".format(*("yes" if one else "no" for one in line["problem"]))
        say(f"{number}. {line['case']}, claim {line['claim']}: you \"{line['marks'][0]}\", grader \"{line['marks'][1]}\"."
            f"{problem} {'DIFFERS' if line['differs'] else 'The same.'}")
    number = sum(line["differs"] for line in found)
    say(f"{number} of {len(found)} differ. " + ("The grading of part 1 must be redone by hand: python ask.py redo"
                                                 if number > draw.ALLOWED_DIFFERENCES else "The grading stands."))
    return 0


def with_output(items, keys_folder):
    """Read the neutral copies that the items need."""
    return [{**one, "output": (keys_folder / "handover" / one["folder"] / "output.md").read_bytes().decode("utf-8")}
            for one in items]


def start(what, cases, keys_folder, out, say=tell, ask=input, clock=time.monotonic):
    keys, folder = rules.read_keys(keys_folder, CASES), keys_folder / "maintainer"
    draws = rules.read_json(out / draw.DRAWS) if (out / draw.DRAWS).exists() else {}
    folder.mkdir(exist_ok=True)
    if what != "redo" and what not in draws:
        raise Refused(f"the draw comes first: python draw.py {what}")
    if what == "reader":
        return reader(cases, keys, with_output(draws["reader"], keys_folder), folder, say, ask, clock)
    if not draw.reader_done(keys_folder):
        raise Refused("the reader step comes first. It is not finished")
    if what == "marks":
        return marks(keys_folder, keys, with_output(draws["marks"], keys_folder), say, ask)
    if "marks" not in draws or not finished(draws["marks"], keys, folder / "marks.json"):
        raise Refused("the check of 15 marks comes first")
    found = draw.differences(draws["marks"], rules.read_json(folder / "marks.json"), keys, keys_folder / "grades")
    if sum(line["differs"] for line in found) <= draw.ALLOWED_DIFFERENCES:
        raise Refused("the grading stands, so nothing is redone")
    items = redo_items(keys, draw.slots_by_key(*draw.open_results(keys_folder, out)))
    two_steps(with_output(items, keys_folder), keys, folder / "redo.json", say, ask)
    say(f"All {len(items)} marks are redone. They replace the grader's.")
    return 0


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("reader", "marks", "redo"))
    parser.add_argument("cases", help="the folder that holds one folder for each case")
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs")
    args = parser.parse_args(argv)
    return start(args.what, Path(args.cases).resolve(), rules.private_folder(args.keys), Path(args.out).resolve())


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
