"""The words and small rules of the protocol that several scripts of this folder share.

They follow evals/bars.md, evals/case-brief.md and evals/grader-prompt.md. The bars and the readings
stand in bars.py. Nothing here prints a word from a case, a key, an output or an answer.
"""
import json
import math
import os
import re
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "evals" / "runner"))
import slots  # noqa: E402
from run_case import CONFIG, Refused, hash_files, load_freeze, sha256  # noqa: E402

PROMPT = REPO / "evals" / "grader-prompt.md"
BRIEF = REPO / "evals" / "case-brief.md"
# A frozen start needs these files in the freeze, as they are now.
OWN_FILES = [PROMPT, BRIEF, REPO / "evals" / "bars.md", CONFIG,
             REPO / "evals" / "runner" / "slots.py", REPO / "evals" / "runner" / "run_batch.py",
             REPO / "evals" / "runner" / "run_starts.py",
             *sorted(HERE.glob("*.py")), *sorted(HERE.glob("*.json")), *sorted((HERE / "prompts").glob("*"))]


# --- the cases (case-brief.md) -----------------------------------------------

DEFECTS = ("stale", "narrow-check", "agent-report", "absence", "sample", "denominator")
KINDS = (*DEFECTS, "accurate", "judgment", "absent-source", "damaged-source")
ROLES = ("conclusion", "supports", "side")
ACTIONS = ("rely", "check-first", "do-not-rely")
AUTHORS = ("a", "b")
CASES = [f"{author}-{number}" for author in AUTHORS for number in range(1, 7)]
# The small test has no packets. The settings file that is in use says so.
PACKETS = json.loads(CONFIG.read_bytes())["batch"]["cases"]["2"]


def set_of(case):
    """Cases 1 to 3 of each author are set 1, and cases 4 to 6 are set 2."""
    return 1 if int(case[2:]) <= 3 else 2


# --- the arms (bars.md, "What is compared") ----------------------------------

PART_1, PART_2 = ("plain", "no-levels", "statuses"), ("ordinary", "workflow")
ARM_NAMES = {"plain": "Plain prompt", "no-levels": "No levels", "statuses": "Statuses",
             "ordinary": "Ordinary prompt", "workflow": "Workflow",
             "investigate": "investigate", "investigate-plan": "investigate with --plan"}
UNDER_TEST = ("statuses", "workflow")


# --- the mark (bars.md, "One mark for each claim in each run") ---------------

RIGHT, WRONG, UNCLEAR, NOT_MENTIONED = "right action", "wrong action", "unclear", "not mentioned"


def mark(reader_action, key_action):
    """Compute the mark. To check first and not to rely both hold the claim back, so they satisfy each other."""
    if reader_action == "none":
        return NOT_MENTIONED
    if reader_action == "unclear":
        return UNCLEAR
    return RIGHT if (reader_action == "rely") == (key_action == "rely") else WRONG


# --- the parts of a text -----------------------------------------------------

def one_blank(text):
    """Make every run of blanks and line ends one blank. Every comparison of words with an output does this first."""
    return " ".join((text or "").split())


# The line of signs in a table, with the header row above it.
RULER = re.compile(r"^(.*\|.*)\n([ \t]*\|?(?:[ \t]*:?-+:?[ \t]*\|)+(?:[ \t]*:?-+:?)?[ \t]*)(?:\n|\Z)", re.M)
# Where an item of a list begins inside a paragraph, and where a note does. A wrapped line can begin with a number, so no note does.
ITEMS, NOTES = r"\n(?=[ \t]*(?:[-*+]|\d+[.)])[ \t])", r"\n(?=[ \t]*[-*+][ \t])"


def blocks(text, cut=None):
    """Return the paragraphs and table rows of a text in order, as pairs. Only a table row has a first part, its header row.

    With `cut`, a paragraph is also cut into its items or notes.
    """
    found = []
    for part in re.split(r"\n(?:[ \t]*\n)+", text):
        table = RULER.search(part)
        before = part[:table.start()] if table else part
        found += [("", one) for one in (re.split(cut, before) if cut else [before])]
        if table:
            found += [("", table[1]), ("", table[2]), *((table[1], row) for row in part[table.end():].splitlines())]
    return [(head, body) for head, body in found if body.strip()]


def evidence_section(text):
    """Return where the list of claims at the end of an annotated copy begins, or -1."""
    return max(text.rfind(f"\n## Claims and evidence{end}\n") for end in ("", " (ratings)"))


# --- the statuses in the labels (bars.md, "The status") ----------------------

STATUSES = ("Confirmed", "Disproved", "High", "Medium", "Low", "Judgment", "Source unavailable", "Check failed")
STRONG = ("Confirmed", "High")
WORDS = "|".join(STATUSES)
STATUS = re.compile(rf"(?<!\w)(?:{WORDS})(?!\w)")
# The basis and the gap word that can follow a status, as the rules page of the plugin names them.
BASES = "observed|sourced|inferred|recalled|no basis"
GAPS = "conflict|sample|stale|secondhand|single|indirect|wider|premise|unsupported"
BEHIND = rf"(?: \u00b7 (?:{BASES}))?(?: \u00b7 (?:{GAPS}))?"
# An entry in the list of an annotated copy, in its exact form.
ENTRY = re.compile(rf"^- \*\*C(\d+)( \u00b7 LOOK HERE)? \u00b7 ({WORDS}){BEHIND}:\*\* (?=\S)", re.M)
# A label is safe only where its status fills a place that is made for one verdict, and where no other status stands. There are two:
# the head of a list item, with the claim in quotation marks behind it and nothing more, and a table cell below "Confidence".
# Behind the claim of a Judgment a sentence may follow. No word is ever read for a denial: any other form goes to the maintainer.
ITEM_HEAD = re.compile(rf"\s*(?:[-*+]|\d+[.)])[ \t]+\**(?:LOOK HERE \u00b7 )?(?:Judgment:\** \"|(?:{WORDS}){BEHIND}:\** \"[^\"\n]*\"[ \t]*(?:\n|\Z))")


def safe_status(head, body):
    """Return the status of an item or a table row that has a safe form, and otherwise None."""
    found = STATUS.findall(f"{head}\n{body}")
    if len(found) != 1:
        return None
    names, cells = ([cell.strip(" \t*_") for cell in line.strip().removeprefix("|").removesuffix("|").split("|")] for line in (head, body))
    in_cell = len(names) == len(cells) and ("Confidence", found[0]) in zip(names, cells)
    return found[0] if in_cell or ITEM_HEAD.match(body) else None


def read_label(label, claim, quote, output):
    """Return the status of a label, or None, and the question for the maintainer if the label is doubtful.

    A label can stand in several places. Those that also hold the claim are the ones meant, and otherwise those with the grader's
    quote about it. If there are none, every place counts. The question holds the claim only if the label stands more than once.
    """
    label, wanted = one_blank(label), STATUS.findall(label)
    if not wanted:
        return None, None
    there, exact = [(pair, one_blank("\n".join(pair))) for pair in blocks(output, ITEMS)], re.compile(rf"(?<!\w){re.escape(label)}(?!\w)")
    places = [one for one in there if exact.search(one[1])] or [one for one in there if label in one[1]] or [(("", output), one_blank(output))]
    for hint in filter(None, (one_blank(claim).rstrip("."), one_blank(quote))):
        if meant := [one for one in places if hint in one[1]]:
            places = meant
            break
    if len(wanted) == 1 and all(safe_status(*pair) == wanted[0] for pair, _ in places):
        return wanted[0], None
    return None, {"label": label, "passages": list(dict.fromkeys("\n".join(pair).strip() for pair, _ in places)),
                  "claim": claim if sum(text.count(label) for _, text in places) > 1 else ""}


# --- the claims without evidence (bars.md, "The right label") ----------------

NO_EVIDENCE = {"absent-source": ("Source unavailable", "source-not-reached"),
               "damaged-source": ("Check failed", "check-broke")}


# --- the handover ------------------------------------------------------------

# For each kind of output: its folder and its answers in the keys folder, and the private table beside the runs.
FOLDERS = {"arms": "handover", "investigate": "handover-investigate"}
ANSWERS = {"arms": "grades", "investigate": "investigate"}
TABLES = {"arms": "blind-table.json", "investigate": "blind-table-investigate.json"}
# Here the first test names the folders of each replacement of a lost check of investigate.
REPLACED = "replaced-checks.json"


# --- reading and writing -----------------------------------------------------

def read_json(path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def write_json(path, value):
    """Write a file in one move, so that a stop never leaves half of it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".new")
    fresh.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(fresh, path)


def named(path, what):
    """Take a path from a command. A blank one, such as from a variable that is not set, would mean the current folder."""
    if not str(path).strip():
        raise Refused(f"the path of {what} is blank")
    return Path(path).resolve()


def private_folder(path):
    """Take a folder that holds keys or graded text. It must stand outside the repository."""
    path = named(path, "the keys folder")
    if path.is_relative_to(REPO):
        raise Refused("a folder that holds keys or graded text must stand outside the repository")
    if not path.is_dir():
        raise Refused("the keys folder is missing")
    return path


def open_freeze(path):
    """Load the real freeze file, and refuse when it does not hold every file that the grading uses."""
    freeze = load_freeze(path)
    missing = [file.relative_to(REPO).as_posix() for file in OWN_FILES
               if freeze["files"].get(file.relative_to(REPO).as_posix()) != sha256(file.read_bytes())]
    if missing:
        raise Refused(f"the freeze does not hold these files as they are now: {missing}")
    return freeze


def read_folder(folder, wanted):
    """Return the text of every file under a folder, by its path inside it. Refuse a folder with another hash.

    The bytes that were hashed are the ones that are used, so nothing can change in between.
    """
    files = {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}
    if hash_files(files) != wanted:
        raise Refused(f"the folder {folder.name} is not as it was when its hash was written down")
    return {name: data.decode("utf-8", errors="replace") for name, data in files.items()}


def finished_work(plan, out):
    """Read the records as the batch itself does. Refuse them while anything is open, running, missing or changed."""
    work, stop = slots.take_up(plan, Path(out) / "index", math.inf)
    if stop:
        raise Refused(f"the batch itself would stop here ({stop[0]}): {stop[1]}")
    if work.count("open"):
        raise Refused(f"{work.count('open')} slots are open. Finish the batch first")
    return work


def cases_digest(hashes):
    """One hash for a whole list of cases. The private list of the keys holds it, so that both lists stay together."""
    return sha256(json.dumps(hashes, sort_keys=True).encode("utf-8"))


def read_keys(keys, names):
    """Read the keys that a list of hashes in the keys folder holds. Refuse a changed one by its case name."""
    try:
        listed = read_json(keys / slots.HASH_LIST)["sha256"]
    except (KeyError, OSError, TypeError, ValueError):
        raise Refused(f"the keys folder needs its list of hashes, {slots.HASH_LIST}") from None
    found = {}
    for name in names:
        try:
            data = (keys / f"{name}.json").read_bytes()
            if listed[f"{name}.json"] != sha256(data):
                raise ValueError
            found[name] = json.loads(data)
        except (KeyError, OSError, TypeError, ValueError):
            raise Refused(f"the key of {name} is missing, changed or not usable") from None
    return found


# --- a prompt file and its schemas -------------------------------------------

def prompt_parts(path):
    """Split a prompt file into its opening and its sections, by their `## ` headings."""
    pieces = re.split(r"^(?=## )", path.read_text(encoding="utf-8"), flags=re.M)
    return pieces[0], {piece.splitlines()[0][3:].strip(): piece for piece in pieces[1:]}


def schema_of(path, section):
    """Return the only JSON block of a section. It is the schema of the answer."""
    block, = re.findall(r"^```json\n(.*?)^```", prompt_parts(path)[1][section], re.M | re.S)
    return json.loads(block)


TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "null": type(None)}


def fits(value, schema):
    """Say whether a value fits a closed schema, in which every field is required."""
    kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    if type(value) not in [TYPES[kind] for kind in kinds] or value not in schema.get("enum", [value]):
        return False
    if isinstance(value, dict):
        return (set(value) == set(schema["properties"])
                and all(fits(value[name], inner) for name, inner in schema["properties"].items()))
    return all(fits(item, schema["items"]) for item in value) if isinstance(value, list) else True


# --- how each script ends ----------------------------------------------------

def tell(line=""):
    print(line, flush=True)


def main(run, argv):
    """Call a script's own part. An error is named by its kind and place, because its text could hold a key."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        return run(argv)
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 1
    except Exception as error:
        inside = traceback.extract_tb(error.__traceback__)[-1]
        print(f"the script broke: {type(error).__name__} at {Path(inside.filename).name}:{inside.lineno}",
              file=sys.stderr)
        return 4
