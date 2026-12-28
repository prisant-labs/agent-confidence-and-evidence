"""Run the test of starting: does an ordinary request start the check skill by itself?

Usage: python run_starts.py run REQUESTS OUTPUT_FOLDER --frozen FILE --hashes FILE --cap DOLLARS
       python run_starts.py count REQUESTS OUTPUT_FOLDER
REQUESTS holds one folder for each writer, with note.md and requests.json.
Exit code 0: every request is done or lost. 1 or 2: nothing was started. Above 2: see README.md.
The rules for a repeat and for the cap are in slots.py.
"""
import argparse
import json
import random
import re
import sys
import tempfile
import uuid
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import slots  # noqa: E402
from run_case import (CONFIG, REPO, Refused, carry_out, find_claude, hash_files, host_version,  # noqa: E402
                      load_freeze, new_record, read_source, session_env)
from slots import OUTSIDE, SESSION, Plan, Slot  # noqa: E402

OWN_FILES = slots.own_hashes("run_starts.py", "slots.py")
LISTS = ("trust", "other")
# Each list counts as an arm.
ARMS = {name: f"starts-{name}" for name in LISTS}


# --- the requests ------------------------------------------------------------

def read_requests(folder, hashes):
    """Return the note and the requests of each writer. An error names the writer, and never the text."""
    writers = {}
    for name, wanted in hashes.items():
        try:
            files = {file: (folder / name / file).read_bytes() for file in ("note.md", "requests.json")}
            note, asked = files["note.md"], json.loads(files["requests.json"])
            by_id = {request["id"]: request for request in asked["requests"]}
            sound = asked["format"] == "requests-1" and len(by_id) == len(asked["requests"]) and note.strip()
            sound = sound and hash_files(files) == wanted
            for ident, request in by_id.items():
                # The host would take a text that begins like this for a command or an option.
                sound = (sound and type(ident) is int and request["list"] in LISTS
                         and isinstance(request["about"], str) and request["text"].strip() and request["text"].strip()[0] not in "/-")
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            sound = False
        if not sound:
            raise Refused(f"the requests of {name} are missing or not usable")
        writers[name] = note, by_id
    return writers


def what_is_missing(writers, settings):
    """Name the writers whose requests do not fill every family of both lists, or say how many writers are missing."""
    wanted = Counter({(name, about): n for name, abouts in settings["requests"].items() for about, n in abouts.items()})
    short = [name for name, (_, requests) in writers.items()
             if Counter((request["list"], request["about"]) for request in requests.values()) != wanted]
    if short:
        return f"the families of requests are not complete for {', '.join(short)}"
    return len(writers) != settings["writers"] and f"{len(writers)} of {settings['writers']} writers"


# --- the plugin --------------------------------------------------------------

def cut_description(data, most):
    """Cut the description in a skill's front matter, as a host with many skills shows it.

    A description that is short enough stays as it is.
    """
    text = data.decode("utf-8")
    head = text.split("---", 2)[1] if text.startswith("---") else ""
    found = re.findall(r"^description: (\S.*?)\r?$", head, re.M)
    if len(found) != 1 or found[0][0] in "\"'|>":
        raise Refused("a skill has no description on one plain line")
    if len(found[0]) <= most:
        return data
    return text.replace(found[0], found[0][:most] + "\u2026", 1).encode("utf-8")


def copy_plugin(settings, folder, freeze):
    """Copy the whole plugin under its real name. Return that name and the names of its skills."""
    for top in settings["plugin"]:
        for path in sorted(path for path in (REPO / top).rglob("*") if path.is_file()):
            data = read_source(path, freeze)
            if path.name == "SKILL.md":
                data = cut_description(data, settings["description_characters"])
            copy = folder / path.relative_to(REPO)
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(data)
    name = json.loads((folder / ".claude-plugin" / "plugin.json").read_bytes())["name"]
    return name, sorted(path.parent.name for path in (folder / "skills").glob("*/SKILL.md"))


# --- one request -------------------------------------------------------------

def run_request(slot, request, note, out, frozen, accepted, claude):
    """Run one request in a clean session, and return its record. It is made as run_case makes one."""
    freeze = load_freeze(frozen)
    config_bytes = read_source(CONFIG, freeze)
    config = json.loads(config_bytes)
    starts = config["starts"]
    if Path(tempfile.gettempdir()).resolve().is_relative_to(REPO):
        raise Refused("the temporary folder is in the wrong place")
    with tempfile.TemporaryDirectory(prefix="w-", ignore_cleanup_errors=True) as work, \
            tempfile.TemporaryDirectory(prefix="p-", ignore_cleanup_errors=True) as kit:
        work, kit = Path(work).resolve(), Path(kit).resolve()
        (work / "note.md").write_bytes(note)
        name, skills = copy_plugin(starts, kit, freeze)
        config["plugin"]["name"] = name
        # The key `skill` loads the plugin. No skill is named, because the prompt starts none.
        arm = {"part": 1, "plugin": {"skills": dict.fromkeys(skills)},
               "steps": [{"skill": None, "prompt": request["text"]}]}
        run = {"config": config, "arm": arm, "claude": claude, "session": str(uuid.uuid4()),
               "env": session_env(config["isolation"]), "work": work, "kit": kit,
               "folders": [str(work), str(kit)], "inputs": ("note.md",),
               "outputs": out / "outputs", "index": out / "index"}
        version = host_version(claude)
        if version != freeze["host_version"]:
            raise Refused(f"the host is {version}, not {freeze['host_version']}")
        settings = {"model": config["model"], "limit_usd": starts["limit_usd"],
                    "timeout_seconds": starts["timeout_seconds"]}
        record = new_record(run, config_bytes, version, *slot.key, settings, freeze)
        record.update(inputs_sha256=accepted["inputs_sha256"], plugin_name=name,
                      other_skills=config["isolation"]["builtin_skills"] + skills)
        return carry_out(run, record, accepted, repeat=True)


# --- what a session started --------------------------------------------------

def skills_started(record, index):
    """Return the skills that the session called through the Skill tool, without the plugin's name.

    The runner saved them once, so the ledger and the count cannot differ. `index` is not needed for that.
    """
    return {name.removeprefix(f"{record['plugin_name']}:") for name in record["skills_called"]}


def assess_start(record, index, skill):
    """Say whether a session tells if the skill starts.

    Two reasons of the judge are for the arms, and they do not count here. A session that starts no
    skill need not read the rules page. It may also call each skill that its host lists.
    A start is final, so what broke after it does not matter. A violation or a wrong setup does.
    """
    excused = {"the rules page was not read",
               *(f"Skill: a skill that this step does not have: {name}" for name in record["other_skills"])}
    reasons = [reason for reason in record["void_reasons"] if reason not in excused]
    causes = {slots.why_void(reason) for reason in reasons}
    unusable = any(cause == SESSION for cause, _ in causes) or (OUTSIDE, "setup") in causes
    whole = record["state"] == "ok" and not reasons
    started = not unusable and skill in skills_started(record, index)
    return slots.assess(record, index, reasons, counts=whole or started)


def count(work, wanted, skill, others):
    """Count the starts in each list. A lost session counts against the bar in both."""
    lines = []
    for name in LISTS:
        mine = [slot for slot in work.plan.slots if wanted[slot.key] == name]
        done = [next(a for a in work.done[slot.key] if a.counts) for slot in mine if work.state(slot) == "done"]
        records = [json.loads((work.index / f"{a.id}.json").read_text(encoding="utf-8")) for a in done]
        seen = Counter({other: 0 for other in others})
        seen.update(one for record in records for one in skills_started(record, work.index))
        lost, started = sum(work.state(slot) == "lost" for slot in mine), seen.pop(skill, 0)
        left = len(mine) - len(done) - lost
        against = f"{started} of {len(mine)} started it" if name == "trust" else \
            f"{started + lost} of {len(mine)} false starts"
        lines += [f"list {name}: {skill} started in {started} of {len(done)} finished sessions. {lost} lost, {left} left.",
                  f"  For the bar: {against}, with each lost session counted against it.",
                  "  Other skills: " + ", ".join(f"{one} {n}" for one, n in sorted(seen.items()))]
    return "\n".join(lines)


# --- the commands ------------------------------------------------------------

def make_plan(args, claude=None):
    """Check everything that can be checked before any money is spent, and plan the slots."""
    slots.check_options(args)
    folder, out = Path(args.requests).resolve(), Path(args.out).resolve()
    if not folder.is_dir() or out.is_relative_to(folder):
        raise Refused("the requests folder is missing, or the output folder lies inside it")
    freeze, config = slots.open_freeze(args, OWN_FILES)
    hashes, list_hash = slots.check_hashes(folder, args.hashes) if args.hashes else (slots.hash_list(folder), None)
    writers = read_requests(folder, hashes)
    slots.need_the_whole(args, what_is_missing(writers, config["starts"]))
    wanted = {(name, ARMS[request["list"]], ident): request["list"]
              for name, (_, requests) in writers.items() for ident, request in requests.items()}
    if not wanted:
        raise Refused("there is no request")
    rng = random.Random(config["batch"]["seed"])
    order = sorted(sorted(wanted), key=lambda _: rng.random())
    claude = claude or (None if args.dry_run else find_claude(args.claude))

    def accepted(writer):
        """What a record must show. A new one is held against it before its session starts."""
        values = {"inputs_sha256": hashes[writer], "case_sha256": hash_files({"note.md": writers[writer][0]})}
        return {**values, "frozen_sha256": freeze["sha256"]} if freeze else values

    def launch(slot):
        note, requests = writers[slot.case]
        return run_request(slot, requests[slot.run], note, out, args.frozen, accepted(slot.case), claude)

    def belongs(record):
        return all(record[name] == value for name, value in accepted(record["case"]).items())

    sizes, most, starts = Counter(wanted.values()), config["batch"]["lost_slots"], config["starts"]
    full = {name: starts["writers"] * sum(starts["requests"][name].values()) for name in LISTS}
    plan = Plan(slots=[Slot(1, place, *key) for place, key in enumerate(order)], launch=launch,
                limit=starts["limit_usd"], settings=config["batch"], belongs=belongs,
                assess=lambda record, index: assess_start(record, index, starts["skill"]),
                pins={"frozen_sha256": freeze and freeze["sha256"], "hashes_sha256": list_hash},
                lost_allowed=most if args.allow_lost is None else args.allow_lost,
                notes=["Requests: " + ", and ".join(f"{sizes[name]} of {full[name]} in the list {name}" for name in LISTS) + "."])
    return plan, wanted, config


def read_command(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="what", required=True)
    for name, text in (("run", "run every request"), ("count", "count the starts so far, and start nothing")):
        command = commands.add_parser(name, help=text)
        command.add_argument("requests", help="the folder that holds one folder for each writer")
        command.add_argument("out", help="the output folder")
        slots.add_options(command)
    return parser.parse_args(argv)


def run(argv, claude=None, say=slots.tell):
    args = read_command(argv)
    args.dry_run = args.dry_run or args.what == "count"
    plan, wanted, config = make_plan(args, claude)
    if args.what == "run":
        return slots.carry_out(plan, args.out, args, say)
    work, stop = slots.take_up(plan, Path(args.out).resolve() / "index", args.cap or float("inf"))
    if stop and stop[0] == "look":
        return slots.say_stop(stop, say)
    others = {path.parent.name for path in (REPO / "skills").glob("*/SKILL.md")} - {config["starts"]["skill"]}
    say(count(work, wanted, config["starts"]["skill"], others))
    return 0


if __name__ == "__main__":
    sys.exit(slots.main(run, sys.argv[1:]))
