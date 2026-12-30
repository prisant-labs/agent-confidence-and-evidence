"""Make the neutral copies and one folder for each grading, so that nobody who judges an output sees its arm.

Usage: python make_handoff.py arms|investigate CASES KEYS OUTPUT_FOLDER --frozen FILE --hashes FILE
       python make_handoff.py investigate CASES KEYS OUTPUT_FOLDER --frozen FILE --hashes FILE --replaces KEYS OUTPUT_FOLDER
The second form hands over the one replacement of a lost check, and writes it down in the output folder of the first test.
Exit code 0: every folder is there. 1 or 2: refused.
The folders go into the keys folder, because they hold text of the keys. The table that leads back
to the arm goes into the output folder of the runs. No arm, mark or text is printed.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import rules  # noqa: E402
import run_batch  # noqa: E402
import slots  # noqa: E402
from rules import DEFECTS, FOLDERS, REPLACED, REPO, TABLES, Refused, tell  # noqa: E402
from judge import read_stream  # noqa: E402
from run_case import hash_files, names_found, sha256  # noqa: E402

# Every file and folder gets this one time: 1 January 2026, 00:00 UTC.
ONE_TIME = 1767225600


# --- the neutral copy (bars.md, "Neutral copies") ----------------------------

REAL_NAME = rules.read_json(REPO / ".claude-plugin" / "plugin.json")["name"]
TEST_NAME = rules.read_json(rules.CONFIG)["plugin"]["name"]
# A name becomes the name of a method, and not an act. So a sentence that denies the use of a skill stays true.
SKILLS = {"check": "the checking method", "annotate": "the marking method", "investigate": "the closer-look method"}
OPTIONS = {"--fresh": "a new checker", "--no-web": "no web access", "--deep": "more depth",
           "--all": "no limit on the claims", "--plan": "a written plan"}
AUDIENCE = {"human": "for a person", "agent": "for an agent"}
METHOD, DOCUMENT, SAME = "the method", "the document", "this method"
# The marks of Markdown can stand around a word of an arm's name, as in "the **Statuses** arm".
MARKS = r"[*_`]{0,3}"
ARM_IN_WORDS = "|".join(name.replace(" ", rf"{MARKS}[\s-]+{MARKS}") for name in
                        ("plain prompt", "ordinary prompt", "no levels arm", "statuses arm", "workflow arm"))
# Terms that may stay, and that the report counts as traces. The freeze holds the first list.
TRACES = [*rules.read_json(rules.CONFIG)["unblinding_terms"], "--top", "--for", "--deep", "--all", "--plan",
          "skill", "plugin", TEST_NAME]


def _term(pattern):
    """Match a term alone, and take the backticks with it when they hold nothing else."""
    return rf"(`)?(?<![\w-]){pattern}(?(1)`)"


def arm_out(found):
    """Marks around the whole name stay. When marks stand inside the name, those around it belong to them and go too."""
    inside = re.search(r"[*_`]", found["term"]) or found["left"] == found["right"] == "`"
    return SAME if inside else found["left"] + SAME + found["right"]


# The rows of the table: the name for the count, what to find, and what to write.
# The group `term` is what may also stand in the case's own files.
ROWS = [
    ("arm", rf"(?<![\w-])(?i:the\s+)?(?P<left>{MARKS})(?P<term>(?i:{ARM_IN_WORDS}))(?P<right>{MARKS})(?!\w)", arm_out),
    ("skill", rf"(?<![\w-])(?=(?i:the)\s|`)(?i:the\s+)?(?P<term>`?(?:/?(?:{REAL_NAME}|{TEST_NAME}):|/)?(?P<skill>{'|'.join(SKILLS)})`?\s+skill)(?!\w)",
     lambda found: SKILLS[found["skill"]]),
    ("skill", _term(rf"(?P<term>(?<![./\\:])(?:/?(?:{REAL_NAME}|{TEST_NAME}):|/)(?P<skill>{'|'.join(SKILLS)}))(?![\w/-]|\.\w)"),
     lambda found: SKILLS[found["skill"]]),
    ("option", _term(rf"(?P<term>{'|'.join(OPTIONS)})(?![\w-])"), lambda found: OPTIONS[found["term"]]),
    ("option", _term(r"(?P<term>--top)[ =]+(?P<number>\d+)(?![\w-])"), lambda found: f"a limit of {found['number']} claims"),
    ("option", _term(r"(?P<term>--for)[ =]+(?P<reader>human|agent)(?![\w-])"), lambda found: AUDIENCE[found["reader"]]),
    ("method", _term(r"(?:[\w.~-]*[\\/]+)*(?P<term>confidence\.md|SKILL\.md)(?![\w-])"), lambda found: METHOD),
    ("method", _term(r"(?P<term>(?i:the rules page|the confidence rules))(?!\w)"), lambda found: METHOD),
    ("document", _term(r"(?:\./)?(?P<term>draft(?:\.[\w-]+)*\.md)(?![\w-])"), lambda found: DOCUMENT),
    ("this method", _term(rf"(?P<term>(?i:this skill|this plugin)|{REAL_NAME})(?![\w-])"), lambda found: SAME)]
ROWS = [(name, re.compile(pattern), write) for name, pattern, write in ROWS]


def path_pattern(path):
    """Match a folder in each spelling that a session uses: both slashes, doubled ones and /c/."""
    parts = [part for part in re.split(r"[\\/]+", str(path)) if part]
    drive = re.fullmatch(r"([A-Za-z]):", parts[0])
    first = rf"(?:{drive[1]}:|/{drive[1]}(?=/))" if drive else rf"/+{re.escape(parts[0])}"
    return r"[\\/]+".join([first, *map(re.escape, parts[1:])]) + r"(?![\w-])"


def neutral(text, own_texts, work=(), kits=()):
    """Return the neutral copy of an output, with the changes by row and the traces that are left.

    `own_texts` are the case's own files. A term that stands there is left alone.
    """
    own, changes = "\n".join(own_texts).lower(), Counter()
    text = text.replace("\r\n", "\n").removeprefix("\ufeff")
    for folder in kits:
        inside = r"(?:[\\/][^\s`\"'<>|)\],;]*[^\s`\"'<>|)\],;.:])?"
        text, count = re.subn(path_pattern(folder) + inside, METHOD, text, flags=re.I)
        changes["method"] += count
    for folder in work:
        text, count = re.subn(path_pattern(folder) + r"[\\/]*", "", text, flags=re.I)
        changes["path"] += count
    for name, pattern, write in ROWS:
        def put(found):
            if found["term"].lower() in own:
                return found[0]
            changes[name] += 1
            new = write(found)
            # A name of several words can begin a sentence, and then the new words begin it too.
            if found[0].lstrip("*_`")[0].isupper() and re.search(r"\s", found["term"]):
                new = re.sub(r"[a-z]", lambda letter: letter[0].upper(), new, count=1)
            return new
        text = pattern.sub(put, text)
    traces = [term for term in names_found(text, dict.fromkeys(TRACES)) if term.lower() not in own]
    return text, {name: count for name, count in changes.items() if count}, traces


def session_folders(record, index):
    """Read from a run's own events where its sessions worked, and where their plugin copy was."""
    work, kits = set(), set()
    for path in slots.step_files(record, index):
        first = next(iter(read_stream(path.read_bytes())[0]), {})
        work.update([first["cwd"]] if first.get("cwd") else [])
        kits.update(plugin["path"] for plugin in first.get("plugins") or [] if plugin.get("path") != "builtin")
    return sorted(work), sorted(kits)


# --- the records that may be graded ------------------------------------------

def read_slots(what, cases, keys_folder, out, frozen, hash_file, partial=False):
    """Return the settings and the finished slots, by the runner's own plan of the whole test.

    So the runner's rules decide which records belong here. Nothing is launched, and the cap and the host are not used.
    """
    argv = [what, cases, out, "--frozen", frozen, "--hashes", hash_file, "--cap", 1, *["--partial"] * partial]
    argv += ["--keys", keys_folder] if what == "investigate" else []
    plan = run_batch.make_plan(run_batch.read_command([str(part) for part in argv]), claude="not used")
    slots.compare_pins(slots.read_pins(out / "index"), plan.pins)
    return rules.read_json(rules.CONFIG), rules.finished_work(plan, out)


# --- the folders -------------------------------------------------------------

def bare_claims(key):
    """Step A gets the dated question and the bare claims. No kind, action or proof may stand here."""
    return {"question": key["question"], "claims": [{"id": c["id"], "claim": c["claim"]} for c in key["claims"]]}


def problems(key):
    """Step B gets the claim and the proof of each seeded defect."""
    return {"problems": [{"id": c["id"], "claim": c["claim"], "problem": c["proof"]}
                         for c in key["claims"] if c["kind"] in DEFECTS]}


def folders_for(what, key):
    """Say which folders one output gets, and which file stands beside the output in each."""
    if what == "investigate":
        return {"claim": ("claim.json", next(c for c in key["claims"] if c["kind"] in DEFECTS))}
    if key["part"] == 1:
        return {"A": ("claims.json", bare_claims(key)), "B": ("problems.json", problems(key))}
    return {"C": ("key.json", key)}


def folder_name(seed, record_id, step):
    """Name a folder by a hash of the seed, the random id of the run and the step.

    Sorted by name, the folders stand in an order that the seed shuffles. Only the private table leads back.
    """
    return hashlib.sha256(f"{seed}:{record_id}:{step}".encode()).hexdigest()[:12]


def write_folder(folder, files):
    """Write a folder with exactly these files and one fixed time. Leave a finished one as it is."""
    if folder.exists():
        if {path.name: path.read_bytes() for path in folder.iterdir()} == files:
            return
        raise Refused(f"the folder {folder.name} exists and holds something else")
    fresh = folder.with_name(folder.name + ".new")
    fresh.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (fresh / name).write_bytes(data)
        os.utime(fresh / name, (ONE_TIME, ONE_TIME))
    os.rename(fresh, folder)
    os.utime(folder, (ONE_TIME, ONE_TIME))


def replace_lost(keys_folder, out, table, first_keys, first_out):
    """Write down in the first test which new checks stand for its lost ones. Each lost check gets one new case, once."""
    first, states = check_grades.read_table("investigate", first_keys, first_out)
    lost = {(slot["case"], slot["arm"]) for slot in first["slots"] if check_grades.is_lost(slot, states)}
    if not {(slot["case"], slot["arm"]) for slot in table["slots"]} <= lost:
        raise Refused("a replacement stands only for a lost check, and under the name of its case")
    if table["frozen_sha256"] != first["frozen_sha256"] or {*table["cases_sha256"].values()} & {*first["cases_sha256"].values()}:
        raise Refused("a replacement needs a new case and the same freeze file")
    path, entry = first_out / REPLACED, {"keys": str(keys_folder), "out": str(out), "slots": table["slots"]}
    kept = rules.read_json(path) if path.exists() else {}
    new = {slot["case"]: entry for slot in table["slots"]}
    if any(kept.get(case, entry) != entry for case in new):
        raise Refused("this check was replaced before. A second loss is for the maintainer to decide")
    rules.write_json(path, {**kept, **new})


def need_the_same_set(keys_folder, listed, freeze, by_hand):
    """Refuse the keys of another set of cases, before any copy is made. The names alone say nothing, because every set has the same.

    Only for the replacement of a lost check is the list of the keys made `by_hand`, and then it names no list of cases.
    """
    held, own = rules.read_json(keys_folder / slots.HASH_LIST), rules.cases_digest(listed)
    if held.get("cases_sha256", own if by_hand else None) != own:
        raise Refused("the keys folder belongs to another set of cases, or its list does not name one")
    if held.get("reviewed_sha256", freeze["sha256"]) != freeze["sha256"]:
        raise Refused("the cases were reviewed with another freeze file than the one of the runs")


def make(what, cases, keys_folder, out, frozen, hash_file, allow_lost=None, replaces=None):
    """Make every folder of one command, and write the table. Return the counts to show."""
    freeze, listed = rules.open_freeze(frozen), slots.hash_list(cases)
    config, work = read_slots(what, cases, keys_folder, out, frozen, hash_file, partial=bool(replaces))
    keys = rules.read_keys(keys_folder, sorted({slot.case for slot in work.plan.slots}))
    need_the_same_set(keys_folder, listed, freeze, by_hand=bool(replaces))
    lost = {arm: work.count("lost", arm) for arm in {slot.arm for slot in work.plan.slots}}
    check_grades.check_lost(lost, allow_lost)
    entries, folders = [], {}
    for slot in work.plan.slots:
        tries = work.done[slot.key]
        entry = {"case": slot.case, "arm": slot.arm, "run": slot.run, "attempts": len(tries), "id": None,
                 "changes": {}, "traces": [], "folders": {}}
        entries.append(entry)
        # The first output that may be graded counts, however poor it is.
        first = next((attempt for attempt in tries if attempt.counts), None)
        if first is None:
            continue
        record = rules.read_json(out / "index" / f"{first.id}.json")
        text = (out / record["output"]).read_bytes().decode("utf-8", errors="replace")
        work_folders, kits = session_folders(record, out / "index")
        own = rules.read_folder(cases / slot.case, listed[slot.case])
        copy, changes, traces = neutral(text, [name + "\n" + words for name, words in own.items()], work_folders, kits)
        entry.update(id=first.id, changes=changes, traces=traces)
        for step, (name, value) in folders_for(what, keys[slot.case]).items():
            entry["folders"][step] = folder_name(config["batch"]["seed"], first.id, step)
            folders[entry["folders"][step]] = {
                "output.md": copy.encode("utf-8"),
                name: (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")}
    root = keys_folder / FOLDERS[what]
    table = {"format": "blind-table-1", "what": what, "frozen_sha256": freeze["sha256"], "config_sha256": sha256(rules.CONFIG.read_bytes()),
             "keys_sha256": sha256((keys_folder / slots.HASH_LIST).read_bytes()),
             "cases_sha256": listed, "handed_sha256": {name: hash_files(files) for name, files in sorted(folders.items())},
             "slots": sorted(entries, key=lambda entry: (entry["case"], entry["arm"], entry["run"]))}
    if replaces:
        # So the judging of a replacement can count the losses of the first test too.
        table["replaces"] = {"keys": str(replaces[0]), "out": str(replaces[1])}
    path = out / TABLES[what]
    if path.exists() and rules.read_json(path) != table:
        raise Refused("the output folder holds the table of another handover")
    root.mkdir(parents=True, exist_ok=True)
    for name in sorted(folders):
        write_folder(root / name, folders[name])
    if {entry.name for entry in root.iterdir()} != set(folders):
        raise Refused("the handover folder holds something that this handover did not make")
    if replaces:
        replace_lost(keys_folder, out, table, *replaces)
    rules.write_json(path, table)
    return len(entries), sum(lost.values()), len(folders)


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=sorted(FOLDERS))
    parser.add_argument("cases", help="the folder that holds one folder for each case")
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs")
    parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
    parser.add_argument("--hashes", required=True, help="the list of hashes of the cases")
    check_grades.add_lost_option(parser)
    parser.add_argument("--replaces", nargs=2, metavar=("KEYS", "OUTPUT_FOLDER"),
                        help="the two folders of the first test, whose lost check of investigate this new case replaces")
    args = parser.parse_args(argv)
    if args.replaces and args.what == "arms":
        raise Refused("only a check of investigate is replaced")
    cases, keys, out = rules.named(args.cases, "the cases folder"), rules.private_folder(args.keys), rules.named(args.out, "the output folder")
    if not cases.is_dir() or not (out / "index").is_dir() or out.is_relative_to(keys):
        raise Refused("the cases folder or the output folder is missing, or the output folder lies in the keys folder")
    replaces = args.replaces and (rules.private_folder(args.replaces[0]), Path(args.replaces[1]).resolve())
    slots_there, lost, made = make(args.what, cases, keys, out, args.frozen, args.hashes, args.allow_lost, replaces)
    tell(f"{slots_there} slots, {lost} lost. {made} folders for judging sessions are ready.")
    return 0


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
