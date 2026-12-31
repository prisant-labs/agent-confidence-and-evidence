"""Start one Codex session for each grading, check its answer, and retry once.

Usage: python run_grades.py KEYS OUTPUT_FOLDER --frozen FILE [--codex-home FOLDER] [--most N]
Exit code 0: every grading is sound or lost. 1 or 2: nothing was started. Above 2: see README.md.
It can be stopped and started again. What is saved is never graded twice.
It prints counts, and how many rules of which sort an answer broke. It shows no mark, no arm and no text.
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
import rules  # noqa: E402
import sessions  # noqa: E402
import slots  # noqa: E402
from check_grades import LOOK, LOST, OPEN, SOUND, STEPS  # noqa: E402
from rules import PROMPT, Refused, sha256, tell  # noqa: E402
from run_case import still_held  # noqa: E402

STOPS = {
    "asked": (3, "It was asked to stop."),
    "most": (5, "The number of sessions for this start is used up."),
    "lost": (8, "An arm lost more slots than the protocol allows. The maintainer decides how to go on."),
    "outside": (9, "Two sessions in a row had trouble outside the grading, or ran out of time. Look into it."),
    "not-clean": (10, "A session received something that is not ours, and that nobody has accepted yet.")}


# --- one session -------------------------------------------------------------

@dataclass(frozen=True)
class Job:
    """One thing to judge: how to build its message, the form of its answer, and how to check that answer."""
    name: str
    schema: dict
    message: object        # builds the message, with a new code each time
    faults: object         # takes an answer that was read, and returns the rules that it breaks


def grading_job(folder, table):
    """The message holds the opening of the prompt, the sections of the step, and then the texts as they were handed over."""
    texts = rules.read_folder(folder, table["handed_sha256"][folder.name])
    step = check_grades.step_of(texts)
    file, name, sections = STEPS[step]
    opening, parts = rules.prompt_parts(PROMPT)
    given, output = texts[file], texts["output.md"]
    return Job(folder.name, check_grades.schema_for(step),
               lambda: sessions.build_message(opening + "".join(parts[one] for one in sections), {name: given, "OUTPUT": output}),
               lambda answer: check_grades.faults(step, json.loads(given), output, answer))


def judge(job, record, seen):
    """Turn what a session left into a verdict: sound, failed, or outside trouble that is no try."""
    answer = check_grades.parse(seen["text"]) if seen["state"] == sessions.ANSWERED else None
    record.update({name: seen[name] for name in ("timeout", "tool_called", "not_ours", "clear", "thread", "seconds", "usage",
                                                 "cost_usd", "cost_at_least_usd")}, answer=answer, faults=[])
    # A proven tool call is a failed try, whatever the host did afterwards.
    if seen["state"] == sessions.OUTSIDE and not seen["tool_called"]:
        record["state"] = "outside"
        return record
    if seen["state"] != sessions.ANSWERED:
        record["faults"].append("the time ran out" if seen["timeout"] else "there is no answer")
    else:
        record["faults"] += job.faults(answer) if rules.fits(answer, job.schema) else ["the answer does not fit the schema"]
    if seen["tool_called"]:
        record["faults"].append("a tool was called")
    record["state"] = "failed" if record["faults"] else SOUND
    return record


def ask_once(host, saved, job, before=0.0, **conversation):
    """Run one session for a job, and save it. The record is written before the session starts.

    `before` is what its conversation had cost before.
    """
    message, number = job.message(), check_grades.next_number(saved, job.name)
    path = saved / f"{job.name}.{number}.json"
    record = {"name": job.name, "session": number, "state": "started", "answer": None, "tool_called": False,
              "about": host.about(), "limit_usd": host.limit, "before_usd": before, "cost_usd": None, "cost_at_least_usd": before,
              "message_sha256": sessions.print_of(message), "thread": None, "not_ours": [],
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rules.write_json(path, record)
    seen = host.ask(message, job.schema, saved / f"{job.name}.{number}.events.jsonl", before=before, **conversation)
    rules.write_json(path, judge(job, record, seen))
    return record


def take_up(host, saved, jobs, earlier=()):
    """Read what earlier starts saved. A session of a dead script counts if it still came to its end.

    `earlier` holds the hashes of the messages that came before in the same conversation.
    """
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
                before = {*earlier, *(one["message_sha256"] for one in done[name])}
                judge(job, record, host.read(events, None, False, None, record["message_sha256"], before, record["before_usd"]))
            else:
                record["state"] = "outside"
            rules.write_json(saved / f"{name}.{record['session']}.json", record)
    return done


# --- the first look ----------------------------------------------------------

HARMLESS = 'Answer with exactly this JSON object, and nothing around it: {"ready": true}. Open no file, and use no tool.'
READY = {"type": "object", "additionalProperties": False, "required": ["ready"], "properties": {"ready": {"type": "boolean"}}}


def unaccepted(host, saved, args, records):
    """Name what these sessions had in view that is not ours, and that the maintainer has not accepted.

    `--accept-start` covers only what was there when its command began, so something new asks again. Without that option
    and without a separate home folder nothing stops here. The records then say what was in view, and later steps wait.
    """
    if not (host.about()["separate_home"] or args.accept_start):
        return []
    return sorted(check_grades.names_in_view(records) - set(check_grades.accepted(saved)["seen"]))


def first_look(host, saved, args, say):
    """Start one harmless session before the first scored one, and see what it received. Return all such sessions.

    It is saved and paid like any other session.
    """
    job = Job(LOOK, READY, lambda: HARMLESS, lambda answer: [])
    tries = take_up(host, saved, {LOOK: job})[LOOK]
    good = next((record for record in tries if record["state"] == SOUND and record["about"] == host.about()), None)
    if not good:
        good = ask_once(host, saved, job)
        tries.append(good)
        if good["state"] != SOUND:
            raise Refused("the harmless first session gave no answer, or it called a tool. Its record and its events are kept")
        say("First look: " + ("not clean: " + ", ".join(good["not_ours"]) + "." if good["not_ours"] else "a clean start."))
    if new := unaccepted(host, saved, args, [good]):
        raise Refused("the session started with something that is not ours: " + ", ".join(new)
                      + ". The maintainer can accept it now: the same command with --accept-start")
    return tries


# --- the loop ----------------------------------------------------------------

class Work:
    def __init__(self, table, done, most_tries, allowed, beside):
        self.table, self.done, self.most_tries, self.allowed = table, done, most_tries, allowed
        self.beside = beside    # the lost slots of each arm in the other handovers of the test
        # The two gradings of one output. When one is lost, the full test does not need the other any more.
        self.partners = {name: [*slot["folders"].values()] for slot in table["slots"] for name in slot["folders"].values()}

    def state(self, name):
        return check_grades.standing(self.done[name], self.most_tries)

    def states(self):
        return {name: self.state(name) for name in self.done}

    def next(self, busy):
        """The names are hashes, so their order is the shuffled one. A retry follows its first try at once."""
        ready = [name for name in sorted(self.done) if name not in busy and self.state(name) == OPEN
                 and (check_grades.GRADE_BOTH or not any(self.state(partner) == LOST for partner in self.partners.get(name, ())))]
        return min(ready, key=lambda name: (not self.done[name], name), default=None)

    def too_many_lost(self):
        return any(number > self.allowed for number in (check_grades.lost_slots(self.table, self.states()) + self.beside).values())

    def records(self):
        return [record for tries in self.done.values() for record in tries]


def work_through(work, launch, settings, parallel, most, unclean, asked, say):
    """Run every open grading. Return why it stopped, or None. After a stop it waits for the running ones."""
    flight, in_a_row, sound_once, started, stop = {}, 0, False, 0, None
    with ThreadPoolExecutor(parallel) as pool:
        while True:
            if not stop and asked():
                stop = "asked"
            if not stop and work.too_many_lost():
                stop = "lost"
            if unclean(work.records()):
                stop = "not-clean"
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
                say(progress(work, record, len(flight)))


def progress(work, record, running):
    states, broken = Counter(work.states().values()), check_grades.by_sort(record["faults"])
    return (f"{time.strftime('%H:%M:%S')} {record['state']}{f' ({broken})' if broken else ''} | {states[SOUND]} of "
            f"{len(work.done)} sound, {states[LOST]} lost, {running} running")


def carry_out(host, saved, jobs, table, allowed, pins, args, say=tell, beside=Counter()):
    """Run every open job of a folder. Return the exit code. `beside` holds the lost slots in the other handovers."""
    if not jobs:
        say("Nothing is left to do here.")
        return 0
    saved.mkdir(exist_ok=True)
    with slots.only_one(saved):
        check_grades.reconcile(saved)
        pins = {**pins, "about": host.about()}
        if (saved / "pins").exists() and rules.read_json(saved / "pins") != pins:
            raise Refused("the saved answers belong to another handover, or to another setup of the host")
        rules.write_json(saved / "pins", pins)
        if any(look["not_ours"] for look in first_look(host, saved, args, say)):
            say("The start is not clean. Each record says what was in view, and the results page must say it too.")
        work, stop_file = Work(table, take_up(host, saved, jobs), host.settings["tries"], allowed, beside), saved / "stop"
        stop = work_through(work, lambda name: ask_once(host, saved, jobs[name]), host.settings, args.parallel, args.most,
                            lambda records: unaccepted(host, saved, args, records), stop_file.exists, say)
        states, tries = Counter(work.states().values()), work.records()
        seen = [record for record in tries if check_grades.saw_more(record)]
        if seen:
            left = check_grades.without_yes(saved)
            say(f"{len(seen)} sessions had something in view that is not ours: " + ", ".join(sorted(check_grades.names_in_view(seen))) + ". "
                + (f"{left} of them have no yes. No later step uses them without it: --accept-start." if left else "The maintainer accepted them."))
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
    table = rules.read_json(out / rules.TABLES["arms"])
    if table["frozen_sha256"] != freeze["sha256"]:
        raise Refused("the handover belongs to another freeze file")
    names = {name for slot in table["slots"] for name in slot["folders"].values()}
    if {path.name for path in (keys / "handover").iterdir()} != names:
        raise Refused("the handover folder does not hold exactly the folders of its table")
    allowed = check_grades.clear(keys, out, args.allow_lost, rules.ANSWERS["arms"], args.accept_start)
    jobs = {name: grading_job(keys / "handover" / name, table) for name in names}
    return carry_out(host, keys / "grades", jobs, table, allowed, {"table_sha256": table_hash(out, "arms")}, args, say,
                     check_grades.lost_beside("arms", keys, out))


def table_hash(out, what):
    return sha256((out / rules.TABLES[what]).read_bytes())


def add_host_options(parser):
    parser.add_argument("--codex-home", metavar="FOLDER",
                        help="a separate Codex home folder with its own sign-in. Only the maintainer can make one")
    parser.add_argument("--accept-start", action="store_true",
                        help="the maintainer's decision to go on although the start is not clean")
    parser.add_argument("--codex", help="path of the codex program")
    parser.add_argument("--most", type=int, metavar="N", help="start at most N sessions now")
    parser.add_argument("--parallel", type=int, default=3, help="how many sessions go on at the same time")


# The small test sets this. The full test may go on without a separate home folder, and then its records say so.
NEEDS_HOME = False


def find_host(args):
    if args.parallel < 1:
        raise Refused("--parallel must be at least 1")
    if NEEDS_HOME and args.codex_home is None:
        raise Refused("this step needs --codex-home, the separate home folder of the Codex sessions. "
                      "Without it they could see the maintainer's own instructions")
    return sessions.Codex(args.codex_home, [args.codex] if args.codex else None)


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs, for its private table")
    parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
    check_grades.add_lost_option(parser)
    add_host_options(parser)
    args = parser.parse_args(argv)
    keys, out, freeze = rules.private_folder(args.keys), Path(args.out).resolve(), rules.open_freeze(args.frozen)
    return grade_all(find_host(args), keys, out, freeze, args)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
