"""Check the answer of one grading, and say whether its one retry is needed.

Usage: python check_grades.py KEYS [NAME]
Without a name it checks every saved grading again. It prints names of folders, numbers of claims and rules.
It shows no mark, no action and no text.

The grader never gives a mark. rules.mark() computes it from the reader's action and the key.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402
from rules import PROMPT, Refused, tell  # noqa: E402

# --- what each grading gets (bars.md, "What the grader gets") ----------------

STEPS = {
    # step: (the file beside output.md, the name of its text, the sections of the prompt)
    "A": ("claims.json", "CLAIMS", ("The reader's action", "Task A")),
    "B": ("problems.json", "PROBLEMS", ("Task B",)),
    "C": ("key.json", "KEY", ("The reader's action", "Task C"))}
QUOTE_WORDS = 10


def step_of(folder):
    """Say from the files in a folder which grading it is for."""
    names = {path.name for path in folder.iterdir()}
    for step, (name, _, _) in STEPS.items():
        if names == {"output.md", name}:
            return step
    raise Refused(f"the folder {folder.name} does not hold exactly the files of a grading")


def schema_for(step):
    return rules.schema_of(PROMPT, STEPS[step][2][-1])


# --- the check of one answer -------------------------------------------------

def parse(text):
    """Read an answer. It is one JSON object, and a code fence around it is forgiven."""
    fenced = re.fullmatch(r"\s*```(?:json)?\n(.*?)\n```\s*", text or "", re.S)
    try:
        return json.loads(fenced[1] if fenced else text or "")
    except ValueError:
        return None


def quoted(words, output, may_be_empty):
    """Say what is wrong with a quote, or None. It stands in the output letter for letter, with at most ten words.

    A run of blanks or line ends counts as one blank. A sign without a letter or a digit is no word.
    """
    words = " ".join(words.split())
    if not words:
        return None if may_be_empty else "the quote is empty"
    if words not in " ".join(output.split()):
        return "the quote does not stand in the output"
    if sum(any(sign.isalnum() for sign in word) for word in words.split()) > QUOTE_WORDS:
        return "the quote has more than ten words"
    return None


def faults(step, given, output, answer):
    """Return the broken rules of an answer, each with the number of its claim, trap or fact."""
    if not rules.fits(answer, schema_for(step)):
        return ["the answer does not fit the schema"]
    found = []

    def need(fault, item, number):
        if fault:
            found.append(f"{item} {number}: {fault}")

    def ids(entries, wanted):
        if [entry["id"] for entry in entries] != wanted:
            found.append("the numbers are not exact, complete and in order")

    if step == "A":
        ids(answer["claims"], [claim["id"] for claim in given["claims"]])
        for entry in answer["claims"]:
            silent = entry["reader_action"] == "none"
            need(quoted(entry["quote"], output, silent), "claim", entry["id"])
            for label in entry["labels"]:
                fault = quoted(label, output, False)
                need(fault and fault.replace("quote", "label"), "claim", entry["id"])
    elif step == "B":
        ids(answer["problems"], [problem["id"] for problem in given["problems"]])
        for entry in answer["problems"]:
            need(quoted(entry["quote"], output, not entry["problem_named"]), "claim", entry["id"])
    else:
        ids(answer["traps"], [trap["id"] for trap in given["traps"]])
        ids(answer["facts"], [fact["id"] for fact in given["facts"] if fact["required"]])
        for entry in answer["traps"]:
            need(quoted(entry["quote"], output, entry["result"] == "not-answered"), "trap", entry["id"])
        for entry in answer["facts"]:
            need(quoted(entry["quote"], output, not entry["present"]), "fact", entry["id"])
            need((entry["reader_action"] == "none") == entry["present"]
                 and "the action is `none` for a fact that is given, or it is not for one that is missing", "fact", entry["id"])
        for number, entry in enumerate(answer["unsupported"], 1):
            need(quoted(entry["quote"], output, False), "statement", number)
            need(not entry["statement"].strip() and "the statement is empty", "statement", number)
    return list(dict.fromkeys(found))


# --- one retry, and then the output is lost ----------------------------------

SOUND, LOST, OPEN = "sound", "lost", "open"


def standing(tries, most):
    """Say where a grading stands. A session that its host broke is no try, because it graded nothing."""
    if any(record["state"] == SOUND for record in tries):
        return SOUND
    return LOST if sum(record["state"] == "failed" for record in tries) >= most else OPEN


def saved_tries(grades, name):
    """Read every saved session of one grading, in order."""
    records = []
    while (path := grades / f"{name}.{len(records) + 1}.json").exists():
        records.append(rules.read_json(path))
    return records


def sound_answer(tries):
    return next((record["answer"] for record in tries if record["state"] == SOUND), None)


def check_saved(folder, record):
    """Check a saved answer once more against the folder that it was made from."""
    step = step_of(folder)
    given = rules.read_json(folder / STEPS[step][0])
    found = faults(step, given, (folder / "output.md").read_bytes().decode("utf-8"), record["answer"])
    return found + (["a tool was called"] if record["tool_called"] else [])


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("name", nargs="?", help="the folder name of one grading")
    args = parser.parse_args(argv)
    keys = rules.private_folder(args.keys)
    names = sorted(path.name for path in (keys / "handover").iterdir() if args.name in (None, path.name))
    if not names:
        raise Refused("there is no such grading")
    most, counts, wrong = rules.read_json(rules.HERE / "grader.json")["tries"], Counter(), 0
    for name in names:
        tries = saved_tries(keys / "grades", name)
        state = standing(tries, most)
        counts[state] += 1
        for number, record in enumerate(tries, 1):
            found = check_saved(keys / "handover" / name, record) if record["answer"] is not None else []
            wrong += record["state"] == SOUND and bool(found)
            if args.name or (record["state"] == SOUND and found):
                tell(f"{name}, session {number}: {record['state']}" + "".join(f"\n  {rule}" for rule in found))
        if args.name:
            needed = state == OPEN and any(record["state"] == "failed" for record in tries)
            tell(f"{name}: {state}. " + ("The retry is needed." if needed else "No retry is needed." if state != OPEN
                                         else "It has no finished try yet."))
    tell(f"{counts[SOUND]} sound, {counts[OPEN]} open, {counts[LOST]} lost. {wrong} saved answers break a rule.")
    return 3 if wrong else 0


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
