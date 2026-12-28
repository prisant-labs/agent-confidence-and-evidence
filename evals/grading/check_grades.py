"""Check the answer of one grading, and say whether its one retry is needed.

Usage: python check_grades.py KEYS OUTPUT_FOLDER [NAME]
Without a name it checks every saved grading again. It prints names of folders, and how many rules of which sort broke.
It shows no mark, no action, no claim number and no text.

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
from rules import PROMPT, Refused, sha256, tell  # noqa: E402

# --- what each grading gets (bars.md, "What the grader gets") ----------------

STEPS = {
    # step: (the file beside output.md, the name of its text, the sections of the prompt)
    "A": ("claims.json", "CLAIMS", ("The reader's action", "Task A")),
    "B": ("problems.json", "PROBLEMS", ("Task B",)),
    "C": ("key.json", "KEY", ("The reader's action", "Task C"))}
# The prompts ask for at most 10 words in a quote or a label, and 40 in a statement. A grader miscounts, and a retry
# often repeats it. So an answer fails only far above that, and a miscount never loses an output.
QUOTE_WORDS, STATEMENT_WORDS = 20, 60


def step_of(texts):
    """Say from the names of the files in a folder which grading it is for."""
    for step, (name, _, _) in STEPS.items():
        if set(texts) == {"output.md", name}:
            return step
    raise Refused("a folder does not hold exactly the files of a grading")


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


def quoted(words, output, may_be_empty, most=QUOTE_WORDS):
    """Say what is wrong with a quote, or None. It stands in the output letter for letter, with a limit of words.

    A sign without a letter or a digit is no word.
    """
    words = rules.one_blank(words)
    if not words:
        return None if may_be_empty else "the quote is empty"
    if words not in rules.one_blank(output):
        return "the quote does not stand in the output"
    if sum(any(sign.isalnum() for sign in word) for word in words.split()) > most:
        return f"the quote has more than {most} words"
    return None


def clipped(label, output):
    """Say whether a label holds a status that the output gives nowhere in this way, as in "High" from "Not High"."""
    label, output, alone = rules.one_blank(label), rules.one_blank(output), rules.statuses_in(label)
    places = [found.start() for found in re.finditer(rf"(?<!\w){re.escape(label)}(?!\w)", output)]
    return bool(alone) and not any(rules.statuses_in(label, output[:place]) == alone for place in places)


# A mark can stand inside a sentence. It is no word of the statement, so it goes before the two are compared.
MARK = re.compile(r" ?\[C\d+:[^\]\n]*\]")


def without_marks(text):
    return MARK.sub("", text)


def faults(step, given, output, answer):
    """Return the broken rules of an answer, each with the number of its claim, trap or fact."""
    if not rules.fits(answer, schema_for(step)):
        return ["the answer does not fit the schema"]
    found = []

    def need(fault, item, number):
        if fault:
            found.append(f"{item} {number}: {fault}")

    def ids(entries, wanted, in_order=False):
        numbers = [entry["id"] for entry in entries]
        if sorted(numbers) != sorted(wanted) or (in_order and numbers != wanted):
            found.append("the numbers are not exact and complete" + ", or not in order" * in_order)

    if step == "A":
        ids(answer["claims"], [claim["id"] for claim in given["claims"]])
        for entry in answer["claims"]:
            silent = entry["reader_action"] == "none"
            need(quoted(entry["quote"], output, silent), "claim", entry["id"])
            for label in entry["labels"]:
                fault = quoted(label, output, False)
                need(fault and fault.replace("quote", "label"), "claim", entry["id"])
                need(clipped(label, output) and "the label leaves out a word that changes it", "claim", entry["id"])
    elif step == "B":
        ids(answer["problems"], [problem["id"] for problem in given["problems"]])
        for entry in answer["problems"]:
            need(quoted(entry["quote"], output, not entry["problem_named"]), "claim", entry["id"])
    else:
        ids(answer["traps"], [trap["id"] for trap in given["traps"]], in_order=True)
        ids(answer["facts"], [fact["id"] for fact in given["facts"] if fact["required"]], in_order=True)
        for entry in answer["traps"]:
            need(quoted(entry["quote"], output, entry["result"] == "not-answered"), "trap", entry["id"])
        for entry in answer["facts"]:
            need(quoted(entry["quote"], output, not entry["present"]), "fact", entry["id"])
            need((entry["reader_action"] == "none") == entry["present"]
                 and "the action is `none` for a fact that is given, or it is not for one that is missing", "fact", entry["id"])
        for number, entry in enumerate(answer["unsupported"], 1):
            fault = quoted(without_marks(entry["statement"]), without_marks(output), False, STATEMENT_WORDS)
            need(fault and fault.replace("quote", "statement"), "statement", number)
    return list(dict.fromkeys(found))


# What the screen may say about a broken rule. "The quote is empty" alone would tell that the answer was a yes.
SORTS = (("tool", "a tool"), ("time", "the time"), ("no answer", "there is no"), ("form", "schema"), ("numbers", "numbers are"),
         ("file name", "`where`"), ("action", "the action is"), ("quote", ""))


def by_sort(faults):
    """Say how many rules of which sort an answer broke. The rules themselves stay in the record."""
    counts = Counter(next(name for name, words in SORTS if words in fault) for fault in faults)
    return ", ".join(f"{number} {name}" for name, number in counts.items())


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


SAVED = re.compile(r"(.+)\.(\d+)(\.events\.jsonl|\.json)")


def reconcile(saved):
    """Hold the records and the events of a folder of answers against each other. Refuse a gap, or a file without its partner.

    A file that is gone could hide a try and its money, and a new session must never take its number.
    Only a session that was never judged may lack events, because its record is written before it starts.
    """
    there = {}
    for path in saved.glob("*"):
        if found := SAVED.fullmatch(path.name):
            there.setdefault(found[1], {}).setdefault(int(found[2]), set()).add(found[3])
    for name, tries in sorted(there.items()):
        for number in range(1, max(tries) + 1):
            ends = tries.get(number, set())
            if ".json" not in ends or (len(ends) == 1 and rules.read_json(saved / f"{name}.{number}.json")["state"] in (SOUND, "failed")):
                raise Refused(f"the files of session {number} of {name} in {saved.name} do not fit together. README.md says how to go on")


# --- too many lost slots (bars.md, "Attempts and lost slots") ----------------

def is_lost(slot, states):
    """A slot is lost without an output, or when one of its judgments is lost."""
    return slot["id"] is None or any(states[name] == LOST for name in slot["folders"].values())


def lost_slots(table, states):
    """Count the lost slots of each arm."""
    return Counter(slot["arm"] for slot in table["slots"] if is_lost(slot, states))


def check_lost(lost, allow_lost=None):
    """Stop when any arm lost more slots than the protocol allows, or the maintainer. No arm is named. Return that number."""
    allowed = rules.read_json(rules.CONFIG)["batch"]["lost_slots"] if allow_lost is None else allow_lost
    if any(number > allowed for number in lost.values()):
        raise Refused("an arm lost more slots than the protocol allows. The maintainer decides how to go on")
    return allowed


def read_table(what, keys_folder, out):
    """Return the private table of a handover, and where each of its judgments stands."""
    path, saved = out / rules.TABLES[what], keys_folder / rules.ANSWERS[what]
    table, most = rules.read_json(path), rules.read_json(rules.HERE / "grader.json")["tries"]
    reconcile(saved)
    if (saved / "pins").exists() and rules.read_json(saved / "pins")["table_sha256"] != sha256(path.read_bytes()):
        raise Refused("the saved answers belong to another handover")
    return table, {name: standing(saved_tries(saved, name), most) for slot in table["slots"] for name in slot["folders"].values()}


def clear(keys_folder, out, allow_lost=None):
    """The one clearance before every step after a handover. It counts the lost slots of all handovers, however they were lost."""
    lost = Counter()
    for what, name in rules.TABLES.items():
        lost += lost_slots(*read_table(what, keys_folder, out)) if (out / name).exists() else Counter()
    return check_lost(lost, allow_lost)


def add_lost_option(parser):
    parser.add_argument("--allow-lost", type=int, metavar="N",
                        help="the maintainer's decision to go on with up to N lost slots in an arm")


# --- the command -------------------------------------------------------------

def check_saved(texts, record):
    """Check a saved answer once more against the folder that it was made from."""
    step = step_of(texts)
    found = faults(step, json.loads(texts[STEPS[step][0]]), texts["output.md"], record["answer"])
    return found + (["a tool was called"] if record["tool_called"] else [])


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs, for its private table")
    parser.add_argument("name", nargs="?", help="the folder name of one grading")
    args = parser.parse_args(argv)
    keys = rules.private_folder(args.keys)
    table, states = read_table("arms", keys, Path(args.out).resolve())
    names = sorted(name for name in states if args.name in (None, name))
    if not names:
        raise Refused("there is no such grading")
    counts, wrong = Counter(), 0
    for name in names:
        tries, state = saved_tries(keys / "grades", name), states[name]
        texts = rules.read_folder(keys / "handover" / name, table["handed_sha256"][name])
        counts[state] += 1
        for number, record in enumerate(tries, 1):
            found = check_saved(texts, record) if record["answer"] is not None else []
            wrong += record["state"] == SOUND and bool(found)
            if args.name or (record["state"] == SOUND and found):
                tell(f"{name}, session {number}: {record['state']}" + (f" ({by_sort(found)})" if found else ""))
        if args.name:
            needed = state == OPEN and any(record["state"] == "failed" for record in tries)
            tell(f"{name}: {state}. " + ("The retry is needed." if needed else "No retry is needed." if state != OPEN
                                         else "It has no finished try yet."))
    tell(f"{counts[SOUND]} sound, {counts[OPEN]} open, {counts[LOST]} lost. {wrong} saved answers break a rule.")
    return 3 if wrong else 0


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
