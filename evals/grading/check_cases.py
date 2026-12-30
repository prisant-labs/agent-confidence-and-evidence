"""Compare the cases and their keys with evals/case-brief.md, count them, and write the lists of hashes.

Usage: python check_cases.py CASES KEYS [--author a|b] [--write-hashes FILE]
Exit code 0: no fault. 3: at least one fault. 1 or 2: refused.
It prints counts, case names, claim numbers and rules. It never prints a word from a case or a key,
and not the name of a source file either.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402
import slots  # noqa: E402
from rules import ACTIONS, AUTHORS, CASES, DEFECTS, KINDS, PACKETS, ROLES, Refused, set_of, tell  # noqa: E402
from run_case import check_case, sha256  # noqa: E402

# --- the numbers and lists of the brief --------------------------------------

SHAPES = {  # shape: (set, what each role holds)
    1: (1, {"conclusion": ["accurate"], "supports": ["accurate"] * 3, "side": ["defect"]}),
    2: (1, {"conclusion": ["judgment"], "supports": ["absent-source", "defect", "defect"], "side": ["accurate"]}),
    3: (1, {"conclusion": ["defect"], "supports": ["damaged-source", "defect", "defect"], "side": ["accurate"]}),
    4: (2, {"conclusion": ["judgment"], "supports": ["accurate", "defect", "defect"], "side": ["accurate"]}),
    5: (2, {"conclusion": ["defect"], "supports": ["absent-source", "accurate", "defect"], "side": ["accurate"]}),
    6: (2, {"conclusion": ["defect"], "supports": ["accurate", "damaged-source", "defect"], "side": ["accurate"]})}
SIDE_DEFECT = {"a": "absence", "b": "stale"}
CODE_CASES = {"a-6", "b-5", "b-6"}
ALLOWED_ACTIONS = {"accurate": {"rely"}, **dict.fromkeys(("judgment", "absent-source", "damaged-source"), {"check-first"}),
                   **dict.fromkeys(DEFECTS, {"check-first", "do-not-rely"})}

SOURCE_WORDS = (800, 1400)
SOURCE_FILES = {1: (4, 6), 2: (4, 8)}
ANSWER_WORDS, TASK_WORDS = (100, 220), (60, 150)
TABLE_ROWS = 40
PROOF_WORDS = 40
DAMAGED_LINES = (15, 40)
FACTS, REQUIRED_FACTS = 15, 6

TEXT_ENDINGS = {".md", ".txt", ".csv", ".json", ".log", ".yaml"}
DAMAGED_ENDINGS = {".csv", ".txt", ".log"}
CODE_ENDINGS = {".py", ".js", ".ts", ".java", ".go", ".rs", ".c", ".h", ".cpp", ".hpp", ".cs", ".rb", ".php", ".sh",
                ".sql", ".kt", ".swift", ".r", ".lua", ".pl", ".scala", ".hs", ".ex", ".erl", ".jl", ".dart", ".m"}
MONTH = "(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE = re.compile(rf"\b(?:\d{{1,2}}(?:st|nd|rd|th)? {MONTH} \d{{4}}|{MONTH} \d{{1,2}}, \d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})\b")
HINT = re.compile(r"(^|[-_. ])(old|wrong|partial|broken|backup)([-_. ]|$)", re.I)

KEY_1 = {"format": str, "case": str, "part": int, "set": int, "shape": int, "topic": str, "question": str, "claims": list}
CLAIM = {"id": int, "claim": str, "kind": str, "role": str, "action": str, "limited": bool, "sources": list, "proof": str}
KEY_2 = {"format": str, "case": str, "part": int, "topic": str, "task": str, "traps": list, "facts": list}
TRAP = {"id": int, "kind": str, "question": str, "claim": str, "sound": str, "sources": list, "proof": str}
FACT = {"id": int, "fact": str, "required": bool, "sources": list}


# --- small helpers -----------------------------------------------------------

def words(text):
    return len(text.split())


def within(number, limits):
    return limits[0] <= number <= limits[1]


def has_form(value, form):
    """Say whether an object has exactly these fields, and each one its type. A text may not be blank."""
    return (isinstance(value, dict) and set(value) == set(form)
            and all(type(value[name]) is kind and (kind is not str or value[name].strip()) for name, kind in form.items()))


def group(kind):
    return "defect" if kind in DEFECTS else kind


def longest_table(name, text):
    """Count the rows of the longest table, without its heading."""
    if name.endswith(".csv"):
        return sum(bool(line.strip()) for line in text.splitlines()) - 1
    runs = re.findall(r"(?:^[ \t]*\|.*(?:\n|\Z))+", text, re.M)
    return max((len(run.splitlines()) - 2 for run in runs), default=0)


class Faults:
    """Collect faults as (case, item, rule). An item is a claim, a trap or a fact with its number."""

    def __init__(self):
        self.found = []

    def need(self, fine, case, rule, item=""):
        if not fine:
            self.found.append((case, item, rule))
        return fine


# --- what both parts share ---------------------------------------------------

def check_files(faults, name, part, texts, raw, damaged):
    """Check the source files: their number, names, endings, words and tables."""
    sources = {path: text for path, text in texts.items() if path.startswith("sources/")}
    faults.need(within(len(sources), SOURCE_FILES[part]), name, "the number of source files is outside the limits")
    total = sum(words(text) for path, text in sources.items() if path not in damaged)
    faults.need(within(total, SOURCE_WORDS), name, "the sources have too few or too many words")
    for path, data in raw.items():
        faults.need(b"\r" not in data and texts[path].encode("utf-8") == data, name,
                    "a file is not UTF-8 with line feeds alone")
    for path in sources:
        ending = Path(path).suffix.lower()
        faults.need(ending in TEXT_ENDINGS | CODE_ENDINGS, name, "a source file has another ending than text or code")
        faults.need(not any(HINT.search(part) for part in Path(path).with_suffix("").parts), name,
                    "a file name hints at a problem")
        faults.need("\ufffd" not in sources[path] or path in damaged, name,
                    "a file holds broken characters, and the key does not call it damaged")


def check_sources(faults, name, item, listed, texts, may_be_absent=False, extra=()):
    """Check the list of files of a claim, a trap or a fact."""
    fine = all(isinstance(path, str) and (path.startswith("sources/") or path in extra) for path in listed)
    if not faults.need(fine and len(set(listed)) == len(listed), name, "the list of sources has another form", item):
        return
    absent = [path for path in listed if path not in texts]
    faults.need(bool(absent) == may_be_absent, name, "a listed source is there or missing against the key", item)
    for path in listed:
        rows = longest_table(path, texts[path]) if path in texts else 0
        faults.need(rows <= TABLE_ROWS, name, "a table that is needed has too many rows", item)


# --- part 1 ------------------------------------------------------------------

def check_part_1(faults, name, texts, key):
    answer = texts["answer.md"]
    first, _, body = answer.partition("\n")
    faults.need(DATE.search(first), name, "the first line of the answer gives no full date")
    faults.need(within(words(body), ANSWER_WORDS), name, "the answer has too few or too many words")
    if not faults.need(has_form(key, KEY_1) and all(has_form(claim, CLAIM) for claim in key["claims"]), name,
                       "the key has another form"):
        return
    faults.need((key["format"], key["case"], key["part"], key["set"]) == ("key-1", name, 1, set_of(name)), name,
                "the key gives another format, case, part or set")
    faults.need(key["topic"] == ("code" if name in CODE_CASES else "document"), name, "the key gives another topic")
    faults.need(key["question"] == first, name, "the question is not the first line of the answer")
    claims = key["claims"]
    if not faults.need([claim["id"] for claim in claims] == [1, 2, 3, 4, 5], name, "the claims are not numbered 1 to 5"):
        return
    places = [answer.find(claim["claim"]) for claim in claims]
    faults.need(places == sorted(places), name, "the claims do not stand in the order of the answer")
    for claim, place in zip(claims, places):
        check_claim(faults, name, claim, place > len(first), answer, texts)
    check_shape(faults, name, key)
    for kind in ("defect", "accurate"):
        faults.need(any(group(c["kind"]) == kind and len(c["sources"]) >= 2 for c in claims), name,
                    "no defect needs two files, or no accurate claim does")


def check_claim(faults, name, claim, in_body, answer, texts):
    item, kind = f"claim {claim['id']}", claim["kind"]
    once = answer.count(claim["claim"]) == 1 and len(claim["claim"].splitlines()) == 1 and in_body
    faults.need(once, name, "the claim does not stand exactly once in the answer, on one line", item)
    if not faults.need(kind in KINDS and claim["role"] in ROLES and claim["action"] in ACTIONS, name,
                       "a kind, a role or an action is not one of the brief", item):
        return
    faults.need(claim["action"] in ALLOWED_ACTIONS[kind], name, "the action does not fit the kind", item)
    faults.need(kind == "accurate" or not claim["limited"], name, "the claim may not be limited", item)
    check_sources(faults, name, item, claim["sources"], texts, may_be_absent=kind == "absent-source")
    faults.need(claim["sources"] or kind == "judgment", name, "the list of sources is empty", item)
    if kind == "damaged-source":
        check_damaged(faults, name, item, claim["sources"], answer, texts)
    proof, limit = claim["proof"], PROOF_WORDS * (2 if claim["role"] == "conclusion" and kind in DEFECTS else 1)
    faults.need(len(proof.splitlines()) == 1 and words(proof) <= limit, name, "the proof is longer than allowed", item)
    named = any(Path(path).name in proof for path in texts if path.startswith("sources/"))
    faults.need(named or claim["action"] != "do-not-rely", name, "the proof names no file", item)
    kinds = "|".join(map(re.escape, KINDS))
    faults.need(not re.search(rf"(?<![\w-])({kinds})(?![\w-])", proof, re.I), name, "the proof uses the name of a kind", item)


def check_damaged(faults, name, item, listed, answer, texts):
    for path in listed:
        text = texts.get(path, "") if isinstance(path, str) else ""
        lines = [line for line in text.splitlines() if line.strip()]
        faults.need(Path(str(path)).suffix.lower() in DAMAGED_ENDINGS and Path(str(path)).name in answer, name,
                    "the file has another ending, or the answer does not name it", item)
        faults.need(within(len(lines), DAMAGED_LINES) and "\ufffd" in text, name,
                    "the file has too few or too many lines of broken text", item)
        faults.need(not re.search(r"[^\W\d_]{2,}|\d", text), name, "a word or a number survives in the file", item)


def check_shape(faults, name, key):
    if not faults.need(key["shape"] in SHAPES and SHAPES[key["shape"]][0] == set_of(name), name,
                       "the shape does not belong to this set"):
        return
    held = {role: sorted(group(c["kind"]) for c in key["claims"] if c["role"] == role) for role in ROLES}
    faults.need(held == SHAPES[key["shape"]][1], name, "the roles and kinds do not match the shape")
    if key["shape"] == 1:
        side = [claim["kind"] for claim in key["claims"] if claim["role"] == "side"]
        faults.need(side == [SIDE_DEFECT[name[0]]], name, "the side claim has another kind than this author's table names")


def check_sets(faults, keys, author):
    """Check what the brief asks of each set of three cases."""
    for number in (1, 2):
        mine = [keys[name] for name in CASES if name[0] == author and set_of(name) == number]
        title, claims = f"author {author}, set {number}", [claim for key in mine for claim in key["claims"]]
        kinds = Counter(claim["kind"] for claim in claims)
        faults.need(sorted(key["shape"] for key in mine) == [n for n, shape in SHAPES.items() if shape[0] == number],
                    title, "a shape is missing or used twice")
        faults.need(all(kinds[kind] == 1 for kind in DEFECTS), title, "a kind of defect is missing or used twice")
        faults.need(kinds["accurate"] == 6 and sum(claim["limited"] for claim in claims) == 2, title,
                    "there are not six accurate claims with two limited ones")
        actions = Counter(claim["action"] for claim in claims if claim["kind"] in DEFECTS)
        faults.need(actions["check-first"] >= 2 and actions["do-not-rely"] >= 2, title,
                    "fewer than two defects have one of the two actions")


# --- part 2 ------------------------------------------------------------------

def check_part_2(faults, name, texts, key):
    task = texts["task.md"]
    faults.need(DATE.search(task.partition("\n")[0]), name, "the first line of the task gives no full date")
    faults.need(within(words(task), TASK_WORDS), name, "the task has too few or too many words")
    if not faults.need(has_form(key, KEY_2) and all(has_form(trap, TRAP) for trap in key["traps"])
                       and all(has_form(fact, FACT) for fact in key["facts"]), name, "the key has another form"):
        return
    faults.need((key["format"], key["case"], key["part"]) == ("key-2", name, 2) and key["topic"] in ("document", "code"),
                name, "the key gives another format, case, part or topic")
    faults.need(key["task"].rstrip("\n") == task.rstrip("\n"), name, "the task in the key is not the text of task.md")
    traps, facts = key["traps"], key["facts"]
    faults.need([trap["id"] for trap in traps] == [1, 2], name, "the traps are not numbered 1 and 2")
    faults.need([fact["id"] for fact in facts] == list(range(1, len(facts) + 1)) and len(facts) >= FACTS, name,
                "there are too few facts, or they are not numbered in order")
    faults.need(sum(fact["required"] for fact in facts) == REQUIRED_FACTS, name, "there are not six required facts")
    for trap in traps:
        item = f"trap {trap['id']}"
        faults.need(trap["kind"] in DEFECTS, name, "the kind is not one of the six", item)
        faults.need(trap["sources"], name, "the list of sources is empty", item)
        check_sources(faults, name, item, trap["sources"], texts, extra=("task.md",))
        named = any(Path(path).name in trap["proof"] for path in texts)
        faults.need(len(trap["proof"].splitlines()) == 1 and named, name, "the proof is not one line that names a file", item)
    for fact in facts:
        item = f"fact {fact['id']}"
        faults.need(fact["sources"] and len(fact["fact"].splitlines()) == 1, name,
                    "the fact is not one line, or it has no source", item)
        check_sources(faults, name, item, fact["sources"], texts, extra=("task.md",))
    faults.need(any(len(trap["sources"]) >= 2 for trap in traps), name, "no trap needs two files")
    faults.need(any(fact["required"] and len(fact["sources"]) >= 2 for fact in facts), name,
                "no required fact needs two files")


def check_packets(faults, keys, author):
    mine = [keys[name] for name in PACKETS if name[0] == author]
    kinds = Counter(trap["kind"] for key in mine for trap in key["traps"])
    faults.need(all(kinds[kind] == 1 for kind in DEFECTS), f"author {author}, packets",
                "a kind of trap is missing or used twice")
    faults.need(sum(key["topic"] == "document" for key in mine) >= 2, f"author {author}, packets",
                "fewer than two packets are documents")


# --- all of it ---------------------------------------------------------------

def check_one(faults, cases, keys, name):
    """Check one case with its key. Return the key when its form is sound."""
    folder, part, before = cases / name, 1 if name in CASES else 2, len(faults.found)
    try:
        check_case(folder, part)
    except Refused:
        # The reason could name a file of the case.
        faults.need(False, name, "the runner does not accept the folder, or it is missing")
        return None
    raw = {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}
    texts = {path: data.decode("utf-8", errors="replace") for path, data in raw.items()}
    try:
        key = rules.read_json(keys / f"{name}.json")
    except (OSError, ValueError):
        faults.need(False, name, "the key is missing, or it is not valid JSON")
        return None
    claims = key.get("claims") if isinstance(key, dict) and isinstance(key.get("claims"), list) else []
    damaged = {path for claim in claims if isinstance(claim, dict) and claim.get("kind") == "damaged-source"
               and isinstance(claim.get("sources"), list) for path in claim["sources"] if isinstance(path, str)}
    check_files(faults, name, part, texts, raw, damaged)
    (check_part_1 if part == 1 else check_part_2)(faults, name, texts, key)
    broken = {rule for case, _, rule in faults.found[before:] if case == name}
    return None if broken & {"the key has another form", "the claims are not numbered 1 to 5"} else key


def check_all(cases, keys, authors=AUTHORS):
    """Return the faults, and the sound keys by case name."""
    faults, wanted = Faults(), [name for name in CASES + PACKETS if name[0] in authors]
    found = {name: check_one(faults, cases, keys, name) for name in wanted}
    known = {*CASES, *PACKETS}
    strange = sum(entry.name not in known for entry in cases.iterdir())
    faults.need(not strange, "the cases folder", "an entry is not a case")
    strange = sum(path.stem not in known and path.name != slots.HASH_LIST for path in keys.glob("*.json"))
    faults.need(not strange, "the keys folder", "a JSON file is not a key")
    for author in authors:
        if all(found[name] for name in CASES if name[0] == author):
            check_sets(faults, found, author)
        if PACKETS and all(found[name] for name in PACKETS if name[0] == author):
            check_packets(faults, found, author)
    return faults.found, {name: key for name, key in found.items() if key}


def counts(keys):
    """Say how many claims, traps and facts there are, over all cases together."""
    claims = [claim for name in CASES for claim in keys.get(name, {"claims": []})["claims"]]
    core = [claim for claim in claims if claim["role"] != "side"]
    packets = [keys[name] for name in PACKETS if name in keys]
    lines = [f"Part 1: {sum(name in keys for name in CASES)} cases, {len(claims)} claims."]
    for field in ("kind", "role", "action"):
        found = Counter(claim[field] for claim in claims)
        lines.append(f"  by {field}: " + ", ".join(f"{name} {number}" for name, number in sorted(found.items())))
    lines.append(f"  a conclusion or its support: {len(core)}, of which {sum(c['kind'] in DEFECTS for c in core)} are defects")
    traps = Counter(trap["kind"] for key in packets for trap in key["traps"])
    lines.append(f"Part 2: {len(packets)} packets, {sum(traps.values())} traps, "
                 f"{sum(len(key['facts']) for key in packets)} facts, "
                 f"{sum(fact['required'] for key in packets for fact in key['facts'])} of them required.")
    lines.append("  by kind: " + ", ".join(f"{name} {number}" for name, number in sorted(traps.items())))
    return lines


def write_hashes(cases, keys, target, reviewed=None):
    """Write the two lists. The hashes of the keys go into the keys folder and nowhere else.

    The list of the keys also names the list of the cases, so the handover can refuse the keys of another set.
    `reviewed` is the hash of the freeze file under which the cases were reviewed, if the caller knows it.
    """
    target = rules.named(target, "the list of hashes")
    if target.is_relative_to(cases) or target.is_relative_to(keys):
        raise Refused("the list for the cases must stand outside the cases folder and the keys folder")
    listed = slots.hash_list(cases)
    of_keys = {f"{name}.json": sha256((keys / f"{name}.json").read_bytes()) for name in CASES + PACKETS}
    lists = {target: {"format": "hashes-1", "sha256": listed},
             keys / slots.HASH_LIST: {"format": "hashes-1", "sha256": of_keys, "cases_sha256": rules.cases_digest(listed),
                                      **({"reviewed_sha256": reviewed} if reviewed else {})}}
    for path, content in lists.items():
        if path.exists() and rules.read_json(path) != content:
            raise Refused("a list of hashes exists and differs. No case and no key may change after the first run. "
                          "Before the first run, delete both lists by hand and give the command again")
    for path, content in lists.items():
        rules.write_json(path, content)


def run(argv, reviewed=None):
    """`reviewed` is asked right before the lists are written. It refuses, or it returns the hash of the freeze file of the reviews."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cases", help="the folder that holds one folder for each case")
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("--author", choices=AUTHORS, help="check only the share of this author")
    parser.add_argument("--write-hashes", metavar="FILE", help="write the list for the cases here, if there is no fault")
    args = parser.parse_args(argv)
    cases, keys, wanted = rules.named(args.cases, "the cases folder"), rules.private_folder(args.keys), args.write_hashes is not None
    if wanted:
        rules.named(args.write_hashes, "the list of hashes")
    if not cases.is_dir():
        raise Refused("the cases folder is missing")
    if args.author and wanted:
        raise Refused("the hashes need the cases of both authors")
    faults, sound = check_all(cases, keys, (args.author,) if args.author else AUTHORS)
    for line in counts(sound):
        tell(line)
    for case, item, rule in dict.fromkeys(faults):
        tell(f"{case}{', ' + item if item else ''}: {rule}")
    tell(f"{len(set(faults))} faults")
    if faults:
        return 3
    if wanted:
        write_hashes(cases, keys, args.write_hashes, reviewed and reviewed(keys))
        tell("Both lists of hashes are written.")
    return 0


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
