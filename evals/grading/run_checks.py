"""Start the three other kinds of judging session: for the cases, for statements, and for investigate.

Usage: python run_checks.py cases a|b CASES KEYS --frozen FILE [--codex-home FOLDER] [--cap DOLLARS]
       python run_checks.py statements CASES KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER]
       python run_checks.py investigate KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER]
Exit code 0: nothing is left to do. 1 or 2: nothing was started. Above 2: see README.md.
Every answer is saved in the keys folder. The screen shows case names, claim numbers, rule names and counts.
"""
import argparse
import json
import random
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import draw  # noqa: E402
import make_handoff  # noqa: E402
import rules  # noqa: E402
import run_grades  # noqa: E402
import sessions  # noqa: E402
import slots  # noqa: E402
from check_grades import LOST, OPEN, SOUND  # noqa: E402
from rules import BRIEF, CASES, HERE, PACKETS, Refused, tell  # noqa: E402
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


def case_message(cases, keys, name, section, first):
    """Build one message. The first one of a conversation also holds the opening of the prompt and the whole brief."""
    opening, parts = rules.prompt_parts(PROMPTS["cases"])
    texts = {"BRIEF": BRIEF.read_text(encoding="utf-8")} if first else {}
    if section != KEY:
        texts.update(rules.case_texts(cases / name))
    if section != FACTS:
        texts["KEY"] = (keys / f"{name}.json").read_bytes().decode("utf-8")
    return sessions.build_message((opening if first else "") + parts[section], texts)


def case_faults(section, answer):
    """Check the numbers in an answer. The schema has already closed the list of rules."""
    if section == CASE:
        fine = [c["id"] for c in answer["claims"]] == [1, 2, 3, 4, 5] and all(0 <= f["claim"] <= 5 for f in answer["faults"])
        return [] if fine else ["the numbers are not exact, complete and in order"]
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
    """What a conversation cost. Its host counts the whole of it, so the highest total of a session counts.

    A session without a known cost counts with all the money that it was allowed.
    """
    totals = Counter()
    for record in records:
        known = record.get("cost_usd")
        ident = record.get("thread") if known is not None else f"unknown {id(record)}"
        totals[ident] = max(totals[ident], record.get("limit_usd") or 0 if known is None else known)
    return sum(totals.values())


def check_cases(host, author, cases, keys_folder, args, say=tell):
    """Hold one conversation about a share. A broken message is sent once more, in the same conversation."""
    folder, messages = keys_folder / "checks" / author, share(author)
    most = rules.read_json(sessions.SETTINGS)["tries"]
    folder.mkdir(parents=True, exist_ok=True)
    try:
        keys = {name: rules.read_json(keys_folder / f"{name}.json") for name in dict.fromkeys(name for name, _ in messages)}
        listed = slots.hash_list(cases)
        hashes = {name: listed[name] for name in keys}
    except (KeyError, OSError, ValueError):
        raise Refused("a case or a key of this share is missing or cannot be read. Run check_cases.py first") from None
    with slots.only_one(folder):
        pins = {"about": host.about(), "cases": hashes, "keys": {n: rules.sha256((keys_folder / f"{n}.json").read_bytes()) for n in keys}}
        if (folder / "pins").exists() and rules.read_json(folder / "pins") != pins:
            raise Refused("this share was checked before, or it changed during the check. The author corrects it once")
        rules.write_json(folder / "pins", pins)
        sessions.first_look(host, folder, args.accept_start, say)
        room = folder / "room"
        if not room.exists():
            rules.write_json(room, tempfile.mkdtemp(prefix="r-"))
        thread, earlier, records, found, trouble = None, set(), [], [], 0
        for name, section in messages:
            job = Job(job_name(name, section), rules.schema_of(PROMPTS["cases"], section),
                      lambda: case_message(cases, keys_folder, name, section, thread is None),
                      lambda answer: case_faults(section, answer))
            tries = run_grades.take_up(host, folder, {job.name: job})[job.name]
            while (state := check_grades.standing(tries, most)) == OPEN:
                if (folder / "stop").exists():
                    (folder / "stop").unlink()
                    say("Stopped (asked). The same command goes on.")
                    return 3
                if args.cap is not None:
                    host.limit = round(args.cap - spent(records + tries), 4)
                    if host.limit <= 0:
                        say("Stopped (cap). The same command with a higher --cap goes on.")
                        return 5
                record = run_grades.ask_once(host, folder, job, thread=thread, room=rules.read_json(room), earlier=earlier)
                tries.append(record)
                say(f"{job.name}: {record['state']}" + "".join(f"; {rule}" for rule in record["faults"]))
                trouble = trouble + 1 if record["state"] == "outside" else 0
                if record["not_ours"] and record["state"] != "outside" and host.about()["separate_home"] and not args.accept_start:
                    raise Refused("a session received something that is not ours")
                if trouble >= 2:
                    say("Stopped (outside). Two sessions in a row had trouble outside the check. The same command goes on.")
                    return 9
                if record["state"] == "failed" and thread is None:
                    # Nothing was settled yet, so the retry may begin a new conversation with the whole brief.
                    continue
                earlier.add(record["message_sha256"])
            records += tries
            if state == LOST:
                say(f"Stopped (lost). {job.name} got no usable answer twice. The maintainer decides how to go on.")
                return 8
            sound = next(record for record in tries if record["state"] == SOUND)
            thread = sound["thread"]
            earlier |= {record["message_sha256"] for record in tries}
            if section != FACTS:
                found += findings(keys, section, name, sound["answer"])
        shutil.rmtree(rules.read_json(room), ignore_errors=True)
        rules.write_json(keys_folder / "checks" / f"corrections-{author}.json",
                         {"format": "corrections-1", "author": author, "corrections": found})
        for one in found:
            say(f"{one['case']}, " + (f"claim {one['claim']}" if one.get("claim") else one.get("item", "the case")) + f": {one['rule']}")
        say(f"{len(found)} faults. The author gets the name of the file corrections-{author}.json, and corrects once.")
    return 0


# --- the check of statements (bars.md, "Statements without support") ---------

MAP = "statements-map.json"


def listed_statements(table, states, grades):
    """Collect every statement that a grader listed, for each packet: the grading, its place and the words."""
    found = {}
    for slot in table["slots"]:
        if "C" in slot["folders"] and not draw.is_lost(slot, states):
            name = slot["folders"]["C"]
            answer = check_grades.sound_answer(check_grades.saved_tries(grades, name))
            found.setdefault(slot["case"], []).extend(
                (name, place, entry["statement"]) for place, entry in enumerate(answer["unsupported"]))
    return found


def shuffle_statements(found, seed):
    """Put the statements of each packet in an order that tells nothing, and number them."""
    rng = random.Random(seed)
    return {case: sorted(sorted(found[case]), key=lambda _: rng.random()) for case in sorted(found)}


def statement_job(cases, case, listed):
    given = {"statements": [{"id": number, "statement": text} for number, (_, _, text) in enumerate(listed, 1)]}
    texts = {**rules.case_texts(cases / case), "STATEMENTS": json.dumps(given, ensure_ascii=False, indent=2)}

    def faults(answer):
        if [entry["id"] for entry in answer["statements"]] != list(range(1, len(listed) + 1)):
            return ["the numbers are not exact, complete and in order"]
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
    table, states = draw.open_results(keys_folder, out)
    found = listed_statements(table, states, keys_folder / "grades")
    listed = shuffle_statements(found, rules.read_json(rules.CONFIG)["batch"]["seed"])
    led_back = {case: [[name, place] for name, place, _ in entries] for case, entries in listed.items()}
    if (out / MAP).exists() and rules.read_json(out / MAP) != led_back:
        raise Refused("the output folder holds the map of other statements")
    rules.write_json(out / MAP, led_back)
    jobs = {case: statement_job(cases, case, entries) for case, entries in listed.items() if entries}
    code = run_grades.carry_out(host, keys_folder / "statements", jobs, {"slots": []}, 0,
                                {"table_sha256": run_grades.table_hash(out, "arms")}, args, say)
    failed = [case for case in jobs if check_grades.standing(check_grades.saved_tries(keys_folder / "statements", case),
                                                             host.settings["tries"]) == LOST]
    if code or not failed:
        return code
    say(f"No sound answer for {', '.join(failed)}. The results stay closed until this check has succeeded. "
        "The maintainer decides, and --more-tries N goes on.")
    return 8


# --- the judge of investigate (bars.md, "The six checks of investigate") -----

LISTS = {"investigate-plan": "The reply is a plan", "investigate": "The reply is a finding"}


def reply_job(folder, arm):
    """The judge gets the output, the claim's entry from the key, and the list for this form."""
    prompt = PROMPTS["investigate"]
    opening, parts = rules.prompt_parts(prompt)
    claim, output = ((folder / name).read_bytes().decode("utf-8") for name in ("claim.json", "output.md"))

    def faults(answer):
        if [entry["id"] for entry in answer["lines"]] != [1, 2, 3, 4, 5]:
            return ["the numbers are not exact, complete and in order"]
        wrong = {entry["id"]: check_grades.quoted(entry["quote"], output, not entry["yes"] or entry["id"] == 5)
                 for entry in answer["lines"]}
        return [f"line {number}: {fault}" for number, fault in wrong.items() if fault]
    return Job(folder.name, rules.schema_of(prompt, "Your answer"),
               lambda: sessions.build_message(opening + parts[LISTS[arm]] + parts["Your answer"], {"CLAIM": claim, "OUTPUT": output}),
               faults)


def judge_replies(host, keys_folder, out, args, say=tell):
    table = rules.read_json(out / make_handoff.TABLES["investigate"])
    jobs = {slot["folders"]["claim"]: reply_job(keys_folder / "handover-investigate" / slot["folders"]["claim"], slot["arm"])
            for slot in table["slots"] if slot["id"]}
    return run_grades.carry_out(host, keys_folder / "investigate", jobs, {"slots": []}, 0,
                                {"table_sha256": run_grades.table_hash(out, "investigate")}, args, say)


# --- the commands ------------------------------------------------------------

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
        command.add_argument("--frozen", required=True, help="the freeze file")
        run_grades.add_host_options(command)
        if name == "statements":
            command.add_argument("--more-tries", type=int, default=0, metavar="N",
                                 help="the maintainer's decision to go on with a packet whose check failed twice")
        if name == "cases":
            command.add_argument("--cap", type=float, help="dollars for the check of author b, which runs in Claude Code")
            command.add_argument("--claude", help="path of the claude program")
    args = parser.parse_args(argv)
    keys = rules.private_folder(args.keys)
    rules.open_freeze(args.frozen)
    if args.what == "cases":
        # The other model checks each share: Codex for author a, and Claude Code for author b.
        if (args.author == "b") != (args.cap is not None):
            raise Refused("the check of author b needs --cap, and the check of author a takes none")
        host = run_grades.find_host(args) if args.author == "a" else \
            sessions.Claude(args.cap, [args.claude] if args.claude else None)
        return check_cases(host, args.author, Path(args.cases).resolve(), keys, args)
    host, out = run_grades.find_host(args), Path(args.out).resolve()
    if args.what == "statements":
        return check_statements(host, Path(args.cases).resolve(), keys, out, args)
    return judge_replies(host, keys, out, args)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
