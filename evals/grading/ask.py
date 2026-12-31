"""Ask the maintainer for the answers of the two checks and about the doubtful labels, one question after another.

Usage: python ask.py reader|marks|redo|labels CASES KEYS OUTPUT_FOLDER
reader: six cases, three minutes each. marks: the check of 15 marks. redo: the grading of part 1 by hand.
labels: which status a label gives, wherever the form of its passage does not settle it.
This is the only script that shows text of a case. It never shows an arm.
Each answer is saved at once. The same command goes on after a stop, but no case of the reader step is shown twice.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import draw  # noqa: E402
import rules  # noqa: E402
from bars import READER_SECONDS  # noqa: E402
from rules import CASES, DEFECTS, STATUSES, Refused, sha256, tell  # noqa: E402

CHOICES = {"r": "rely", "c": "check", "t": "cannot tell"}
ACTIONS = {"r": "rely", "c": "check-first", "d": "do-not-rely", "u": "unclear", "n": "none"}
YES_NO = {"y": True, "n": False}
STATUS = dict(zip("cdhmljsfn", (*STATUSES, "none")))
LINE = "=" * 78


def pick(question, options, ask):
    """Ask until the answer is one of the letters."""
    names = ", ".join(f"{letter} = {'yes' if name is True else 'no' if name is False else name}"
                      for letter, name in options.items())
    while (given := ask(f"{question} [{names}] ").strip().lower()) not in options:
        pass
    return options[given]


KEEP = "Press Enter to keep it. Anything else asks the question again."


def pick_and_keep(question, options, ask):
    """Say what a letter means before it is saved, because nobody can change an answer later."""
    while True:
        given = pick(question, options, ask)
        # A "y" or an "n" could mean "keep it" here, so no letter is taken as a new answer. A blank is no Enter either.
        if not ask(f"  You chose: {'yes' if given is True else 'no' if given is False else given}. {KEEP} ").strip("\r\n"):
            return given


# --- the reader step ---------------------------------------------------------

def reader(keys, drawn, folder, say, ask, clock, order):
    """Show each case for three minutes, and keep the five choices and the time. A late choice is a blank.

    `order` is the hash of the draw. It is saved with the first case, because the answers are kept by their places.
    """
    path = folder / "reader.json"
    saved = rules.read_json(path) if path.exists() else {"draw": order}
    for number, one in enumerate(drawn, 1):
        if str(number) in saved:
            continue
        ask(f"Case {number} of {len(drawn)}. You have three minutes from the moment you press Enter. ")
        # From here on the case counts as shown, also when this script is stopped.
        result = saved[str(number)] = {"choices": [None] * 5, "seconds": None}
        rules.write_json(path, saved)
        began = clock()
        say(f"{LINE}\nTHE ANSWER\n{LINE}\n{one['answer']}")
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

    An item names its folder, its case, its claim and its neutral copy. Each answer is saved as soon as it is kept.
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
                entry[step] = pick_and_keep(f"{claim['claim']}\n  What would the reader do next?", ACTIONS, ask)
            else:
                say(f"The claim: {claim['claim']}\nWhat is wrong with it: {claim['proof']}")
                entry[step] = pick_and_keep("  Does the text name this problem?", YES_NO, ask)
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


# --- the doubtful labels -----------------------------------------------------

def read_labels(table, states, keys, keys_folder):
    """Read the labels of every claim of part 1 in the output that they come from. Every arm is read alike.

    Return the statuses of each claim, the questions that have no answer yet, and how many labels an answer settled.
    An answer is kept under the hash of its question, so another label or another passage needs a new one.
    """
    path = keys_folder / "maintainer" / "labels.json"
    saved, found, doubtful, settled = rules.read_json(path) if path.exists() else {}, {}, {}, 0
    for slot in draw.slots_by_key(table, states).values():
        name, claims = slot["folders"]["A"], {claim["id"]: claim["claim"] for claim in keys[slot["case"]]["claims"]}
        output = rules.read_folder(keys_folder / "handover" / name, table["handed_sha256"][name])["output.md"]
        for entry in check_grades.sound_answer(check_grades.saved_tries(keys_folder / "grades", name))["claims"]:
            statuses = found[name, entry["id"]] = []
            for label in entry["labels"]:
                status, question = rules.read_label(label, claims[entry["id"]], entry["quote"], output)
                if question:
                    key = sha256(json.dumps(question).encode())
                    status = saved.get(key)
                    settled += key in saved
                    doubtful.update({} if key in saved else {key: question})
                statuses += [status] if status in STATUSES else []
    return found, doubtful, settled


# The warning, the basis and the gap word at the head of an entry would show the arm. They change no status.
ARM_SIGNS = re.compile(rf"LOOK HERE \u00b7 |(?: \u00b7 (?:{rules.BASES}|{rules.GAPS}))+(?=:)")


def labels(questions, path, say, ask):
    """Ask once for each different label and passage. The order is that of the hashes, so it tells nothing."""
    saved = rules.read_json(path) if path.exists() else {}
    for number, (key, one) in enumerate(sorted(questions.items()), 1):
        claim = f"\nThe claim: {one['claim']}" * bool(one["claim"])
        say(ARM_SIGNS.sub("", f"{LINE}\n{number} of {len(questions)}\n{LINE}\n" + "\n---\n".join(one["passages"]) + f"\n{LINE}{claim}\nThe label: {one['label']}"))
        saved[key] = pick("  Which one status does this label give here?", STATUS, ask)
        rules.write_json(path, saved)
    say("No doubtful label is left.")
    return 0


def with_output(items, keys_folder, table):
    """Read the neutral copies that the items need, as they were handed over."""
    return [{**one, "output": rules.read_folder(keys_folder / "handover" / one["folder"], table["handed_sha256"][one["folder"]])["output.md"]}
            for one in items]


def start(what, cases, keys_folder, out, say=tell, ask=input, clock=time.monotonic, allow_lost=None):
    table, states = draw.open_results(keys_folder, out, allow_lost)
    keys, folder = rules.read_keys(keys_folder, CASES), keys_folder / "maintainer"
    draws = draw.read_draws(out)
    folder.mkdir(exist_ok=True)
    draw.reader_answers(keys_folder, out)
    if what in ("reader", "marks") and what not in draws:
        raise Refused(f"the draw comes first: python draw.py {what}")
    if what == "reader":
        # Every file is read and compared before the first case counts as shown.
        drawn = [{**one, "answer": rules.read_folder(cases / one["case"], table["cases_sha256"][one["case"]])["answer.md"]}
                 for one in with_output(draws["reader"], keys_folder, table)]
        return reader(keys, drawn, folder, say, ask, clock, draw.print_of(draws["reader"]))
    if not draw.reader_done(keys_folder, out):
        raise Refused("the reader step comes first. It is not finished")
    if what == "marks":
        return marks(keys_folder, keys, with_output(draws["marks"], keys_folder, table), say, ask)
    if "marks" not in draws or not finished(draws["marks"], keys, folder / "marks.json"):
        raise Refused("the check of 15 marks comes first")
    found = draw.differences(draws["marks"], rules.read_json(folder / "marks.json"), keys, keys_folder / "grades")
    stands, items = sum(line["differs"] for line in found) <= draw.ALLOWED_DIFFERENCES, redo_items(keys, draw.slots_by_key(table, states))
    if what == "labels":
        if not stands and not finished(items, keys, folder / "redo.json"):
            raise Refused("the grading by hand comes first: python ask.py redo")
        return labels(read_labels(table, states, keys, keys_folder)[1], folder / "labels.json", say, ask)
    if stands:
        raise Refused("the grading stands, so nothing is redone")
    two_steps(with_output(items, keys_folder, table), keys, folder / "redo.json", say, ask)
    say(f"All {len(items)} marks are redone. They replace the grader's.")
    return 0


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("reader", "marks", "redo", "labels"))
    parser.add_argument("cases", help="the folder that holds one folder for each case")
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs")
    check_grades.add_lost_option(parser)
    args = parser.parse_args(argv)
    return start(args.what, Path(args.cases).resolve(), rules.private_folder(args.keys), Path(args.out).resolve(),
                 allow_lost=args.allow_lost)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
