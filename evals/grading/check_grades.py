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


# A grader copies the words that it sees. It may leave out bold type, or write another kind of quotation mark or dash.
TYPOGRAPHY = str.maketrans({**dict.fromkeys("*_`", ""), **dict.fromkeys("\u2018\u2019\u201a\u201b\u2039\u203a", "'"),
                            **dict.fromkeys("\u201c\u201d\u201e\u201f\u00ab\u00bb", '"'),
                            **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-")})


def quoted(words, output, may_be_empty, most=QUOTE_WORDS, exact=False):
    """Say what is wrong with a quote, or None. Its words stand in the output as they are, with a limit of words.

    The typography does not count, except with `exact`. A sign without a letter or a digit is no word.
    """
    if not exact:
        words, output = (words or "").translate(TYPOGRAPHY), output.translate(TYPOGRAPHY)
    words = rules.one_blank(words)
    if not words:
        return None if may_be_empty else "the quote is empty"
    if words not in rules.one_blank(output):
        return "the quote does not stand in the output"
    if sum(any(sign.isalnum() for sign in word) for word in words.split()) > most:
        return f"the quote has more than {most} words"
    return None


# A mark can stand inside a sentence, also over the end of a line. It is no word of the statement, so it goes before the two are compared.
MARK = re.compile(r"\s?\[C\d+:[^\]\n]*(?:\n[^\]\n]*)?\]")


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
            # The prompt of the small test asks for no labels.
            for label in entry.get("labels", ()):
                fault = quoted(label, output, False, exact=True)
                need(fault and fault.replace("quote", "label"), "claim", entry["id"])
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
            fault = quoted(without_marks(entry["statement"]), without_marks(output), False, STATEMENT_WORDS, exact=True)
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


# Every file that a session leaves beside the others: its record, its events, what its program wrote to the error stream,
# and a record that a dead script did not finish. Each one shows that its number was used.
RECORD, EVENTS, ERRORS, HALF = ".json", ".events.jsonl", ".events.stderr.txt", ".json.new"
SAVED = re.compile(rf"(.+)\.(\d+)({'|'.join(map(re.escape, (RECORD, EVENTS, ERRORS, HALF)))})")


def left_files(saved, name="*"):
    """Say which files the sessions left, by the name of the grading and the number of the session."""
    there = {}
    for path in saved.glob(f"{name}.*"):
        if found := SAVED.fullmatch(path.name):
            there.setdefault(found[1], {}).setdefault(int(found[2]), set()).add(found[3])
    return there


def misfit(saved, name, number):
    return Refused(f"the files of session {number} of {name} in {saved.name} do not fit together. README.md says how to go on")


def reconcile(saved):
    """Hold the files of every session in a folder of answers against each other. Refuse a gap, or a record or events that are gone.

    A file that is gone could hide a try and its money, and a new session must never take its number.
    Only a session that never began may lack events, because its record is written before it starts.
    """
    for name, tries in sorted(left_files(saved).items()):
        for number in range(1, max(tries) + 1):
            ends = tries.get(number, set())
            if RECORD not in ends or (EVENTS not in ends and (ERRORS in ends or rules.read_json(
                    saved / f"{name}.{number}.json")["state"] in (SOUND, "failed"))):
                raise misfit(saved, name, number)


def next_number(saved, name):
    """Give out the number of the next session. No file may show that this number, or a higher one, was used."""
    number, highest = len(saved_tries(saved, name)) + 1, max(left_files(saved, name).get(name, ()), default=0)
    if highest >= number:
        raise misfit(saved, name, number)
    return number


# --- what a session had in view ----------------------------------------------

LOOK, STATEMENTS, ACCEPTED = "clean-start", "statements", "accepted"
# The folders whose answers later steps use. The two checks of the cases are finished before anything is handed over.
USED_LATER = (*rules.ANSWERS.values(), STATEMENTS)


def judged_files(saved):
    """Return the content of every record of a session that judged something, by the name of its file. A first look judged nothing."""
    files = {path.name: path.read_bytes() for path in sorted(saved.glob(f"*{RECORD}"))
             if SAVED.fullmatch(path.name) and not path.name.startswith(f"{LOOK}.")}
    return {name: data for name, data in files.items() if json.loads(data)["state"] != "outside"}


def saw_more(record):
    """Say whether a session had something in view that is not ours. One that its host broke judged nothing."""
    return record["state"] != "outside" and bool(record.get("not_ours"))


def names_in_view(records):
    """Return what these sessions had in view that is not ours, by name."""
    return {name for record in records if saw_more(record) for name in record["not_ours"]}


def not_ours(saved):
    """Return the hash of every record in a folder of answers whose session had something in view that is not ours."""
    return {name: sha256(data) for name, data in judged_files(saved).items() if saw_more(json.loads(data))}


def accept(saved):
    """Save the maintainer's yes for exactly the records that are there now, and what they and the first looks had in view."""
    records = [rules.read_json(path) for path in saved.glob(f"*{RECORD}") if SAVED.fullmatch(path.name)]
    rules.write_json(saved / ACCEPTED, {"records": not_ours(saved), "seen": sorted(names_in_view(records))})


def accepted(saved):
    return rules.read_json(saved / ACCEPTED) if (saved / ACCEPTED).exists() else {"records": {}, "seen": []}


def without_yes(saved):
    """Count the records of such sessions that no yes covers. A record that changed needs a new one."""
    yes = accepted(saved)["records"]
    return sum(yes.get(name) != found for name, found in not_ours(saved).items())


def check_accepted(saved):
    """Refuse the answers of such sessions until the maintainer has accepted each one."""
    left = without_yes(saved)
    if left:
        raise Refused(f"{left} of the answers in the folder {saved.name} came from sessions that had something in view that is not ours. "
                      "The maintainer can accept them: the command that made them, once more, with --accept-start")


# --- too many lost slots (bars.md, "Attempts and lost slots") ----------------

# The small test sets this. It also uses the saved grading of a lost slot, so it always does both. Otherwise the order of the
# folder names, which is chance, would decide whether there is one.
GRADE_BOTH = False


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
    # The small test and the full one ask the grader for different answers, so neither goes on with the other's folders.
    if table.get("config_sha256") != sha256(rules.CONFIG.read_bytes()):
        raise Refused("the handover belongs to other settings. The small test and the full one have a command each")
    reconcile(saved)
    if (saved / "pins").exists() and rules.read_json(saved / "pins")["table_sha256"] != sha256(path.read_bytes()):
        raise Refused("the saved answers belong to another handover")
    return table, {name: standing(saved_tries(saved, name), most) for slot in table["slots"] for name in slot["folders"].values()}


def folders_of_test(keys_folder, out):
    """Return the two folders of the first test and of each registered replacement of a lost check, every pair once.

    The given folders may be any of them, because the table of a replacement names the first test.
    """
    mine, path = (Path(keys_folder).resolve(), Path(out).resolve()), out / rules.TABLES["investigate"]
    home = rules.read_json(path).get("replaces") if path.exists() else None
    first = tuple(Path(home[name]).resolve() for name in ("keys", "out")) if home else mine
    kept = rules.read_json(first[1] / rules.REPLACED) if (first[1] / rules.REPLACED).exists() else {}
    found = list(dict.fromkeys([first, *(tuple(Path(entry[name]).resolve() for name in ("keys", "out")) for entry in kept.values())]))
    if mine not in found:
        raise Refused("the first test does not name this replacement of a lost check. Make its handover again")
    for keys, folder in found:
        if (keys, folder) != mine and not ((keys / rules.FOLDERS["investigate"]).is_dir() and (folder / rules.TABLES["investigate"]).exists()):
            raise Refused("the folders of a replacement, or of the test that it belongs to, cannot be read")
    return found


def lost_everywhere(keys_folder, out):
    """Count the lost slots of each arm over all handovers of the test, however they were lost, with those of its replacements."""
    lost = Counter()
    for keys, folder in folders_of_test(keys_folder, out):
        for what, name in rules.TABLES.items():
            lost += lost_slots(*read_table(what, keys, folder)) if (folder / name).exists() else Counter()
    return lost


def clear(keys_folder, out, allow_lost=None, judging=None, yes=False):
    """The one clearance before every step after a handover. It counts the lost slots of the whole test.

    It also asks for the maintainer's yes to sessions that had something else in view. A command that judges names its
    own folder of answers with `judging`, because it stops by itself, and because the `yes` is given through it. That yes
    covers what is there now, and no later answer. It is saved before the other folders are looked at. Otherwise two folders could wait for each other.
    """
    allowed = check_lost(lost_everywhere(keys_folder, out), allow_lost)
    own = Path(keys_folder).resolve() / judging if judging else None
    if yes and own and own.is_dir():
        accept(own)
    for keys, _ in folders_of_test(keys_folder, out):
        for name in USED_LATER:
            if keys / name != own:
                check_accepted(keys / name)
    return allowed


def lost_beside(what, keys_folder, out):
    """Count the lost slots of the test without those of one handover. Its judging adds them while it goes on."""
    return lost_everywhere(keys_folder, out) - lost_slots(*read_table(what, keys_folder, out))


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
