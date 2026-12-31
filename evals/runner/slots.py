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
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import last_result, read_stream  # noqa: E402
from run_case import (CONFIG, REPO, Refused, load_freeze, read_cost, read_source, sha256,  # noqa: E402
                      saved_attempts, slot_name, still_held, tree_hash)

HASH_LIST = "hashes.json"
OUTSIDE, SESSION = "outside", "session"


class Unsorted(Refused):
    """A run that these rules cannot sort. A person must look at it."""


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
    facts = {"error": None, "result": {}, "waiting": False, "limited": False, "resets": None, "reported": 0.0}
    for path in step_files(record, index):
        events, broken = read_stream(path.read_bytes())
        facts["error"], facts["result"] = None, last_result(events)
        facts["reported"] = max(facts["reported"], read_cost(events, None, 0.0)[1])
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
    raise Unsorted("it ended in a way that the table of causes does not know")


def why_failed(record, facts):
    """Sort a run with the state `failed`."""
    result = facts["result"]
    if record["error"]:
        # The runner itself writes an error. Only the first form speaks about the session.
        return (SESSION, "failed") if re.match(r"step \d+ did not start", record["error"]) else (OUTSIDE, "runner")
    if not result:
        return OUTSIDE, "host"
    names = (facts["error"], result.get("api_error_status"), result.get("terminal_reason"), result.get("subtype"))
    return next((FAILURES[name] for name in names if isinstance(name, (str, int)) and name in FAILURES),
                (SESSION, "failed"))


def find_causes(record, facts, reasons):
    """Return every cause that kept a run out, as pairs of cause and code. How the session ended comes first."""
    causes, state = [why_void(reason) for reason in reasons], record["state"]
    if {(OUTSIDE, "events"), (OUTSIDE, "setup")} & set(causes):
        # A session with a wrong setup or a cut stream does not show whether it would have read the rules page.
        causes = [pair for pair in causes if pair != (SESSION, "rules")]
    end = {"ok": None, "started": (OUTSIDE, "runner-died")}.get(state, (SESSION, state))
    if state == "failed":
        end = why_failed(record, facts)
    elif state == "timeout" and facts["waiting"]:
        end = OUTSIDE, "retrying"
    return [end, *causes] if end else causes


# --- one attempt, and where its slot stands ----------------------------------

@dataclass(frozen=True)
class Attempt:
    """What a record means for the batch."""
    id: str
    claim: str                    # the name of its file in index/claims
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
        raise Unsorted("its record gives no output and no reason")
    # The session's cause decides when both kinds appear.
    cause, code = next((pair for pair in causes if pair[0] == SESSION), causes[0] if causes else (None, None))
    codes = {pair[1] for pair in causes}
    stop = ("left-running" if record["left_running"] else "usage-limit" if facts["limited"] or "usage-limit" in codes
            else "sign-in" if "sign-in" in codes else None)
    trouble = any(pair[0] == OUTSIDE for pair in causes)
    return Attempt(record["id"], claim_name(record), record["attempt"], record["state"], counts, trouble, cause, code,
                   record["cost_usd"], charge(record, facts["reported"]), record["seconds"], stop, facts["resets"])


def claim_name(record):
    return f"{record['slot']}.{record['attempt']}"


def standing(attempts, most):
    """The repeat rule. Say whether a slot is done, lost or open, from all its attempts."""
    if any(attempt.counts for attempt in attempts):
        return "done"
    if any(attempt.cause == SESSION for attempt in attempts):
        return "lost"
    # The account says nothing about the slot. Each such attempt also stops the batch, so none goes on without an end.
    return "lost" if sum(attempt.code not in ("usage-limit", "sign-in") for attempt in attempts) >= most else "open"


# --- the cap rule ------------------------------------------------------------

def charge(record, reported=0.0):
    """What a record counts for. An unknown cost counts as the whole limit, or as more if more was reported."""
    if record["cost_usd"] is not None:
        return record["cost_usd"]
    return max(record["limit_usd"], record["cost_at_least_usd"], reported)


def fits(spent, limit, runs, cap):
    """Say whether this many runs fit under the cap: the cost so far, and each of them at its full limit."""
    return spent + limit * runs <= cap + 1e-9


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
    belongs: object               # says whether an old record was made from the same inputs, and the same claim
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
    "lost": (8, "More slots were lost than the protocol allows: {detail}. The maintainer decides how to go on. "
                "Until then, start no other command of the test."),
    "outside": (9, "Runs failed one after another for a cause outside the session: {detail}. "
                   "Look into it. Then the same command goes on."),
    "left-running": (10, "A session may still run and spend. {detail} The same command goes on once it has ended."),
    "changed": (11, "A run was refused before it began: {detail}."),
    "look": (12, "Someone must look at this first: {detail}. README.md says how to go on.")}

# If several runs in flight ask for a stop, the first of these names is the one to report.
GRAVEST = ("left-running", "look", "usage-limit", "sign-in")


class Work:
    """The slots, their attempts so far, and the rules that read them."""

    def __init__(self, plan, index, cap):
        self.plan, self.index, self.cap = plan, index, cap
        self.done = {key: [] for key in [*(slot.key for slot in plan.slots), *sorted(plan.others)]}
        self.spent = 0.0
        self.assumed = 0.0
        self.elsewhere = Counter()    # the lost slots of each arm in the test's other output folders

    def add(self, key, attempt):
        """Take in an attempt, of these slots or of the other command's. Each one counts against the cap."""
        self.spent += attempt.charge
        self.assumed += attempt.charge if attempt.cost is None else 0
        self.done[key] = sorted([*self.done[key], attempt], key=lambda item: item.number)

    def read(self, record, wrong=None):
        """Turn a record into an attempt. One that cannot be sorted stops the batch, and it keeps its charge."""
        try:
            if wrong:
                raise Unsorted(wrong)
            return self.plan.assess(record, self.index)
        except Unsorted as why:
            reported = read_facts(record, self.index)["reported"]
            return Attempt(record["id"], claim_name(record), record["attempt"], record["state"], False, True, None,
                           str(why), record["cost_usd"], charge(record, reported), record["seconds"], "look", None)

    def state(self, slot):
        return standing(self.done[slot.key], self.plan.settings["attempts"])

    def count(self, state, arm=None):
        return sum(self.state(slot) == state for slot in self.plan.slots if arm in (None, slot.arm))

    def next(self, busy):
        """Go round by round. In a round, a repeat waits until every slot had its first attempt."""
        ready = [slot for slot in self.plan.slots if slot not in busy and self.state(slot) == "open"]
        return min(ready, key=lambda slot: (slot.round, len(self.done[slot.key]), slot.place), default=None)

    def lost(self):
        """Count the lost slots of each arm in this output folder, whichever command runs it."""
        return Counter(key[1] for key, tries in self.done.items()
                       if standing(tries, self.plan.settings["attempts"]) == "lost")

    def too_many_lost(self):
        """Name the arms that lost too many slots, over all commands and all folders of the test."""
        lost = self.lost() + self.elsewhere
        return sorted({shown(arm) for arm, number in lost.items() if number > self.plan.lost_allowed})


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
            arms = work.too_many_lost()
            if arms and not stop:
                stop = "lost", ", ".join(arms)
            # One run goes alone until it is sound, so that a wrong setup or an outage costs one attempt.
            # Side by side, one more limit than that of all runs must stay free. Near the cap a run goes alone
            # too, so that only one can pass its limit there.
            roomy = fits(work.spent, work.plan.limit, parallel + 1, work.cap)
            width = parallel if one_was_sound and not failed_in_a_row and roomy else 1
            while not stop and len(flight) < width:
                slot = work.next(set(flight.values()))
                if slot is None:
                    break
                if not fits(work.spent, work.plan.limit, 1, work.cap):
                    stop = "cap", ""
                    break
                flight[pool.submit(work.plan.launch, slot)] = slot
            if not flight:
                return stop
            for future in wait(flight, timeout=1, return_when=FIRST_COMPLETED).done:
                slot = flight.pop(future)
                try:
                    attempt = work.read(future.result())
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
                    stop = stop or ("outside", attempt.code if attempt.cause == OUTSIDE else "see its record")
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
        return f"README.md says how to find the process of run {attempt.id}."
    if attempt.stop == "look":
        return f"attempt {attempt.claim}: {attempt.code}"
    if attempt.stop != "usage-limit":
        return ""
    if attempt.resets is None:
        return "The events do not say when it resets."
    return f"It resets at {time.strftime('%Y-%m-%d %H:%M', time.localtime(attempt.resets))}, local time."


# --- what is shown and written down ------------------------------------------

def is_start(arm):
    """Say whether an arm is a list of the test of starting. How its sessions end is a result, so no line shows it."""
    return arm.startswith("starts-")


def shown(arm):
    return "starts" if is_start(arm) else arm


def dollars(attempt):
    return "cost unknown" if attempt.cost is None else f"${attempt.cost:.2f}"


def finished(work):
    return f"{work.count('done') + work.count('lost')} of {len(work.plan.slots)} sessions are finished"


def progress(work, slot, attempt, running):
    if is_start(slot.arm):
        return (f"{time.strftime('%H:%M:%S')} {finished(work)}, {running} running | "
                f"${work.spent:.2f} of ${work.cap:.2f}")
    result = "counts" if attempt.counts else f"{attempt.cause or 'unknown'} cause: {attempt.code}"
    return (f"{time.strftime('%H:%M:%S')} {slot.arm}, attempt {len(work.done[slot.key])}: {attempt.state}, "
            f"{result}, {dollars(attempt)} | {work.count('done')} of {len(work.plan.slots)} done, "
            f"{work.count('lost')} lost, {running} running | ${work.spent:.2f} of ${work.cap:.2f}")


def write_attempts(work):
    """Write one line for every attempt: its cause, its cost, and whether its slot gets another one."""
    fresh = work.index / "attempts.csv.new"
    with open(fresh, "w", encoding="utf-8", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(["id", "claim", "case", "arm", "run", "attempt", "state", "counts", "cause", "code",
                        "repeat", "cost_usd", "charged_usd", "seconds"])
        for key, tries in work.done.items():
            still_open = standing(tries, work.plan.settings["attempts"]) == "open"
            for place, a in enumerate(tries, 1):
                table.writerow([a.id, a.claim, *key, a.number, a.state, a.counts, a.cause or "", a.code or "",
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
        causes.update(f"{a.cause or 'unknown'}: {a.code}" for a in tries if not a.counts)
        known = sum(a.cost for a in tries if a.cost is not None)
        assumed = sum(a.charge for a in tries if a.cost is None)
        slots = sum(slot.arm == arm for slot in work.plan.slots)
        lines.append(f"{arm:18}{slots:6}" + "".join(f"{work.count(s, arm):6}" for s in ("done", "lost", "open"))
                     + f"{len(tries):10}{known:9.2f}{assumed:9.2f}")
    left = work.count("open")
    lines.append("Causes: " + (", ".join(f"{name} {n}" for name, n in sorted(causes.items())) or "none"))
    if any(is_start(slot.arm) for slot in work.plan.slots):
        lines = [f"{finished(work)}."]
    lines.append(f"The whole output folder counts ${work.spent:.2f} against the cap. "
                 f"Of this, ${work.assumed:.2f} is assumed, because a cost is unknown.")
    lines.append(f"Left: {left} slots, for at most ${left * work.plan.limit:.2f} without a repeat.")
    return "\n".join(lines)


# --- starting, and going on --------------------------------------------------

@contextlib.contextmanager
def only_one(index, which="this output folder"):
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
            raise Refused(f"another batch is running on {which}") from None
        yield


def read_pins(index):
    path = index / "batch.pins"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def compare_pins(kept, pins):
    """Refuse other pins than those of the first start. One that is missing there counts as another.

    Only `investigate` has a list of keys, so its pin joins the others when that command first starts.
    """
    differ = [name for name, value in pins.items() if (value if name == "keys_sha256" and name not in kept else kept.get(name)) != value]
    if differ:
        raise Refused(f"the output folder belongs to another freeze file, another list or other settings: {', '.join(differ)}")


def keep_pins(index, pins):
    """Refuse to go on with another freeze file, another list or other settings than an earlier start had."""
    path, fresh, kept = index / "batch.pins", index / "batch.pins.new", read_pins(index)
    if kept:
        compare_pins(kept, pins)
    elif any(index.glob("*.json")):
        raise Refused("the output folder holds records that no batch made")
    fresh.write_text(json.dumps({**kept, **pins}), encoding="utf-8")
    os.replace(fresh, path)


def read_records(plan, index):
    """Return the records of the folder by the names of their claims. Refuse one that was made from other inputs."""
    known, records = {slot.key for slot in plan.slots} | plan.others, {}
    for path in sorted(index.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            ours = (record["case"], record["arm"], record["run"]) in known and plan.belongs(record)
            name = claim_name(record)
        except (KeyError, TypeError, ValueError):
            continue    # It is broken. Its claim, or the file itself, then stops the batch in take_up().
        if not ours:
            raise Refused(f"the record {path.stem} was made from other inputs")
        records[name] = record
    return records


def read_claims(index):
    """Return the run that took each attempt, by the name of the claim."""
    return {path.name: path.read_text(encoding="ascii", errors="replace").strip() for path in (index / "claims").glob("*")
            if re.fullmatch(r"[0-9a-f]{32}\.\d+", path.name)}


def what_differs(record, claimed, folder):
    """Say what does not fit together in an attempt, or return None. The record lists the files that belong to it."""
    if claimed != record["id"]:
        return "its claim is missing, or it names another run"
    for name, wanted in record["files"].items():
        path = folder / name
        if not path.is_file() or sha256(path.read_bytes()) != wanted:
            return f"{name} is missing or changed"
    return None


def settled(index, claim):
    """Return the cause that the maintainer gave to an attempt, by an empty file beside its claim."""
    return next((cause for cause in (SESSION, OUTSIDE) if (index / "claims" / f"{claim}.{cause}").exists()), None)


def still_running(record, index):
    """Say whether a session of a dead runner still runs. Another program may hold a file for a moment."""
    if record["state"] not in ("started", "unknown") and not record["left_running"]:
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
    """Work out from the folder where the batch stands. Return it with a reason not to go on, or None.

    An attempt has a claim, a record and files. Paid work could be forgotten if one of them is gone, so
    whatever does not fit together stops the batch until a person has looked at it.
    """
    work, stop, now = Work(plan, index, cap), None, time.time()
    records, claims = read_records(plan, index), read_claims(index)
    slot_keys = {slot_name(*key): key for key in work.done}
    for claim in sorted({*records, *claims}, key=lambda name: int(name.split(".")[1])):
        slot, number = claim.split(".")
        if slot not in slot_keys:
            raise Refused(f"the claim {claim} was made from other inputs")
        record = records.get(claim)
        wrong = what_differs(record, claims.get(claim), index.parent) if record else "its record is missing or broken"
        record = record or {"id": claims[claim], "slot": slot, "attempt": int(number), "state": "unknown",
                            "cost_usd": None, "cost_at_least_usd": 0.0, "limit_usd": plan.limit, "seconds": None,
                            "left_running": False}
        attempt = work.read(record, wrong)
        if attempt.counts and any(earlier.counts for earlier in work.done[slot_keys[slot]]):
            attempt = work.read(record, "its slot already has a result")
        # Without its claim, an attempt would be forgotten as soon as its record is lost too.
        cause = settled(index, claim) if attempt.stop == "look" and claim in claims else None
        if cause:
            attempt = replace(attempt, cause=cause, code="settled", stop=None)
        work.add(slot_keys[slot], attempt)
        if stop and stop[0] == "left-running":
            continue
        if still_running(record, index):
            stop = "left-running", f"The session of run {record['id']} has not ended."
        elif attempt.stop == "look" or attempt.stop == "usage-limit" and (attempt.resets or 0) > now:
            stop = graver(stop, (attempt.stop, stop_detail(attempt)))
    known = {*claims.values(), *(record["id"] for record in records.values())}
    found = {path.name.split(".")[0] for path in (*index.glob("*.json*"), *(index.parent / "outputs").glob("*"))}
    strays = sorted(found - known)
    if strays:
        stop = graver(stop, ("look", f"{len(strays)} runs left files, but no claim and no record, such as {strays[0]}"))
    return work, stop


def find_others(plan, folders):
    """Return the index folders of the test's other output folders. The word none says that there is none yet."""
    found = [Path(folder).resolve() / "index" for folder in folders if folder != "none"]
    for index in found:
        try:
            frozen = json.loads((index / "batch.pins").read_text(encoding="utf-8")).get("frozen_sha256")
        except (AttributeError, OSError, ValueError):
            raise Refused("the folder after --other holds no batch") from None
        if plan.pins.get("frozen_sha256") not in (None, frozen):
            raise Refused("the folder after --other belongs to another freeze file")
    return found


def look_elsewhere(work, index):
    """Add the lost slots of another output folder. Its money is its own, and nothing there is changed.

    Return its own reason not to go on, or None. An attempt that nobody can sort could be a lost one.
    The records say which slots there are. Of a settled attempt without a record, only the saved list still says it.
    """
    keys = set()
    for path in index.glob("*.json"):
        with contextlib.suppress(KeyError, TypeError, ValueError):
            record = json.loads(path.read_text(encoding="utf-8"))
            keys.add((record["case"], record["arm"], record["run"]))
    claims = read_claims(index)
    keys |= {key for claim, (run, key) in saved_attempts(index).items() if claims.get(claim) == run and settled(index, claim)}
    known = {slot_name(*key) for key in keys}
    gaps = sorted(claim for claim in claims if claim.split(".")[0] not in known)
    if gaps:
        raise Refused(f"in another output folder, nothing says which slot the claim {gaps[0]} belongs to. "
                      "Give the command of that folder first")
    try:
        there, stop = take_up(replace(work.plan, slots=[], others=keys, belongs=lambda record: True), index, math.inf)
    except Refused as why:
        raise Refused(f"in another output folder, {why}") from None
    work.elsewhere += there.lost()
    return stop and (stop[0], f"(in another output folder) {stop[1]}")


def survey(plan, index, cap, others):
    """Read this output folder, and the lost slots of the others. Return the work and a reason not to go on, or None."""
    work, stop = take_up(plan, index, cap)
    for there in filter(None, [look_elsewhere(work, other) for other in others]):
        stop = graver(stop, there)
    return work, stop


def add_options(parser):
    parser.add_argument("--frozen", help="the freeze file")
    parser.add_argument("--other", action="append", metavar="FOLDER",
                        help="the test's other output folder, or none if there is none yet. Its lost slots count too")
    parser.add_argument("--hashes", help="the list of hashes, as `run_batch.py hash` prints it")
    parser.add_argument("--cap", type=float, help="dollars that all runs in the output folder may cost together")
    parser.add_argument("--parallel", type=int, default=3, help="how many runs go on at the same time")
    parser.add_argument("--partial", action="store_true",
                        help="allow a part of the test, for a trial or for the one replacement of a lost check")
    parser.add_argument("--allow-lost", type=int, metavar="N",
                        help="the maintainer's decision to go on with up to N lost slots in an arm")
    parser.add_argument("--dry-run", action="store_true", help="print the counts, and start nothing")
    parser.add_argument("--limit-lifted", action="store_true",
                        help="go on before the reset time that the events gave")
    parser.add_argument("--claude", help="path of the claude program")


def check_options(args):
    """Refuse a start without its three guards. There is no default for any of them."""
    given = {name: getattr(args, name, None) for name in ("cases", "out", "frozen", "hashes")}
    blank = [name for name, path in given.items() if path is not None and not str(path).strip()]
    if blank:
        raise Refused(f"the path is blank for: {', '.join(blank)}")
    missing = [name for name in ("frozen", "hashes", "cap") if getattr(args, name) is None]
    if missing and not args.dry_run:
        raise Refused(f"missing: {', '.join('--' + name for name in missing)}")
    if args.cap is not None and not 0 < args.cap < math.inf:
        raise Refused("--cap must be a number above zero")
    if args.parallel < 1:
        raise Refused("--parallel must be at least 1")


def need_the_whole(args, missing):
    """Refuse to start a part of the test, unless the caller asks for one."""
    if missing and not (args.partial or args.dry_run):
        raise Refused(f"this is not the whole test: {missing}. --partial allows a part")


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
    if not args.other and not args.dry_run:
        raise Refused("missing: --other. Name the test's other output folder, or write none if there is none yet")
    index, others = Path(out).resolve() / "index", find_others(plan, args.other or ())
    for note in plan.notes:
        say(note)
    if args.dry_run:
        work, stop = survey(plan, index, args.cap or math.inf, others)
        rounds = Counter((slot.round, shown(slot.arm)) for slot in plan.slots)
        for (number, arm), slots in sorted(rounds.items()):
            say(f"round {number}, {arm}: {slots} slots")
        order = json.dumps([slot.key for slot in plan.slots])
        say(f"The order has the mark {sha256(order.encode())[:12]}. The same inputs give the same mark.")
        say(summary(work))
        return conclude(work, stop, say)
    index.mkdir(parents=True, exist_ok=True)
    stop_file = index.parent / "stop"
    with contextlib.ExitStack() as locks:
        locks.enter_context(only_one(index))
        for other in others:
            # So nothing can get lost there while this batch runs.
            locks.enter_context(only_one(other, "another output folder of the test"))
        keep_pins(index, plan.pins)
        work, stop = survey(plan, index, args.cap, others)
        if not stop or (stop[0] == "usage-limit" and args.limit_lifted):
            stop = work_through(work, args.parallel, lambda: INTERRUPTED or stop_file.exists(), say)
            # After any other stop the old list stays, because it may be all that still names an attempt.
            write_attempts(work)
        say(summary(work))
        if not stop:
            say(" ".join(["Every slot is done or lost.", *plan.notes]))
            return 0
        if stop[0] == "asked":
            stop_file.unlink(missing_ok=True)
        return conclude(work, stop, say)


def conclude(work, stop, say):
    """Say why nothing more starts, and return the exit code. Too many lost slots come last, and their code counts."""
    stops, arms = [stop] if stop and stop[0] != "lost" else [], work.too_many_lost()
    if arms:
        stops.append(("lost", ", ".join(arms)))
    return [0, *(say_stop(one, say) for one in stops)][-1]


def say_stop(stop, say):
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
