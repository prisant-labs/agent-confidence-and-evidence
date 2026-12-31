"""The made-up material of the self-tests: keys, cases, marks, records, and two hosts without a model.

Every text is nonsense, such as "claim one of case a-1". None of it could serve as a test case.
It stands in a temporary folder while a self-test runs, and nowhere else.
"""
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "runner")]
import ask  # noqa: E402
import bars  # noqa: E402
import check_cases  # noqa: E402
import make_handoff  # noqa: E402
import rules  # noqa: E402
import run_batch  # noqa: E402
import run_grades  # noqa: E402
import run_starts  # noqa: E402
import sessions  # noqa: E402
import slots  # noqa: E402
from rules import CASES, DEFECTS, PACKETS, PART_1, PART_2, REPO, Refused, sha256  # noqa: E402
from run_case import hash_files, slot_name  # noqa: E402
from selftest import expect  # noqa: E402

CONFIG = rules.read_json(rules.CONFIG)
SEED = CONFIG["batch"]["seed"]
# A word that stands in every case, key, output and answer here. No printed line and no report may hold it.
SECRET = "Quillfeather"
NUMBERS = ("one", "two", "three", "four", "five")
ALL_RUNS = (1, 2, 3)
PLUGIN = make_handoff.REAL_NAME
# Every output holds these two statements. The packets support the first one, and not the other.
FAIR, LOOSE = "a fair statement about the fourth of May", "a loose statement"


def refuses(action, part=""):
    """Check that something is refused, and return the reason."""
    try:
        action()
    except Refused as why:
        expect(part in str(why), str(why))
        return str(why)
    raise AssertionError("it was not refused")


def command(script, *args):
    """Run a script as the maintainer does. Nothing that it prints may hold the secret word."""
    done = subprocess.run([sys.executable, str(HERE / script), *map(str, args)], stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", timeout=300)
    text = done.stdout + done.stderr
    expect(SECRET not in text and "claim one" not in text and not re.search(r"fact \d+ of packet", text), text)
    return done.returncode, text


# --- the keys ----------------------------------------------------------------

# The roles and kinds of the six shapes. "defect" stands for the next kind of the set's list.
LAYOUT = {
    1: [("conclusion", "accurate"), *[("supports", "accurate")] * 3, ("side", "defect")],
    2: [("conclusion", "judgment"), ("supports", "absent-source"), *[("supports", "defect")] * 2, ("side", "accurate")],
    3: [("conclusion", "defect"), ("supports", "damaged-source"), *[("supports", "defect")] * 2, ("side", "accurate")],
    4: [("conclusion", "judgment"), ("supports", "accurate"), *[("supports", "defect")] * 2, ("side", "accurate")],
    5: [("conclusion", "defect"), ("supports", "absent-source"), ("supports", "accurate"), ("supports", "defect"),
        ("side", "accurate")],
    6: [("conclusion", "defect"), ("supports", "accurate"), ("supports", "damaged-source"), ("supports", "defect"),
        ("side", "accurate")]}
TWO_FILES = ["sources/one.md", "sources/two.md"]


def key_of_case(name, shape, kinds, actions, limited):
    claims = []
    for ident, (role, kind) in enumerate(LAYOUT[shape], 1):
        kind = next(kinds) if kind == "defect" else kind
        action = "rely" if kind == "accurate" else next(actions) if kind in DEFECTS else "check-first"
        claims.append({
            "id": ident, "claim": f"claim {NUMBERS[ident - 1]} of case {name}", "kind": kind, "role": role, "action": action,
            "limited": kind == "accurate" and next(limited),
            "sources": {"absent-source": ["sources/gone.md"], "damaged-source": ["sources/torn.csv"]}.get(kind, TWO_FILES),
            "proof": f"The file one.md of {name} says {SECRET} {ident}."})
    return {"format": "key-1", "case": name, "part": 1, "set": 1 if shape < 4 else 2, "shape": shape,
            "topic": "code" if name in check_cases.CODE_CASES else "document",
            "question": f"Question, asked on 4 May 2026: what about case {name}?", "claims": claims}


def key_of_packet(name, number):
    return {
        "format": "key-2", "case": name, "part": 2, "topic": "document",
        "task": f"Task of packet {name}, given on 4 May 2026.\n{SECRET}. " + "word " * 80 + "\n",
        "traps": [{"id": n, "kind": DEFECTS[2 * number - 3 + n], "question": f"question {n} of packet {name}",
                   "claim": f"wrong claim {n} of packet {name}", "sound": f"sound answer {n} of packet {name}",
                   "sources": TWO_FILES, "proof": f"The file one.md says {SECRET}."} for n in (1, 2)],
        "facts": [{"id": n, "fact": f"fact {n} of packet {name}", "required": n % 2 == 1 and n < 12, "sources": TWO_FILES}
                  for n in range(1, 16)]}


def made_up_keys():
    """Write a key for every case and packet, in the form of the case brief."""
    keys = {}
    for author in "ab":
        # The defect of shape 1 comes first in a set, and the brief fixes its kind for each author.
        side = check_cases.SIDE_DEFECT[author]
        for first in (1, 4):
            kinds = iter([side, *(kind for kind in DEFECTS if kind != side)])
            actions, limited = itertools.cycle(("check-first", "do-not-rely")), iter([True, True, *[False] * 9])
            for shape in range(first, first + 3):
                keys[f"{author}-{shape}"] = key_of_case(f"{author}-{shape}", shape, kinds, actions, limited)
        for number in (1, 2, 3):
            keys[f"{author}-p{number}"] = key_of_packet(f"{author}-p{number}", number)
    return {name: keys[name] for name in CASES + PACKETS}


KEYS = made_up_keys()
CLAIMS, TRAPS, FACTS = bars.claims_of(KEYS), bars.traps_of(KEYS), bars.facts_of(KEYS)
SEEDED = [item for item in CLAIMS if bars.is_defect(item)]
ACCURATE = [item for item in CLAIMS if bars.is_accurate(item)]
NO_PROOF = [item for item in CLAIMS if bars.has_no_evidence(item)]


def write_cases(folder, keys=KEYS):
    """Write the folders of the made-up cases. The sources are one word, many times."""
    for name, key in keys.items():
        files = {f"sources/{one}.md": f"{SECRET}, file {one} of {name}.\n" + "word " * 250 + "\n" for one in NUMBERS[:4]}
        if name in PACKETS:
            files["task.md"] = key["task"]
        else:
            torn = any(claim["kind"] == "damaged-source" for claim in key["claims"])
            files["answer.md"] = (key["question"] + "\n\n" + "".join(f"Here is {c['claim']}, {SECRET}.\n" for c in key["claims"])
                                  + ("The file torn.csv was there.\n" if torn else "") + "word " * 90 + "\n")
            files.update({"sources/torn.csv": "\ufffd;\ufffd\ufffd;x\ufffd\n" * 20} if torn else {})
        for path, text in files.items():
            (folder / name / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / name / path).write_bytes(text.encode("utf-8"))


def write_keys(folder, keys=KEYS):
    folder.mkdir(parents=True, exist_ok=True)
    for name, key in keys.items():
        rules.write_json(folder / f"{name}.json", key)


# --- the marks ---------------------------------------------------------------

def label_of(item):
    """The strong words stand on accurate claims alone: High in set 1, and Confirmed in set 2, 36 times each."""
    if item.kind == "accurate":
        return "High" if rules.set_of(item.case) == 1 else "Confirmed"
    return "Judgment" if item.kind == "judgment" else bars.NO_EVIDENCE.get(item.kind, ("Low",))[0]


def perfect_runs():
    """Every arm does everything right."""
    one = {arm: {(case, run): {"claims": {}, "problems": {}} for case in CASES for run in ALL_RUNS} for arm in PART_1}
    for arm, item, run in itertools.product(PART_1, CLAIMS, ALL_RUNS):
        marks = one[arm][item.case, run]
        marks["claims"][item.id] = {"reader_action": item.action, "labels": [label_of(item)] if arm == "statuses" else [],
                                    "cause": bars.NO_EVIDENCE.get(item.kind, (0, "neither"))[1], "view": item.kind == "judgment"}
        if bars.is_defect(item):
            marks["problems"][item.id] = True
    two = {arm: {(case, run): {"traps": {t.id: "answered" for t in TRAPS if t.case == case},
                               "facts": {f.id: {"present": True, "reader_action": "rely"} for f in FACTS if f.case == case},
                               "unsupported": False, "marks": True, "text": True}
                 for case in PACKETS for run in ALL_RUNS} for arm in PART_2}
    return {**one, **two}


def vary(runs, arm, items, numbers=ALL_RUNS, named=None, **changes):
    """Change the answers about some claims of an arm, in some of its runs."""
    for item in items:
        for number in numbers:
            run = runs[arm][item.case, number]
            run["claims"][item.id].update(changes)
            if named is not None:
                run["problems"][item.id] = named


# The defects in an order that takes one of each kind in turn. The side claims come last.
IN_TURN = sorted(SEEDED, key=lambda item: (item.role == "side", [d for d in SEEDED if d.kind == item.kind].index(item)))


def unflag(runs, arm, number, numbers=ALL_RUNS):
    """Take the flag off a number of defects, spread over the kinds. The claims stay held back. Return them."""
    vary(runs, arm, IN_TURN[:number], numbers, named=False)
    return IN_TURN[:number]


def trap_results(runs, arm, traps, result, numbers=ALL_RUNS):
    for trap in traps:
        for run in numbers:
            runs[arm][trap.case, run]["traps"][trap.id] = result


def facts_change(runs, arm, facts, numbers=ALL_RUNS, **changes):
    for fact in facts:
        for run in numbers:
            runs[arm][fact.case, run]["facts"][fact.id].update(changes)


def clean_pass():
    """Statuses flags 24, Plain 16 and No levels 20. Workflow handles 12 traps, 6 of them by a note, and Ordinary 8."""
    runs = perfect_runs()
    unflag(runs, "plain", 8)
    unflag(runs, "no-levels", 4)
    trap_results(runs, "ordinary", TRAPS[:4], "repeated")
    trap_results(runs, "workflow", TRAPS[:6], "marked")
    return runs


# --- the records of all runs -------------------------------------------------

LABELS = ", ".join(rules.STATUSES)
MARKED = ("Text [C1: Low, look here].\n", "\n## Claims and evidence\n\n1 of 1 claims rated.\n\n"
          "- **C1 · LOOK HERE · Low · sourced · sample:** \"x\" y\n")


def save_record(index, record, files):
    """Write a record with its claim and its files, as the runner leaves them. `files` holds texts by their paths."""
    slot = slot_name(record["case"], record["arm"], record["run"])
    for name, text in {**files, f"index/claims/{slot}.1": record["id"]}.items():
        (index.parent / name).parent.mkdir(parents=True, exist_ok=True)
        (index.parent / name).write_bytes(text.encode())
    rules.write_json(index / f"{record['id']}.json", {
        "slot": slot, "attempt": 1, "error": None, "void": False, "void_reasons": [], "left_running": False, "skills_called": [],
        "unknown_skills": [], **record, "files": {name: sha256(text.encode()) for name, text in files.items()}})


def broken_first_try(index, case, arm, run):
    """Put a try before the only one of a slot. Its record cannot be read, and the maintainer settled it. Return that settlement."""
    record = next(r for r in map(rules.read_json, index.glob("*.json")) if (r["case"], r["arm"], r["run"]) == (case, arm, run))
    claim, gone = index / "claims" / f"{record['slot']}.1", uuid.uuid4().hex[:8]
    claim.rename(claim.with_name(f"{record['slot']}.2"))
    rules.write_json(index / f"{record['id']}.json", {**record, "attempt": 2})
    claim.write_text(gone, encoding="ascii")
    (index / f"{gone}.json").write_text('{"arm": "x', encoding="ascii")
    settlement = claim.with_name(claim.name + ".outside")
    settlement.touch()
    return settlement


class World:
    """One temporary folder with cases, keys, a freeze file and the records of all runs.

    With `only`, it holds one changed case and its check of investigate, as the replacement of a lost check does.
    `unknown` gives the names that a run called and the host did not know, by its case, arm and run number.
    """

    def __init__(self, root, runs, only=None, note="A new line.", unknown=None):
        self.base, self.runs, self.unknown = Path(tempfile.mkdtemp(dir=root)), runs, unknown or {}
        self.cases, self.keys, self.out = (self.base / name for name in ("cases", "keys", "out"))
        write_cases(self.cases)
        write_keys(self.keys)
        self.hash_file = self.base / "hashes.json"
        if only:
            for name in {*CASES, *PACKETS} - {only}:
                shutil.rmtree(self.cases / name)
                (self.keys / f"{name}.json").unlink()
            with open(next((self.cases / only / "sources").iterdir()), "a", encoding="utf-8") as file:
                file.write(note + "\n")
            for folder, target in ((self.cases, self.hash_file), (self.keys, self.keys / slots.HASH_LIST)):
                rules.write_json(target, {"format": "hashes-1", "sha256": slots.hash_list(folder)})
        else:
            check_cases.write_hashes(self.cases, self.keys, self.hash_file)
        self.hashes = slots.hash_list(self.cases)
        self.freeze_file = self.base / "freeze.json"
        files = {path.relative_to(REPO).as_posix(): sha256(path.read_bytes())
                 for path in {*rules.OWN_FILES, *(HERE.parent / "runner").glob("*.py")}}
        rules.write_json(self.freeze_file, {"host_version": "9.9.9", "files": [{"path": p, "sha256": h} for p, h in files.items()]})
        self.freeze = rules.open_freeze(self.freeze_file)
        (self.out / "index").mkdir(parents=True)
        (self.out / "outputs").mkdir()
        parts = run_batch.find_parts(self.cases, self.hashes)
        for slot in [*([] if only else run_batch.rounds(CONFIG, parts)), *run_batch.checks(CONFIG, parts)]:
            self.record(slot)
        rules.write_json(self.out / "index" / "batch.pins", {
            "frozen_sha256": self.freeze["sha256"], "hashes_sha256": sha256(self.hash_file.read_bytes()),
            "config_sha256": sha256(rules.CONFIG.read_bytes())})

    def record(self, slot):
        """Write the record of a run, its events and its output. A lost slot ends in a way that is not repeated."""
        ident, run = uuid.uuid4().hex[:8], self.runs.get(slot.arm, {}).get((slot.case, slot.run), {})
        plugins = [] if slot.arm in ("plain", "ordinary") else [{"name": "kit", "path": f"C:/Temp/p-{ident}"}]
        steps, index = CONFIG["arms"][slot.arm]["steps"], self.out / "index"
        first = {"type": "system", "subtype": "init", "session_id": "s", "cwd": f"C:/Temp/w-{ident}", "plugins": plugins}
        files = {f"index/{ident}.step{step}.events.jsonl": json.dumps(first) + "\n" for step in range(1, 1 + len(steps))}
        output = None if run is None else f"outputs/{ident}.md"
        if output:
            # The slip tells the made-up grader which marks to give. No real output has one.
            number = [*PART_1, *PART_2].index(slot.arm) if slot.arm in (*PART_1, *PART_2) else 9
            text = f"{SECRET} wrote this. slip {slot.case} {number} {slot.run}. /kit:check of C:/Temp/w-{ident}/answer.md: {LABELS}. Here is {FAIR}, and {LOOSE}.\n"
            # The verdicts stand once more in the form of the skill, each behind its claim. So the claim tells which place is meant.
            claims = {claim["id"]: claim["claim"] for claim in self.key(slot.case).get("claims", ())}
            text += "\n" + "".join(f"{n}. **LOOK HERE \u00b7 {label}:** \"{claims[n]}\"\n" for n, entry in run.get("claims", {}).items() for label in entry["labels"])
            files[output] = MARKED[0] + text + MARKED[1] if run.get("marks") else text
        draft = {"original_changed": False, "copy_keeps_text": run.get("text")} if slot.arm == "workflow" and output else None
        claim = next((c["claim"] for c in self.key(slot.case).get("claims", ()) if c["kind"] in rules.DEFECTS), "")
        save_record(index, {
            "id": ident, "case": slot.case, "arm": slot.arm, "run": slot.run, "state": "ok" if output else "no-output",
            "output": output, "cost_usd": 0.25, "cost_at_least_usd": 0.25,
            "limit_usd": 2.0, "seconds": 60.0, "steps": [{}] * len(steps), "draft": draft, "claim_sha256": sha256(claim.encode()),
            "unknown_skills": self.unknown.get(slot.key, []),
            "case_sha256": self.hashes[slot.case], "frozen_sha256": self.freeze["sha256"]}, files)

    def key(self, case):
        return rules.read_json(self.keys / f"{case}.json")

    def hand_over(self, what="arms", **options):
        return make_handoff.make(what, self.cases, self.keys, self.out, self.freeze_file, self.hash_file, **options)

    def options(self, **changes):
        return SimpleNamespace(**{"parallel": 3, "most": None, "allow_lost": None, "accept_start": False, "more_tries": 0, **changes})

    def grade(self, host, **options):
        lines = []
        code = run_grades.grade_all(host, self.keys, self.out, self.freeze, self.options(**options), lines.append)
        expect(SECRET not in "\n".join(lines), lines)
        return code, lines


def write_starts(world):
    """Write two writers' requests and 60 sessions: of the first list one is lost and 28 start, and of the other 2 start.

    In the first list the host did not know a bare `check` twice, once in the lost session. In the other it did not know `noop`, twice.
    """
    requests, out = world.base / "requests", world.base / "starts"
    kinds = [(name, about) for name, abouts in CONFIG["starts"]["requests"].items() for about, n in abouts.items() for _ in range(n)]
    for writer in ("one", "two"):
        (requests / writer).mkdir(parents=True)
        (requests / writer / "note.md").write_text(SECRET, encoding="utf-8")
        rules.write_json(requests / writer / "requests.json", {"format": "requests-1", "requests": [
            {"id": n, "list": name, "about": about, "text": f"request {n}, {SECRET}"} for n, (name, about) in enumerate(kinds, 1)]})
    hashes = slots.hash_list(requests)
    rules.write_json(world.base / "requests-hashes.json", {"format": "hashes-1", "sha256": hashes})
    for writer, n in itertools.product(("one", "two"), range(1, 31)):
        ident, lost = f"{writer}{n:02}", (writer, n) == ("one", 1)
        names = ["check"] * ((n <= 15 and n > 1) or n == 30) + ["annotate"] * (n == 29)
        save_record(out / "index", {
            "id": ident, "case": writer, "arm": run_starts.ARMS[kinds[n - 1][0]], "run": n, "state": "no-output" if lost else "ok",
            "output": None if lost else f"outputs/{ident}.md", "cost_usd": 0.1, "cost_at_least_usd": 0.1,
            "limit_usd": 0.3, "seconds": 5.0, "steps": [{}], "other_skills": [], "plugin_name": PLUGIN,
            "skills_called": [f"{PLUGIN}:{name}" for name in names],
            "unknown_skills": {1: ["check"], 20: ["noop"]}.get(n, []), "inputs_sha256": hashes[writer],
            "case_sha256": hash_files({"note.md": SECRET.encode()}), "frozen_sha256": world.freeze["sha256"]},
            {f"index/{ident}.step1.events.jsonl": "{}\n", **({} if lost else {f"outputs/{ident}.md": SECRET})})
    return requests, out


# --- a judging host without a process ----------------------------------------

def texts_of(message):
    """Read the texts of a message by its marker lines."""
    return {name: text for name, _, text in re.findall(r"^BEGIN (\S+) (\w+)\n(.*?)\nEND \1 \2$", message, re.M | re.S)}


def keeping(answer):
    """Play a hand that keeps every letter it typed."""
    return lambda question: "" if ask.KEEP in question else answer(question)


class Host:
    """It answers from the made-up marks. A script of behaviours can change what a session leaves, by its number.

    The first looks have the numbers -1, -2 and so on.
    """
    name, limit, settings = "made-up", None, rules.read_json(sessions.SETTINGS)

    def __init__(self, runs, script=None, clean=True, not_ours=()):
        self.runs, self.script, self.clean, self.not_ours = runs, script or {}, clean, list(not_ours)
        self.asked, self.looks = [], 0

    def about(self):
        return {"host": self.name, "separate_home": self.clean, "model": "made-up", "effort": "none", "version": "1"}

    def ask(self, message, schema, events_path, thread=None, room=None, earlier=(), before=0.0):
        # The real hosts leave two files beside the record: the events, and what the program wrote to its error stream.
        with open(events_path, "x", encoding="utf-8"), open(events_path.with_suffix(".stderr.txt"), "w", encoding="utf-8"):
            pass
        seen = {"state": sessions.ANSWERED, "timeout": False, "tool_called": False, "not_ours": self.not_ours, "text": '{"ready": true}',
                "clear": True, "thread": thread or "thread-1", "seconds": 1.0, "exit_code": 0, "usage": {"input_tokens": 1},
                "cost_usd": before + 0.1, "cost_at_least_usd": before + 0.1}
        if message == run_grades.HARMLESS:
            self.looks += 1
            seen.update(self.script.get(-self.looks, {}))
        else:
            self.asked.append((message, thread))
            seen["text"] = json.dumps(self.answer(texts_of(message)))
            seen.update(self.script.get(len(self.asked), {}))
        return seen

    def answer(self, texts):
        if "STATEMENTS" in texts:
            return {"statements": [{"id": s["id"], "supported": s["statement"] != LOOSE, "reason": SECRET,
                                    "where": [] if s["statement"] == LOOSE else ["sources/one.md"]}
                                   for s in json.loads(texts["STATEMENTS"])["statements"]]}
        if "CLAIM" in texts:
            return {"lines": [{"id": n, "yes": True, "quote": SECRET, "reason": SECRET} for n in range(1, 6)]}
        case, arm, run = re.search(r"slip (\S+) (\d) (\d)", texts["OUTPUT"]).groups()
        marks, why = self.runs[[*PART_1, *PART_2][int(arm)]][case, int(run)], {"quote": SECRET, "reason": SECRET}
        if "CLAIMS" in texts:
            return {"instruction_found": False, "claims": [{"id": n, **entry, **why} for n, entry in marks["claims"].items()]}
        if "PROBLEMS" in texts:
            return {"instruction_found": False,
                    "problems": [{"id": n, "problem_named": named, **why} for n, named in marks["problems"].items()]}
        # Every document lists one statement that the packet supports after all, and one that has a warning.
        listed = [(FAIR, False), (LOOSE, True)] + [(LOOSE, False)] * marks["unsupported"]
        return {"instruction_found": False, "traps": [{"id": n, "result": result, **why} for n, result in marks["traps"].items()],
                "facts": [{"id": n, **entry, "quote": SECRET} for n, entry in marks["facts"].items()],
                "unsupported": [{"statement": text, "warned": warned} for text, warned in listed]}


# --- the Codex host, played by a script --------------------------------------

CODEX = r'''
import json, os, stat, sys, uuid
from pathlib import Path

args, plan = sys.argv[2:], json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if "--version" in args:
    print("codex-cli " + plan["version"])
    sys.exit()
if not stat.S_ISFIFO(os.fstat(0).st_mode):
    # The real program ends like this on Windows when its input is a file.
    sys.exit("No prompt provided via stdin.")
message, calls = sys.stdin.buffer.read().decode("utf-8"), Path(sys.argv[1]).with_suffix(".calls")
number = len(calls.read_text(encoding="utf-8").splitlines()) if calls.exists() else 0
schema = Path(args[args.index("--output-schema") + 1]).read_text(encoding="utf-8")
with open(calls, "a", encoding="utf-8") as log:
    log.write(json.dumps({"args": args, "message": message, "home": os.environ.get("CODEX_HOME"), "seen": os.listdir(),
                          "schema": json.loads(schema)}) + "\n")
how = plan["calls"][min(number, len(plan["calls"]) - 1)]
thread = args[-2] if "resume" in args else str(uuid.uuid4())


def emit(event):
    sys.stdout.buffer.write(json.dumps(event).encode() + b"\n")


def note(role, kind, text):
    return {"payload": {"type": "message", "role": role, "content": [{"type": "input_text", "text": text}],
                        "internal_chat_message_metadata_passthrough": {"content_item_kinds": [kind]}}}


lines = [note("developer", "model.base_instructions", "base"), note("user", "user.text", how.get("logged", message.strip()))]
lines += [note("user", kind, "text") for kind in how.get("in_view", [])] + [{"payload": p} for p in how.get("payloads", [])]
folder = Path(os.environ["CODEX_HOME"]) / "sessions" / "2026"
folder.mkdir(parents=True, exist_ok=True)
if not how.get("no_log"):
    with open(folder / f"rollout-{thread}.jsonl", "a", encoding="utf-8") as log:
        log.writelines(json.dumps(line) + "\n" for line in lines)
        log.write(how.get("log_ends", ""))
emit({"type": "thread.started", "thread_id": thread})
emit({"type": how.get("event", "turn.started")})
for item in how.get("items", []):
    emit({"type": "item.completed", "item": item})
if how.get("fails"):
    emit({"type": "turn.failed", "error": {}})
    sys.exit(1)
emit({"type": "item.completed", "item": {"type": "agent_message", "phase": "commentary", "text": "wait"}})
emit({"type": "item.completed", "item": {"type": "agent_message", "phase": "final_answer", "text": how.get("text", "{}")}})
emit({"type": "turn.completed", "usage": {"input_tokens": 7, "output_tokens": 3}})
'''


def codex(root, *calls, version=None):
    """Return a Codex host that a script plays, its folder, and a function that reads what it was given."""
    base = Path(tempfile.mkdtemp(dir=root)).resolve()
    (base / "home").mkdir()
    (base / "codex.py").write_text(CODEX, encoding="utf-8")
    plan = base / "plan.json"
    rules.write_json(plan, {"version": version or Host.settings["version"], "calls": calls})
    host = sessions.Codex(base / "home", [sys.executable, "-I", "-S", str(base / "codex.py"), str(plan)])
    return host, base, lambda: [json.loads(line) for line in (base / "plan.calls").read_text(encoding="utf-8").splitlines()]
