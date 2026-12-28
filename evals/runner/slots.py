"""What run_batch.py and run_starts.py share: the causes, the repeat rule, the cap rule and the loop.

The rules are those of evals/bars.md, "Attempts and lost slots". Their numbers stand in arms.json.
The records in the output folder are the only truth, so each start works everything out from them.
Nothing here prints a word from a case, a request, a key or an output.
"""
import contextlib
import csv
import json
import math
import os
import re
import signal
import sys
import time
import traceback
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import last_result, read_stream  # noqa: E402
from run_case import (CONFIG, REPO, Refused, load_freeze, read_source, sha256, still_held,  # noqa: E402
                      tree_hash)

HASH_LIST = "hashes.json"
OUTSIDE, SESSION = "outside", "session"


class Unsorted(Refused):
    """A run that ended in a way that the table of causes does not know."""


# --- the table of causes -----------------------------------------------------

# Why a run is void. The first pattern that fits the start of a reason decides.
# Each reason comes from judge.py or run_case.py, and the self-test holds the two lists together.
VOID_CAUSES = [
    (r"the session did not start as expected", OUTSIDE, "setup"),
    (r"the usage does not name the expected model", OUTSIDE, "setup"),
    (r"line \d+ of the events cannot be read", OUTSIDE, "events"),
    (r"the events end in half a line", OUTSIDE, "events"),
    (r"the stream does not (begin|end) with", OUTSIDE, "events"),
    (r"an event (of another conversation|that is not understood)", OUTSIDE, "events"),
    (r"an answer that belongs to no open call", OUTSIDE, "events"),
    (r"two calls share an id", OUTSIDE, "events"),
    (r"a call (without its answer|that is not understood)", OUTSIDE, "events"),
    (r"the judge broke", OUTSIDE, "events"),
    (r"the result gives no usable cost", OUTSIDE, "cost"),
    (r"a tool that the arm does not have", SESSION, "tool"),
    (r"(Read|Write|Glob|Grep|Skill): ", SESSION, "reach"),
    (r"the session changed (its inputs|the plugin copy)", SESSION, "inputs"),
    (r"the rules page was not read", SESSION, "rules")]

# Why a session failed, by the names that the host gives. The first name that is listed decides.
# A failure with no listed name is the session's own.
FAILURES = {
    # The error of the last message, and the HTTP status.
    "authentication_failed": (OUTSIDE, "sign-in"), "oauth_org_not_allowed": (OUTSIDE, "sign-in"),
    "account_on_hold": (OUTSIDE, "sign-in"), "billing_error": (OUTSIDE, "sign-in"),
    "cloud_credential_error": (OUTSIDE, "sign-in"), 401: (OUTSIDE, "sign-in"), 403: (OUTSIDE, "sign-in"),
    "rate_limit": (OUTSIDE, "usage-limit"), 429: (OUTSIDE, "usage-limit"),
    "overloaded": (OUTSIDE, "host"), "server_error": (OUTSIDE, "host"), "unknown": (OUTSIDE, "host"),
    "invalid_request": (OUTSIDE, "host"), "model_not_found": (OUTSIDE, "host"),
    "max_output_tokens": (SESSION, "failed"),
    # Why the host's loop ended, and the kind of the result.
    "api_error": (OUTSIDE, "host"), "model_error": (OUTSIDE, "host"), "turn_setup_failed": (OUTSIDE, "host"),
    "aborted_streaming": (OUTSIDE, "host"), "aborted_tools": (OUTSIDE, "host"),
    "error_during_execution": (OUTSIDE, "host")}


def read_facts(record, index):
    """Read from a run's events what the table needs. The last step decides how the run ended."""
    facts = {"error": None, "result": {}, "waiting": False, "limited": False, "resets": None}
    for path in step_files(record, index):
        events, broken = read_stream(path.read_bytes())
        facts["error"], facts["result"] = None, last_result(events)
        last = events[-1] if events and not broken else {}
        facts["waiting"] = (last.get("type"), last.get("subtype")) == ("system", "api_retry")
        for event in events:
            if event.get("type") == "assistant" and isinstance(event.get("error"), str):
                facts["error"] = event["error"]
            limit = event.get("rate_limit_info")
            # Paid extra usage also means that the included usage is used up.
            if isinstance(limit, dict) and (limit.get("status") == "rejected" or limit.get("isUsingOverage")):
                resets = limit.get("resetsAt")
                facts.update(limited=True, resets=resets if isinstance(resets, (int, float)) else None)
    return facts


def step_files(record, index):
    return sorted(index.glob(f"{record['id']}.step*.events.jsonl"))


def why_void(reason):
    for pattern, cause, code in VOID_CAUSES:
        if re.match(pattern, reason):
            return cause, code
    raise Unsorted("a void reason is not in the table of causes")


def why_failed(record, facts):
    """Sort a run with the state `failed`."""
    result = facts["result"]
    if facts["limited"]:
        return OUTSIDE, "usage-limit"
    if record["error"]:
        # The runner itself writes an error. Only the first form speaks about the session.
        return (SESSION, "failed") if re.match(r"step \d+ did not start", record["error"]) else (OUTSIDE, "runner")
    if not result:
        return OUTSIDE, "host"
    names = (facts["error"], result.get("api_error_status"), result.get("terminal_reason"), result.get("subtype"))
    return next((FAILURES[name] for name in names if isinstance(name, (str, int)) and name in FAILURES),
                (SESSION, "failed"))


def find_causes(record, facts, reasons):
    """Return every cause that kept a run out, as pairs of cause and code."""
    causes, state = [why_void(reason) for reason in reasons], record["state"]
    if (OUTSIDE, "events") in causes:
        # A cut stream can have lost the read of the rules page, so its absence proves nothing.
        causes = [pair for pair in causes if pair != (SESSION, "rules")]
    if state == "started":
        causes.append((OUTSIDE, "runner-died"))
    elif state == "failed":
        causes.append(why_failed(record, facts))
    elif state == "timeout" and facts["waiting"]:
        causes.append((OUTSIDE, "retrying"))
    elif state != "ok":
        causes.append((SESSION, state))
    return causes


# --- one attempt, and where its slot stands ----------------------------------

@dataclass(frozen=True)
class Attempt:
    """What a record means for the batch."""
    id: str
    number: int
    state: str
    counts: bool
    trouble: bool                 # something outside went wrong, whatever decides about the slot
    cause: str | None
    code: str | None
    cost: float | None
    charge: float
    seconds: float | None
    stop: str | None
    resets: float | None


def assess(record, index, reasons=None, counts=None):
    """Turn a record into an attempt. A caller may bring its own reasons, or its own rule for what counts."""
    facts = read_facts(record, index)
    counts = bool(record["output"]) if counts is None else counts
    causes = [] if counts else find_causes(record, facts, record["void_reasons"] if reasons is None else reasons)
    if not counts and not causes:
        raise Unsorted("a record gives no output and no reason")
    # The session's cause decides when both kinds appear.
    cause, code = next((pair for pair in causes if pair[0] == SESSION), causes[0] if causes else (None, None))
    codes = {pair[1] for pair in causes}
    stop = ("left-running" if record["left_running"] else "usage-limit" if facts["limited"] or "usage-limit" in codes
            else "sign-in" if "sign-in" in codes else None)
    trouble = any(pair[0] == OUTSIDE for pair in causes)
    return Attempt(record["id"], record["attempt"], record["state"], counts, trouble, cause, code,
                   record["cost_usd"], charge(record), record["seconds"], stop, facts["resets"])


def standing(attempts, most):
    """The repeat rule. Say whether a slot is done, lost or open, from all its attempts."""
    if any(attempt.counts for attempt in attempts):
        return "done"
    if any(attempt.cause == SESSION for attempt in attempts) or len(attempts) >= most:
        return "lost"
    return "open"


# --- the cap rule ------------------------------------------------------------

def charge(record):
    """What a record counts for. An unknown cost counts as the whole limit of the run."""
    if record["cost_usd"] is not None:
        return record["cost_usd"]
    return max(record["limit_usd"], record["cost_at_least_usd"])


def fits(spent, limit, in_flight, cap):
    """Say whether one more run fits: the cost so far, the runs in flight at their limit, and the next."""
    return spent + limit * in_flight + limit <= cap + 1e-9


# --- the plan of a batch -----------------------------------------------------

@dataclass(frozen=True)
class Slot:
    round: int
    place: int
    case: str
    arm: str
    run: int

    @property
    def key(self):
        return self.case, self.arm, self.run


@dataclass
class Plan:
    """What a script hands over: its slots, and how to run and to read one."""
    slots: list
    launch: object                # takes a slot, and returns its record
    limit: float                  # dollars for one run
    settings: dict                # the block "batch" of arms.json
    pins: dict                    # the hashes that must stay the same over all starts
    belongs: object               # says whether an old record was made from the same inputs
    assess: object = assess
    others: set = field(default_factory=set)   # keys of slots that another command runs
    lost_allowed: float = math.inf
    notes: list = field(default_factory=list)


STOPS = {
    # name: (exit code, what to say)
    "asked": (3, "It was asked to stop. The same command goes on."),
    "broke": (4, "The batch itself broke: {detail}. The records are kept, and the same command goes on."),
    "cap": (5, "The next run could pass the cap. The same command with a higher --cap goes on."),
    "usage-limit": (6, "The usage limit of the account is reached. {detail} The same command goes on after that."),
    "sign-in": (7, "The host could not sign in, or the account is on hold. Sign in. Then the same command goes on."),
    "lost": (8, "An arm lost more slots than the protocol allows. The maintainer decides how to go on."),
    "outside": (9, "Runs failed one after another for a cause outside the session: {detail}. "
                   "Look into it. Then the same command goes on."),
    "left-running": (10, "A session may still run and spend. {detail} The same command goes on once it has ended."),
    "changed": (11, "A run was refused before it began: {detail}."),
    "unsorted": (12, "Run {detail} ended in a way that the table of causes does not know. Its record says how.")}

# If several runs in flight ask for a stop, the first of these names is the one to report.
GRAVEST = ("left-running", "usage-limit", "sign-in")


class Work:
    """The slots, their attempts so far, and the rules that read them."""

    def __init__(self, plan, index, cap):
        self.plan, self.index, self.cap = plan, index, cap
        self.done = {key: [] for key in [*(slot.key for slot in plan.slots), *sorted(plan.others)]}
        self.spent = 0.0
        self.assumed = 0.0

    def add(self, key, attempt):
        """Take in an attempt, of these slots or of the other command's. Each one counts against the cap."""
        self.spent += attempt.charge
        self.assumed += attempt.charge if attempt.cost is None else 0
        self.done[key] = sorted([*self.done[key], attempt], key=lambda item: item.number)

    def state(self, slot):
        return standing(self.done[slot.key], self.plan.settings["attempts"])

    def count(self, state, arm=None):
        return sum(self.state(slot) == state for slot in self.plan.slots if arm in (None, slot.arm))

    def next(self, busy):
        """Go round by round. In a round, a repeat waits until every slot had its first attempt."""
        ready = [slot for slot in self.plan.slots if slot not in busy and self.state(slot) == "open"]
        return min(ready, key=lambda slot: (slot.round, len(self.done[slot.key]), slot.place), default=None)

    def too_many_lost(self):
        return any(self.count("lost", arm) > self.plan.lost_allowed for arm in {s.arm for s in self.plan.slots})


# --- the loop ----------------------------------------------------------------

def work_through(work, parallel, asked, say):
    """Run every open slot. Return why it stopped and a detail, or None when nothing is left.

    After a stop it launches nothing more, and it waits for the runs in flight.
    """
    flight, failed_in_a_row, one_was_sound, stop = {}, 0, False, None
    with ThreadPoolExecutor(parallel) as pool:
        while True:
            if not stop and asked():
                stop = "asked", ""
            if not stop and work.too_many_lost():
                stop = "lost", ""
            # One run goes alone until it is sound, so that a wrong setup or an outage costs one attempt.
            width = parallel if one_was_sound and not failed_in_a_row else 1
            while not stop and len(flight) < width:
                slot = work.next(set(flight.values()))
                if slot is None:
                    break
                if not fits(work.spent, work.plan.limit, len(flight), work.cap):
                    # A run in flight may cost less than its limit, so wait for it first.
                    stop = None if flight else ("cap", "")
                    break
                flight[pool.submit(work.plan.launch, slot)] = slot
            if not flight:
                return stop
            for future in wait(flight, timeout=1, return_when=FIRST_COMPLETED).done:
                slot = flight.pop(future)
                try:
                    record = future.result()
                    attempt = work.plan.assess(record, work.index)
                except Unsorted:
                    stop = stop or ("unsorted", record["id"])
                    continue
                except Refused as why:
                    stop = stop or ("changed", str(why))
                    continue
                except Exception as error:
                    stop = stop or ("broke", where(error))
                    continue
                work.add(slot.key, attempt)
                failed_in_a_row = failed_in_a_row + 1 if attempt.trouble else 0
                one_was_sound = one_was_sound or not attempt.trouble
                if attempt.stop:
                    stop = graver(stop, (attempt.stop, stop_detail(attempt)))
                elif failed_in_a_row >= work.plan.settings["outside_in_a_row"]:
                    stop = stop or ("outside", attempt.code)
                write_attempts(work)
                say(progress(work, slot, attempt, len(flight)))


def where(error):
    """Name an error by its kind and its place in the code. Its text could hold a word from a case."""
    last = traceback.extract_tb(error.__traceback__)[-1]
    return f"{type(error).__name__} at {Path(last.filename).name}:{last.lineno}"


def graver(old, new):
    rank = {name: place for place, name in enumerate(GRAVEST)}
    return new if not old or rank[new[0]] < rank.get(old[0], len(rank)) else old


def stop_detail(attempt):
    if attempt.stop == "left-running":
        return "End the claude process that this batch started."
    if attempt.stop != "usage-limit":
        return ""
    if attempt.resets is None:
        return "The events do not say when it resets."
    return f"It resets at {time.strftime('%Y-%m-%d %H:%M', time.localtime(attempt.resets))}, local time."


# --- what is shown and written down ------------------------------------------

def dollars(attempt):
    return "cost unknown" if attempt.cost is None else f"${attempt.cost:.2f}"


def progress(work, slot, attempt, running):
    result = "counts" if attempt.counts else f"{attempt.cause} cause: {attempt.code}"
    return (f"{time.strftime('%H:%M:%S')} {slot.arm}, attempt {len(work.done[slot.key])}: {attempt.state}, "
            f"{result}, {dollars(attempt)} | {work.count('done')} of {len(work.plan.slots)} done, "
            f"{work.count('lost')} lost, {running} running | ${work.spent:.2f} of ${work.cap:.2f}")


def write_attempts(work):
    """Write one line for every attempt: its cause, its cost, and whether its slot gets another one."""
    fresh = work.index / "attempts.csv.new"
    with open(fresh, "w", encoding="utf-8", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(["id", "case", "arm", "run", "attempt", "state", "counts", "cause", "code",
                        "repeat", "cost_usd", "charged_usd", "seconds"])
        for key, tries in work.done.items():
            still_open = standing(tries, work.plan.settings["attempts"]) == "open"
            for place, a in enumerate(tries, 1):
                table.writerow([a.id, *key, a.number, a.state, a.counts, a.cause or "", a.code or "",
                                place < len(tries) or still_open, "unknown" if a.cost is None else a.cost,
                                a.charge, a.seconds])
    with contextlib.suppress(PermissionError):
        # Another program may have the old list open. The next attempt writes it again.
        os.replace(fresh, work.index / "attempts.csv")


def summary(work):
    lines = [f"{'arm':18}{'slots':>6}{'done':>6}{'lost':>6}{'open':>6}{'attempts':>10}{'known':>9}{'assumed':>9}"]
    causes = Counter()
    for arm in sorted({slot.arm for slot in work.plan.slots}):
        tries = [a for slot in work.plan.slots if slot.arm == arm for a in work.done[slot.key]]
        causes.update(f"{a.cause}: {a.code}" for a in tries if not a.counts)
        known = sum(a.cost for a in tries if a.cost is not None)
        assumed = sum(a.charge for a in tries if a.cost is None)
        slots = sum(slot.arm == arm for slot in work.plan.slots)
        lines.append(f"{arm:18}{slots:6}" + "".join(f"{work.count(s, arm):6}" for s in ("done", "lost", "open"))
                     + f"{len(tries):10}{known:9.2f}{assumed:9.2f}")
    left = work.count("open")
    lines.append("Causes: " + (", ".join(f"{name} {n}" for name, n in sorted(causes.items())) or "none"))
    lines.append(f"The whole output folder counts ${work.spent:.2f} against the cap. "
                 f"Of this, ${work.assumed:.2f} is assumed, because a cost is unknown.")
    lines.append(f"Left: {left} slots, for at most ${left * work.plan.limit:.2f} without a repeat.")
    return "\n".join(lines)


# --- starting, and going on --------------------------------------------------

@contextlib.contextmanager
def only_one(index):
    """Hold a lock on the output folder. The system frees it when this process ends, however it ends."""
    with open(index / "batch.lock", "ab") as file:
        try:
            if os.name == "nt":
                import msvcrt
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Refused("another batch is running on this output folder") from None
        yield


def keep_pins(index, pins):
    """Refuse to go on with another freeze file or another list of hashes than the first start had."""
    path = index / "batch.pins"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != pins:
            raise Refused("the output folder belongs to another freeze file or another list of hashes")
        return
    if any(index.glob("*.json")):
        raise Refused("the output folder holds records that no batch made")
    path.write_text(json.dumps(pins), encoding="utf-8")


def read_records(plan, index):
    """Return every record of the folder with its key. Refuse a folder that holds anything else."""
    known, records = {slot.key for slot in plan.slots}, []
    for path in sorted(index.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            key = record["case"], record["arm"], record["run"]
            fine = key in known | plan.others and plan.belongs(record)
        except (KeyError, TypeError, ValueError):
            fine = False
        if not fine:
            raise Refused(f"the record {path.stem} cannot be read, or it was made from other inputs")
        records.append((key, record))
    return records


def still_running(record, index):
    """Say whether a session of a dead runner still runs. Another program may hold a file for a moment."""
    if record["state"] != "started" and not record["left_running"]:
        return False
    for path in step_files(record, index):
        for _ in range(5):
            if not still_held(path):
                break
            time.sleep(0.5)
        else:
            return True
    return False


def take_up(plan, index, cap):
    """Work out from the records where the batch stands. Return it with a reason not to go on, or None."""
    work, stop, now = Work(plan, index, cap), None, time.time()
    for key, record in read_records(plan, index):
        attempt = plan.assess(record, index)
        work.add(key, attempt)
        if stop and stop[0] == "left-running":
            continue
        if still_running(record, index):
            stop = "left-running", "A session of an earlier start has not ended."
        elif attempt.stop == "usage-limit" and (attempt.resets or 0) > now:
            stop = stop or ("usage-limit", stop_detail(attempt))
    return work, stop


def add_options(parser):
    parser.add_argument("--frozen", help="the freeze file")
    parser.add_argument("--hashes", help="the list of hashes, as `run_batch.py hash` prints it")
    parser.add_argument("--cap", type=float, help="dollars that all runs in the output folder may cost together")
    parser.add_argument("--parallel", type=int, default=3, help="how many runs go on at the same time")
    parser.add_argument("--dry-run", action="store_true", help="print the counts, and start nothing")
    parser.add_argument("--limit-lifted", action="store_true",
                        help="go on before the reset time that the events gave")
    parser.add_argument("--claude", help="path of the claude program")


def check_options(args):
    """Refuse a start without its three guards. There is no default for any of them."""
    missing = [name for name in ("frozen", "hashes", "cap") if getattr(args, name) is None]
    if missing and not args.dry_run:
        raise Refused(f"missing: {', '.join('--' + name for name in missing)}")
    if args.cap is not None and not 0 < args.cap < math.inf:
        raise Refused("--cap must be a number above zero")
    if args.parallel < 1:
        raise Refused("--parallel must be at least 1")


def open_freeze(args, own_files):
    """Load the freeze file, and hold the scripts that run now against it. Return it with the settings."""
    if args.frozen is None:
        return None, json.loads(CONFIG.read_bytes())
    freeze = load_freeze(args.frozen)
    differ = [name for name, used in own_files.items() if freeze["files"].get(name) != used]
    if differ:
        raise Refused(f"the freeze does not hold these scripts as they run now: {differ}")
    return freeze, json.loads(read_source(CONFIG, freeze))


def own_hashes(*names):
    here = Path(__file__).resolve().parent
    return {(here / name).relative_to(REPO).as_posix(): sha256((here / name).read_bytes()) for name in names}


def hash_list(folder):
    """Hash each folder and each JSON file that stands directly in a folder."""
    return {path.name: tree_hash(path) if path.is_dir() else sha256(path.read_bytes())
            for path in sorted(Path(folder).iterdir())
            if path.is_dir() or (path.suffix == ".json" and path.name != HASH_LIST)}


def check_hashes(folder, list_path):
    """Compare a folder with its list. Return the hashes, and the hash of the list itself."""
    try:
        data = Path(list_path).read_bytes()
        listed = json.loads(data)["sha256"]
        found = hash_list(folder)
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise Refused(f"the list of hashes or its folder cannot be read ({type(error).__name__})") from None
    if found != listed:
        differ = sorted(name for name in {*found, *listed} if found.get(name) != listed.get(name))
        raise Refused(f"these entries differ from the list of hashes: {differ}")
    return found, sha256(data)


def tell(line):
    print(line, flush=True)


def carry_out(plan, out, args, say=tell):
    """Do what the options ask for. Return the exit code."""
    index = Path(out).resolve() / "index"
    for note in plan.notes:
        say(note)
    if args.dry_run:
        work, _ = take_up(plan, index, args.cap or math.inf)
        rounds = Counter((slot.round, slot.arm) for slot in plan.slots)
        for (number, arm), slots in sorted(rounds.items()):
            say(f"round {number}, {arm}: {slots} slots")
        order = json.dumps([slot.key for slot in plan.slots])
        say(f"The order has the mark {sha256(order.encode())[:12]}. The same inputs give the same mark.")
        say(summary(work))
        return 0
    index.mkdir(parents=True, exist_ok=True)
    stop_file = index.parent / "stop"
    with only_one(index):
        keep_pins(index, plan.pins)
        work, stop = take_up(plan, index, args.cap)
        write_attempts(work)
        if not stop or (stop[0] == "usage-limit" and args.limit_lifted):
            stop = work_through(work, args.parallel, lambda: INTERRUPTED or stop_file.exists(), say)
        write_attempts(work)
        say(summary(work))
        if not stop:
            say(" ".join(["Every slot is done or lost.", *plan.notes]))
            return 0
        if stop[0] == "asked":
            stop_file.unlink(missing_ok=True)
        code, text = STOPS[stop[0]]
        say(f"Stopped ({stop[0]}). " + " ".join(text.format(detail=stop[1]).split()))
        return code


INTERRUPTED = []


def main(run, argv):
    """Call a script's own part. A first Ctrl+C asks the batch to stop."""
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: INTERRUPTED.append(1))
    try:
        return run(argv)
    except Refused as why:
        print(f"refused, and nothing was started: {why}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"the batch broke: {where(error)}", file=sys.stderr)
        return 4
