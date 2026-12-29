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
PACKETS = [f"{author}-p{number}" for author in AUTHORS for number in range(1, 4)]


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


# --- the statuses in the labels (bars.md, "Finding the status") --------------

STATUSES = ("Confirmed", "Disproved", "High", "Medium", "Low", "Judgment", "Source unavailable", "Check failed")
STRONG = ("Confirmed", "High")
STATUS = re.compile(rf"(?<!\w)({'|'.join(STATUSES)})(?!\w)")
# What decides whether a "not" reaches a status. It reaches every one after it, whatever words stand between, until its clause ends.
# A comma ends the clause too. It goes on only in a list of statuses that ends in "or" or "nor", as in "not High, Medium or Low".
# A remark in brackets or between commas right behind the "not" does not end it, as in "not (yet) High".
# "Without" reaches only a status right behind it. An "and" ends the clause, unless a status follows it at once.
SIGNS, LISTED = r"[\s*~`\"'\u201c\u201d\u2018\u2019]*", rf"(?:{'|'.join(STATUSES)})(?!\w)"
CLAUSE = re.compile(
    r"(?P<no>(?i:\b(?:(?:can)?not(?! only\b)(?: yet)?|never|no longer|neither|nor|hardly)\b|n['\u2019]t\b"
    rf"|\bwithout(?= (?:being )?{SIGNS}(?-i:{LISTED})))"
    r"(?: ?\([^()]*\)|,[^,.;:()]*,)?)"
    rf"|(?P<statuses>(?<!\w){LISTED}(?:(?:{SIGNS},{SIGNS}{LISTED}){{0,7}}{SIGNS},?{SIGNS}(?=(?i:n?or)\b))?)"
    r"|(?P<end>[:;,|()\[\]{}\n\u00b7\u2014]|[.!?\u2026](?!\w)|\s[-\u2013]+\s|(?i:\b(?:but|instead|rather)\b)"
    rf"|(?i:\band\b)(?!{SIGNS}{LISTED}))")


def one_blank(text):
    """Make every run of blanks and line ends one blank. Every comparison of words with an output does this first."""
    return " ".join((text or "").split())


def statuses_in(label, before="", after=""):
    """Return the different statuses in a label. One that a "not" reaches does not count.

    `before` and `after` hold what stands around the label in an output. A "not" can stand there, or the end of a list.
    """
    label = one_blank(label)
    text, begin, end, denied, found = before + label + after, len(before), len(before) + len(label), False, set()
    for part in CLAUSE.finditer(text):
        if not part["statuses"]:
            denied = bool(part["no"])
        elif not denied:
            found |= {one[1] for one in STATUS.finditer(text, *part.span()) if begin <= one.start() and one.end() <= end}
    return found


def status_of(labels):
    """The first label that holds a status gives the status of the claim. Return None when none does, or when it holds several.

    A grader copies the parts of a line one by one, so words such as "LOOK HERE" can stand before the status.
    """
    found = next(filter(None, map(statuses_in, labels)), set())
    return next(iter(found)) if len(found) == 1 else None


def all_statuses(labels):
    """Return the different statuses in all labels. A strong word in any of them counts as one use for the claim."""
    return set().union(*map(statuses_in, labels))


def evidence_section(text):
    """Return where the list of claims at the end of an annotated copy begins, or -1."""
    return max(text.rfind(f"\n## Claims and evidence{end}\n") for end in ("", " (ratings)"))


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


def private_folder(path):
    """Take a folder that holds keys or graded text. It must stand outside the repository."""
    path = Path(path).resolve()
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
