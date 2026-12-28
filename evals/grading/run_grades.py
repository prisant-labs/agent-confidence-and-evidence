"""Start one Codex session for each grading, check its answer, and retry once.

Usage: python run_grades.py KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER] [--most N]
Exit code 0: every grading is sound or lost. 1 or 2: nothing was started. Above 2: see README.md.
It can be stopped and started again. What is saved is never graded twice.
It prints counts and broken rules. It shows no mark, no arm and no text.
"""
import argparse
import json
import sys
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import make_handoff  # noqa: E402
import rules  # noqa: E402
import sessions  # noqa: E402
import slots  # noqa: E402
from check_grades import LOST, OPEN, SOUND, STEPS  # noqa: E402
from rules import PROMPT, Refused, sha256, tell  # noqa: E402
from run_case import still_held  # noqa: E402

STOPS = {
    "asked": (3, "It was asked to stop."),
    "most": (5, "The number of sessions for this start is used up."),
    "lost": (8, "An arm lost more slots than the protocol allows. The maintainer decides how to go on."),
    "outside": (9, "Two sessions in a row had trouble outside the grading, or ran out of time. Look into it."),
    "not-clean": (10, "A session received something that is not ours.")}


# --- one session -------------------------------------------------------------

@dataclass(frozen=True)
class Job:
    """One thing to judge: how to build its message, the form of its answer, and how to check that answer."""
    name: str
    schema: dict
    message: object        # builds the message, with a new code each time
    faults: object         # takes an answer that was read, and returns the rules that it breaks


def grading_job(folder):
    """The message holds the opening of the prompt, the sections of the step, and then the texts."""
    step = check_grades.step_of(folder)
    file, name, sections = STEPS[step]
    opening, parts = rules.prompt_parts(PROMPT)
    given = (folder / file).read_bytes().decode("utf-8")
    output = (folder / "output.md").read_bytes().decode("utf-8")
    return Job(folder.name, check_grades.schema_for(step),
               lambda: sessions.build_message(opening + "".join(parts[one] for one in sections), {name: given, "OUTPUT": output}),
               lambda answer: check_grades.faults(step, json.loads(given), output, answer))


def judge(job, record, seen):
    """Turn what a session left into a verdict: sound, failed, or outside trouble that is no try."""
    answer = check_grades.parse(seen["text"]) if seen["state"] == sessions.ANSWERED else None
    record.update({name: seen[name] for name in ("timeout", "tool_called", "not_ours", "thread", "seconds", "usage", "cost_usd")},
                  answer=answer, faults=[])
    if seen["state"] == sessions.OUTSIDE:
        record["state"] = "outside"
        return record
    if seen["state"] == sessions.FAILED:
        record["faults"].append("the time ran out" if seen["timeout"] else "there is no answer")
    else:
        record["faults"] += job.faults(answer) if rules.fits(answer, job.schema) else ["the answer does not fit the schema"]
    if seen["tool_called"]:
        record["faults"].append("a tool was called")
    record["state"] = "failed" if record["faults"] else SOUND
    return record


def ask_once(host, saved, job, **conversation):
    """Run one session for a job, and save it. The record is written before the session starts."""
    message, number = job.message(), len(check_grades.saved_tries(saved, job.name)) + 1
    path = saved / f"{job.name}.{number}.json"
    record = {"name": job.name, "session": number, "state": "started", "answer": None, "tool_called": False,
              "about": host.about(), "limit_usd": host.limit, "message_sha256": sessions.print_of(message),
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rules.write_json(path, record)
    seen = host.ask(message, job.schema, saved / f"{job.name}.{number}.events.jsonl", **conversation)
    rules.write_json(path, judge(job, record, seen))
    return record


def take_up(host, saved, jobs):
    """Read what earlier starts saved. A session of a dead script counts if it still came to its end."""
    done = {}
    for name, job in jobs.items():
        done[name] = check_grades.saved_tries(saved, name)
        for record in done[name]:
            if record["state"] != "started":
                continue
            events = saved / f"{name}.{record['session']}.events.jsonl"
            if events.exists() and still_held(events):
                raise Refused("a session of an earlier start still runs. Wait until it has ended")
            if events.exists():
                judge(job, record, host.read(events, None, False, None, {record["message_sha256"]}))
            else:
                record["state"] = "outside"
            rules.write_json(saved / f"{name}.{record['session']}.json", record)
    return done


# --- lost slots --------------------------------------------------------------

def lost_slots(table, states):
    """Count the lost slots of each arm: without an output, or with a grading that is lost."""
    lost = Counter()
    for slot in table["slots"]:
        lost[slot["arm"]] += slot["id"] is None or any(states[name] == LOST for name in slot["folders"].values())
    return lost


# --- the loop ----------------------------------------------------------------

class Work:
    def __init__(self, table, done, most_tries, allowed):
        self.table, self.done, self.most_tries, self.allowed = table, done, most_tries, allowed
        # The two gradings of one output. When one is lost, the other is not needed any more.
        self.partners = {name: [*slot["folders"].values()] for slot in table["slots"] for name in slot["folders"].values()}

    def state(self, name):
        return check_grades.standing(self.done[name], self.most_tries)

    def states(self):
        return {name: self.state(name) for name in self.done}

    def next(self, busy):
        """The names are hashes, so their order is the shuffled one. A retry follows its first try at once."""
        ready = [name for name in sorted(self.done) if name not in busy and self.state(name) == OPEN
                 and not any(self.state(partner) == LOST for partner in self.partners.get(name, ()))]
        return min(ready, key=lambda name: (not self.done[name], name), default=None)

    def too_many_lost(self):
        return any(number > self.allowed for number in lost_slots(self.table, self.states()).values())


def work_through(work, launch, settings, parallel, most, clean_needed, asked, say):
    """Run every open grading. Return why it stopped, or None. After a stop it waits for the running ones."""
    flight, in_a_row, sound_once, started, stop = {}, 0, False, 0, None
    with ThreadPoolExecutor(parallel) as pool:
        while True:
            if not stop and asked():
                stop = "asked"
            if not stop and work.too_many_lost():
                stop = "lost"
            # One session goes alone until one is sound, so that a wrong setup costs one session.
            width = parallel if sound_once and not in_a_row else 1
            while not stop and len(flight) < width:
                name = work.next(set(flight.values()))
                if name is None:
                    break
                if most is not None and started >= most:
                    stop = "most"
                    break
                started += 1
                flight[pool.submit(launch, name)] = name
            if not flight:
                return stop
            for future in wait(flight, timeout=1, return_when=FIRST_COMPLETED).done:
                name = flight.pop(future)
                record = future.result()
                work.done[name] = [*work.done[name], record]
                trouble = record["state"] == "outside" or record["timeout"]
                in_a_row = in_a_row + 1 if trouble else 0
                sound_once = sound_once or not trouble
                if in_a_row >= settings["outside_in_a_row"]:
                    stop = stop or "outside"
                if clean_needed and record["state"] != "outside" and record["not_ours"]:
                    stop = "not-clean"
                say(progress(work, record, len(flight)))


def progress(work, record, running):
    states = Counter(work.states().values())
    rule = "; ".join(record["faults"][:3]) + (" and more" if len(record["faults"]) > 3 else "")
    return (f"{time.strftime('%H:%M:%S')} {record['state']}{': ' + rule if rule else ''} | {states[SOUND]} of "
            f"{len(work.done)} sound, {states[LOST]} lost, {running} running")


def carry_out(host, saved, jobs, table, allowed, pins, args, say=tell):
    """Run every open job of a folder. Return the exit code."""
    saved.mkdir(exist_ok=True)
    with slots.only_one(saved):
        pins = {**pins, "about": host.about()}
        if (saved / "pins").exists() and rules.read_json(saved / "pins") != pins:
            raise Refused("the saved answers belong to another handover, or to another setup of the host")
        rules.write_json(saved / "pins", pins)
        start = sessions.first_look(host, saved, args.accept_start, say)
        if start["not_ours"]:
            say("The start is not clean. Each record says what was in view, and the results page must say it too.")
        work, stop_file = Work(table, take_up(host, saved, jobs), host.settings["tries"], allowed), saved / "stop"
        stop = work_through(work, lambda name: ask_once(host, saved, jobs[name]), host.settings, args.parallel, args.most,
                            host.about()["separate_home"] and not args.accept_start, stop_file.exists, say)
        states, tries = Counter(work.states().values()), [record for tries in work.done.values() for record in tries]
        tokens = Counter()
        for record in tries:
            tokens.update({name: n for name, n in (record.get("usage") or {}).items() if isinstance(n, int)})
        say(f"{len(jobs)} in all: {states[SOUND]} sound, {states[LOST]} lost, {states[OPEN]} open. Sessions so far: "
            f"{len(tries)}. Tokens: {tokens['input_tokens']} in, {tokens['output_tokens']} out.")
        if not stop:
            say("Nothing is left to do here.")
            return 0
        if stop == "asked":
            stop_file.unlink(missing_ok=True)
        code, text = STOPS[stop]
        say(f"Stopped ({stop}). {text}" + (" The same command goes on." if code < 8 else ""))
        return code


def grade_all(host, keys, out, freeze, args, say=tell):
    """Grade every folder of the handover. Return the exit code."""
    table = rules.read_json(out / make_handoff.TABLES["arms"])
    if table["frozen_sha256"] != freeze["sha256"]:
        raise Refused("the handover belongs to another freeze file")
    names = {name for slot in table["slots"] for name in slot["folders"].values()}
    if {path.name for path in (keys / "handover").iterdir()} != names:
        raise Refused("the handover folder does not hold exactly the folders of its table")
    allowed = rules.read_json(rules.CONFIG)["batch"]["lost_slots"] if args.allow_lost is None else args.allow_lost
    make_handoff.check_lost(Counter(slot["arm"] for slot in table["slots"] if slot["id"] is None), allowed)
    jobs = {name: grading_job(keys / "handover" / name) for name in names}
    return carry_out(host, keys / "grades", jobs, table, allowed, {"table_sha256": table_hash(out, "arms")}, args, say)


def table_hash(out, what):
    return sha256((out / make_handoff.TABLES[what]).read_bytes())


def add_host_options(parser):
    parser.add_argument("--codex-home", metavar="FOLDER",
                        help="a separate Codex home folder with its own sign-in. Only the maintainer can make one")
    parser.add_argument("--accept-start", action="store_true",
                        help="the maintainer's decision to go on although the start is not clean")
    parser.add_argument("--codex", help="path of the codex program")
    parser.add_argument("--most", type=int, metavar="N", help="start at most N sessions now")
    parser.add_argument("--parallel", type=int, default=3, help="how many sessions go on at the same time")


def find_host(args):
    if args.parallel < 1:
        raise Refused("--parallel must be at least 1")
    return sessions.Codex(args.codex_home, [args.codex] if args.codex else None)


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs, for its private table")
    parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
    parser.add_argument("--allow-lost", type=int, metavar="N",
                        help="the maintainer's decision to go on with up to N lost slots in an arm")
    add_host_options(parser)
    args = parser.parse_args(argv)
    keys, out, freeze = rules.private_folder(args.keys), Path(args.out).resolve(), rules.open_freeze(args.frozen)
    return grade_all(find_host(args), keys, out, freeze, args)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
