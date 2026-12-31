"""Start the three other kinds of judging session: for the cases, for statements, and for investigate.

Usage: python run_checks.py cases a CASES KEYS --frozen FILE [--codex-home FOLDER]
       python run_checks.py cases b CASES KEYS --frozen FILE --cap DOLLARS
       python run_checks.py statements CASES KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER]
       python run_checks.py investigate KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER]
Exit code 0: nothing is left to do. 1 or 2: nothing was started. Above 2: see README.md.
Every answer is saved in the keys folder. The screen shows case names and counts. For the cases it also shows
claim numbers and the names of broken rules.
"""
import argparse
import json
import math
import random
import re
import shutil
import sys
import tempfile
from bisect import bisect_right
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import draw  # noqa: E402
import rules  # noqa: E402
import run_grades  # noqa: E402
import sessions  # noqa: E402
import slots  # noqa: E402
from check_grades import LOST, OPEN, SOUND  # noqa: E402
from rules import BRIEF, CASES, HERE, PACKETS, Refused, sha256, tell  # noqa: E402
from run_grades import Job  # noqa: E402

PROMPTS = {name: HERE / "prompts" / f"{file}.md" for name, file in
           (("cases", "check-cases"), ("statements", "check-statements"), ("investigate", "judge-reply"))}


# --- the check of the cases (bars.md, "The check of the cases") --------------

CASE, FACTS, KEY = "A case", "A packet, before its key", "A packet, with its key"


def share(author):
    """The messages of one share, in order. A packet has two: its key comes only after the session's own facts."""
    return ([(name, CASE) for name in CASES if name[0] == author]
            + [(name, step) for name in PACKETS if name[0] == author for step in (FACTS, KEY)])


def job_name(name, section):
    return name + {CASE: "", FACTS: "-1-facts", KEY: "-2-key"}[section]


def case_message(cases, keys, pins, name, section, first):
    """Build one message. The first one of a conversation also holds the opening of the prompt and the whole brief.

    `pins` holds the hashes from the start of the check. What is sent is compared with them.
    """
    opening, parts = rules.prompt_parts(PROMPTS["cases"])
    texts = {"BRIEF": BRIEF.read_text(encoding="utf-8")} if first else {}
    if section != KEY:
        texts.update(rules.read_folder(cases / name, pins["cases"][name]))
    if section != FACTS:
        key = (keys / f"{name}.json").read_bytes()
        if sha256(key) != pins["keys"][name]:
            raise Refused(f"the key of {name} changed during the check")
        texts["KEY"] = key.decode("utf-8")
    return sessions.build_message((opening if first else "") + parts[section], texts)


def case_faults(section, answer):
    """Check the numbers in an answer. The schema has already closed the list of rules."""
    if section == CASE:
        fine = [c["id"] for c in answer["claims"]] == [1, 2, 3, 4, 5] and all(0 <= f["claim"] <= 5 for f in answer["faults"])
        return [] if fine else ["the numbers are not exact and complete, or not in order"]
    return [] if section == KEY or answer["facts"] else ["there is no fact"]


def findings(keys, section, name, answer):
    """Turn an answer into corrections. A different action is a fault, also when the session did not list it."""
    if section == CASE:
        found = [{"case": name, "claim": f["claim"], "rule": f["rule"], "what": f["what"], "correction": f["correction"]}
                 for f in answer["faults"]]
        listed = {f["claim"] for f in answer["faults"] if f["rule"] == "action"}
        for mine, its in zip(keys[name]["claims"], answer["claims"]):
            if mine["action"] != its["action"] and mine["id"] not in listed:
                found.append({"case": name, "claim": mine["id"], "rule": "action", "correction": "",
                              "what": f"The check ended at `{its['action']}`, and the key says `{mine['action']}`."})
        return found
    return ([{"case": name, "item": f"{f['item']} {f['id']}".removesuffix(" 0"), "rule": f["rule"], "what": f["what"],
              "correction": f["correction"]} for f in answer["faults"]]
            + [{"case": name, "item": "facts", "rule": "missing-fact", "what": f["fact"],
                "correction": "Add this fact if the packet supports it: " + ", ".join(f["sources"])}
               for f in answer["missing_facts"]])


def spent(records):
    """What all these sessions cost. The host reports the total of a conversation, so each message cost what it added.

    One without a certain cost counts with all the money that it was allowed, or with more if more was reported.
    """
    return sum(max(record["limit_usd"] or 0, record["cost_at_least_usd"] - record["before_usd"]) if record["cost_usd"] is None
               else record["cost_usd"] - record["before_usd"] for record in records)


def money_left(host, cap, records):
    """Give the next session what is left under the cap. Say whether anything is."""
    if cap is None:
        return True
    host.limit = round(cap - spent(records), 4)
    return host.limit > 0


def check_cases(host, author, cases, keys_folder, args, say=tell, frozen=None):
    """Hold one conversation about a share. A broken message is sent once more, in the same conversation.

    `frozen` is the hash of the freeze file. A share that was begun under one freeze never goes on under another.
    """
    folder, messages = keys_folder / "checks" / author, share(author)
    most = rules.read_json(sessions.SETTINGS)["tries"]
    folder.mkdir(parents=True, exist_ok=True)
    try:
        keys = {name: rules.read_json(keys_folder / f"{name}.json") for name in dict.fromkeys(name for name, _ in messages)}
        listed = slots.hash_list(cases)
        hashes = {name: listed[name] for name in keys}
    except (KeyError, OSError, ValueError):
        raise Refused("a case or a key of this share is missing or cannot be read. Run check_cases.py first") from None
    cap_used = "Stopped (cap). The same command with a higher --cap goes on."
    with slots.only_one(folder):
        check_grades.reconcile(folder)
        pins = {"about": host.about(), "cases": hashes, "keys": {n: sha256((keys_folder / f"{n}.json").read_bytes()) for n in keys},
                "frozen_sha256": frozen}
        if (folder / "pins").exists() and (kept := rules.read_json(folder / "pins")) != pins:
            if any(kept.get(name) != pins[name] for name in ("about", "frozen_sha256")):
                raise Refused("the check of this share began with another freeze file, or with another setup of the host")
            raise Refused("this share was checked before, or it changed during the check. The author corrects it once")
        rules.write_json(folder / "pins", pins)
        if not money_left(host, args.cap, check_grades.saved_tries(folder, run_grades.LOOK)):
            say(cap_used)
            return 5
        if args.accept_start:
            check_grades.accept(folder)
        records = run_grades.first_look(host, folder, args, say)
        room = folder / "room"
        if not room.exists():
            rules.write_json(room, tempfile.mkdtemp(prefix="r-"))
        thread, earlier, found, trouble = None, set(), [], 0
        for name, section in messages:
            job = Job(job_name(name, section), rules.schema_of(PROMPTS["cases"], section),
                      lambda: case_message(cases, keys_folder, pins, name, section, thread is None),
                      lambda answer: case_faults(section, answer))
            tries = run_grades.take_up(host, folder, {job.name: job}, earlier)[job.name]
            while True:
                if run_grades.unaccepted(host, folder, args, tries):
                    raise Refused("a session received something that is not ours, and that nobody has accepted yet")
                if (state := check_grades.standing(tries, most)) != OPEN:
                    break
                if (folder / "stop").exists():
                    (folder / "stop").unlink()
                    say("Stopped (asked). The same command goes on.")
                    return 3
                if not money_left(host, args.cap, records + tries):
                    say(cap_used)
                    return 5
                before = max((one["cost_at_least_usd"] for one in records + tries if thread and one["thread"] == thread), default=0.0)
                record = run_grades.ask_once(host, folder, job, before, thread=thread, room=rules.read_json(room), earlier=earlier)
                tries.append(record)
                say(f"{job.name}: {record['state']}" + (f" ({check_grades.by_sort(record['faults'])})" if record["faults"] else ""))
                trouble = trouble + 1 if record["state"] == "outside" else 0
                if trouble >= 2:
                    say("Stopped (outside). Two sessions in a row had trouble outside the check. The same command goes on.")
                    return 9
                if record["state"] == "failed" and thread is None:
                    # Nothing was settled yet, so the retry may begin a new conversation with the whole brief.
                    continue
                earlier.add(record["message_sha256"])
            records += tries
            if state == LOST:
                say(f"Stopped (lost). {job.name} got no usable answer twice. The maintainer decides how to go on."
                    + (f" ${spent(records):.2f} of the cap is used." if args.cap is not None else ""))
                return 8
            sound = next(record for record in tries if record["state"] == SOUND)
            thread = sound["thread"]
            earlier |= {record["message_sha256"] for record in tries}
            if section != FACTS:
                found += findings(keys, section, name, sound["answer"])
        # The author changes a case because of these answers, so each one needs a clean session or the maintainer's yes.
        check_grades.check_accepted(folder)
        shutil.rmtree(rules.read_json(room), ignore_errors=True)
        rules.write_json(keys_folder / "checks" / f"corrections-{author}.json",
                         {"format": "corrections-1", "author": author, "corrections": found})
        for one in found:
            say(f"{one['case']}, " + (f"claim {one['claim']}" if one.get("claim") else one.get("item", "the case")) + f": {one['rule']}")
        say(f"{len(found)} faults. The author gets the name of the file corrections-{author}.json, and corrects once.")
    return 0


# --- the check of statements (bars.md, "Statements without support") ---------

# What stands before the text of an entry, or of a line inside it. It would show the arm, as a mark would.
HEAD = re.compile(rf"[ \t]*(?:- )?\*\*(?:C\d+(?: \u00b7 LOOK HERE)? \u00b7 (?:{rules.WORDS}){rules.BEHIND}|Checked|Gap|Safer wording|Next):\*\* ")
QUOTED = re.compile(r"\"(.+?)[.,;!?]?\"[.,;!?]?(?=\s|\Z)")


def bare(text):
    """Return a statement or a note in one line, without marks and without the head at its start."""
    text = check_grades.without_marks(text)
    head = HEAD.match(text)
    return rules.one_blank(text[head.end():] if head else text)


def notes_of(section, body):
    """Return the notes of the evidence section, each as its whole text and as what the checker may see of it.

    The head goes. A quoted claim behind the head of an entry goes too if the body holds it, because it says nothing new.
    """
    found = []
    for _, note in rules.blocks(section, rules.NOTES):
        text = bare(note)
        claim = rules.ENTRY.match(note) and QUOTED.match(text)
        found.append((rules.one_blank(note), text[claim.end():].strip() if claim and claim[1] in body else text))
    return found


def places(words, parts):
    """Return what the checker sees of each part that holds these words. Words that run over several parts bring all of them.

    A part is a header row, the text to search and the text to show.
    """
    starts, at = [], 0
    for _, text, _ in parts:
        starts.append(at)
        at += len(text) + 1
    whole, exact = " ".join(text for _, text, _ in parts), re.escape(words)
    # A place where they are only a part of longer words counts if there is no other.
    spots = [found.start() for found in re.finditer(rf"(?<!\w){exact}(?!\w)", whole)] or \
            [found.start() for found in re.finditer(exact, whole)]
    covered = [parts[bisect_right(starts, spot) - 1:bisect_right(starts, spot + len(words) - 1)] for spot in spots]
    return ["\n".join(filter(None, (some[0][0], " ".join(shown for _, _, shown in some)))) for some in covered]


def passages(statement, output):
    """Return every paragraph, table row and note of a neutral copy in which a statement stands. A row comes below its header row.

    The grader may leave out a limit, and the checker must see it. So nothing is cut into sentences.
    """
    text, words = check_grades.without_marks(output), bare(statement)
    cut = rules.evidence_section(text)
    cut = len(text) if cut < 0 else cut
    body = [(rules.one_blank(head), rules.one_blank(block), rules.one_blank(block)) for head, block in rules.blocks(text[:cut])]
    notes = notes_of(text[cut:], rules.one_blank(text[:cut]))
    # Words that run into a head, or out of a quoted claim, are found only in the whole notes.
    found = words and (places(words, [*body, *(("", shown, shown) for _, shown in notes if shown)])
                       or places(words, [*body, *(("", whole, shown) for whole, shown in notes)]))
    if not found:
        raise Refused("a listed statement does not stand in the copy that its grader saw")
    return list(dict.fromkeys(found))


def listed_statements(table, states, keys_folder):
    """Collect every statement that a grader copied, for each packet: the grading, its place, the words and the passages around them.

    The seed gives their order, which tells nothing. So the scoring finds the same list again from the same gradings.
    """
    found, rng = {}, random.Random(rules.read_json(rules.CONFIG)["batch"]["seed"])
    for slot in table["slots"]:
        if "C" in slot["folders"] and not check_grades.is_lost(slot, states):
            name = slot["folders"]["C"]
            answer = check_grades.sound_answer(check_grades.saved_tries(keys_folder / "grades", name))
            output = rules.read_folder(keys_folder / "handover" / name, table["handed_sha256"][name])["output.md"]
            found.setdefault(slot["case"], []).extend((name, place, entry["statement"], passages(entry["statement"], output))
                                                      for place, entry in enumerate(answer["unsupported"]))
    return {case: sorted(sorted(found[case]), key=lambda _: rng.random()) for case in sorted(found)}


def digests(listed):
    """One hash for each packet, of its statements in order: the grading, the place, the words and the passages of each."""
    return {case: sha256(json.dumps(entries).encode()) for case, entries in listed.items()}


def statement_job(cases, hashes, case, listed):
    """The session gets the packet that the arms had, and each statement with its passages. Nothing shows the marks of a copy."""
    given = {"statements": [{"id": number, "statement": bare(text), "passages": around}
                            for number, (_, _, text, around) in enumerate(listed, 1)]}
    texts = {**rules.read_folder(cases / case, hashes[case]), "STATEMENTS": json.dumps(given, ensure_ascii=False, indent=2)}

    def faults(answer):
        if [entry["id"] for entry in answer["statements"]] != list(range(1, len(listed) + 1)):
            return ["the numbers are not exact and complete, or not in order"]
        return [f"statement {entry['id']}: `where` does not name a file of the packet, or it is not empty"
                for entry in answer["statements"]
                if bool(entry["where"]) != entry["supported"] or not set(entry["where"]) <= set(texts) - {"STATEMENTS"}]
    prompt = PROMPTS["statements"]
    return Job(case, rules.schema_of(prompt, "The task"),
               lambda: sessions.build_message(prompt.read_text(encoding="utf-8"), texts), faults)


def check_statements(host, cases, keys_folder, out, args, say=tell):
    """Ask one new session for each packet. A packet without a listed statement needs none.

    When a session and its retry both fail, the results stay closed. `--more-tries` then goes on with that packet.
    """
    host.settings = {**host.settings, "tries": host.settings["tries"] + args.more_tries}
    table, states = draw.open_results(keys_folder, out, args.allow_lost, check_grades.STATEMENTS, args.accept_start)
    listed = listed_statements(table, states, keys_folder)
    jobs = {case: statement_job(cases, table["cases_sha256"], case, entries) for case, entries in listed.items() if entries}
    code = run_grades.carry_out(host, keys_folder / check_grades.STATEMENTS, jobs, {"slots": []}, 0,
                                {"table_sha256": run_grades.table_hash(out, "arms"), "statements_sha256": digests(listed)}, args, say)
    failed = [case for case in jobs if check_grades.standing(check_grades.saved_tries(keys_folder / check_grades.STATEMENTS, case),
                                                             host.settings["tries"]) == LOST]
    if code or not failed:
        return code
    say(f"No sound answer for {', '.join(failed)}. The results stay closed until this check has succeeded. "
        "The maintainer decides, and --more-tries N goes on.")
    return 8


# --- the judge of investigate (bars.md, "The six checks of investigate") -----

LISTS = {"investigate-plan": "The reply is a plan", "investigate": "The reply is a finding"}


def reply_job(folder, arm, table):
    """The judge gets the output, the claim's entry from the key, and the list for this form."""
    prompt = PROMPTS["investigate"]
    opening, parts = rules.prompt_parts(prompt)
    texts = rules.read_folder(folder, table["handed_sha256"][folder.name])
    claim, output = texts["claim.json"], texts["output.md"]

    def faults(answer):
        if [entry["id"] for entry in answer["lines"]] != [1, 2, 3, 4, 5]:
            return ["the numbers are not exact and complete, or not in order"]
        wrong = {entry["id"]: check_grades.quoted(entry["quote"], output, not entry["yes"] or entry["id"] == 5)
                 for entry in answer["lines"]}
        return [f"line {number}: {fault}" for number, fault in wrong.items() if fault]
    return Job(folder.name, rules.schema_of(prompt, "Your answer"),
               lambda: sessions.build_message(opening + parts[LISTS[arm]] + parts["Your answer"], {"CLAIM": claim, "OUTPUT": output}),
               faults)


def judge_replies(host, keys_folder, out, args, say=tell):
    allowed = check_grades.clear(keys_folder, out, args.allow_lost, rules.ANSWERS["investigate"], args.accept_start)
    table = rules.read_json(out / rules.TABLES["investigate"])
    jobs = {slot["folders"]["claim"]: reply_job(keys_folder / "handover-investigate" / slot["folders"]["claim"], slot["arm"], table)
            for slot in table["slots"] if slot["id"]}
    return run_grades.carry_out(host, keys_folder / "investigate", jobs, table, allowed,
                                {"table_sha256": run_grades.table_hash(out, "investigate")}, args, say,
                                check_grades.lost_beside("investigate", keys_folder, out))


# --- the commands ------------------------------------------------------------

def dollars(text):
    """Read a cap. It is a plain number above zero, so that it can stop something."""
    number = float(text)
    if not 0 < number < math.inf:
        raise argparse.ArgumentTypeError("a number above zero")
    return number


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="what", required=True)
    for name, text in (("cases", "check the cases and keys of one author"), ("statements", "check the listed statements"),
                       ("investigate", "judge the six replies")):
        command = commands.add_parser(name, help=text)
        if name == "cases":
            command.add_argument("author", choices=rules.AUTHORS, help="the author whose share is checked")
        if name != "investigate":
            command.add_argument("cases", help="the folder that holds one folder for each case")
        command.add_argument("keys", help="the keys folder, outside the repository")
        if name != "cases":
            command.add_argument("out", help="the output folder of the runs")
            check_grades.add_lost_option(command)
        command.add_argument("--frozen", required=True, help="the freeze file")
        run_grades.add_host_options(command)
        if name == "statements":
            command.add_argument("--more-tries", type=int, default=0, metavar="N",
                                 help="the maintainer's decision to go on with a packet whose check failed twice")
        if name == "cases":
            command.add_argument("--cap", type=dollars, metavar="DOLLARS", help="dollars for the check of author b, which runs in Claude Code")
            command.add_argument("--claude", help="path of the claude program")
    args = parser.parse_args(argv)
    keys = rules.private_folder(args.keys)
    freeze = rules.open_freeze(args.frozen)
    if args.what == "cases":
        # The other model checks each share: Codex for author a, and Claude Code for author b.
        if (args.author == "b") != (args.cap is not None):
            raise Refused("the check of author b needs --cap, and the check of author a takes none")
        host = run_grades.find_host(args) if args.author == "a" else \
            sessions.Claude(args.cap, [args.claude] if args.claude else None)
        if args.author == "b" and host.version != freeze["host_version"]:
            raise Refused(f"the host is {host.version}, not {freeze['host_version']}")
        return check_cases(host, args.author, rules.named(args.cases, "the cases folder"), keys, args, frozen=freeze["sha256"])
    host, out = run_grades.find_host(args), rules.named(args.out, "the output folder")
    if args.what == "statements":
        return check_statements(host, Path(args.cases).resolve(), keys, out, args)
    return judge_replies(host, keys, out, args)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
