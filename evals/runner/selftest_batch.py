"""Check run_batch.py, run_starts.py and slots.py. No model is called and nothing is spent.

Usage: python selftest_batch.py
Exit code 0 means every check passed, and 1 means at least one failed or did not finish.
A fake runner tests the rules. The stand-in of selftest.py plays the host in whole batches.
"""
import ast
import contextlib
import io
import itertools
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_batch  # noqa: E402
import run_case as runner  # noqa: E402
import run_starts  # noqa: E402
import selftest  # noqa: E402
import slots  # noqa: E402
from freeze import freeze  # noqa: E402
from run_case import Refused  # noqa: E402
from selftest import COPY, DRAFT, OUTSIDE, TASK_DATE, expect  # noqa: E402
from slots import SESSION, Plan, Slot  # noqa: E402

HERE, REPO, CONFIG = selftest.HERE, runner.REPO, selftest.CONFIG
BATCH = CONFIG["batch"]
# A word that stands in every case, key, request and output here. No printed line may hold it.
SECRET = "Quillfeather"
AWAY = slots.OUTSIDE


# --- made-up events and records ----------------------------------------------

RESULT = {"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error"}
RETRY = {"type": "system", "subtype": "api_retry", "attempt": 1, "error_status": 529, "error": "overloaded"}
TEXT = {"type": "assistant", "message": {"content": [{"type": "text", "text": SECRET}]}}


def failed(error, **result):
    """The end of a session after an error of the host, in the form of a saved stream."""
    return [{**TEXT, "error": error, "is_api_error_message": True}, {**RESULT, **result}]


OVERAGE = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "isUsingOverage": True}}


def rejected(resets):
    return {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": resets}}


def broken(events, **changes):
    """What a run leaves when the host failed it."""
    return {"state": "failed", "output": None, "cost_usd": 0.0, "cost_at_least_usd": 0.0, "events": events, **changes}


HOST_DOWN = broken(failed("server_error", api_error_status=529))
SIGNED_OUT = broken(failed("authentication_failed", api_error_status=None, api_error="no_credential"))
POOR = {"state": "over-budget", "output": None, "cost_usd": 1.02, "cost_at_least_usd": 1.02}
NO_END = {"state": "timeout", "output": None, "cost_usd": None, "cost_at_least_usd": 0.0}


def write_record(index, ident, key, number, changes):
    """Write a record with its events, as the runner leaves them. Return the record."""
    changes = dict(changes)
    events, tail = changes.pop("events", []), changes.pop("tail", "")
    text = "".join(json.dumps(event) + "\n" for event in events) + tail
    slot = runner.sha256("\0".join(map(str, key)).encode())[:32]
    record = {"id": ident, "slot": slot, "case": key[0], "arm": key[1], "run": key[2], "attempt": number,
              "state": "ok", "error": None, "void": False, "void_reasons": [], "output": f"outputs/{ident}.md",
              "cost_usd": 0.1, "cost_at_least_usd": 0.1, "limit_usd": 1.0, "seconds": 1.0,
              "left_running": False, "steps": [{}], "skills_called": [], **changes}
    left = {f"index/{ident}.step1.events.jsonl": text, **({record["output"]: SECRET} if record["output"] else {})}
    for name, content in {**left, f"index/claims/{slot}.{number}": ident}.items():
        (index.parent / name).parent.mkdir(exist_ok=True)
        (index.parent / name).write_text(content, encoding="utf-8", newline="\n")
    record["files"] = {name: runner.sha256(content.encode()) for name, content in left.items()}
    (index / f"{ident}.json").write_text(json.dumps(record), encoding="utf-8")
    return record


class Fake:
    """A batch whose runs are made up, so that a check can play any course of events."""

    def __init__(self, root, slots_count=8, arms=("one",), lost=2, script=None, usual=None, seconds=0.0):
        self.out = Path(tempfile.mkdtemp(dir=root)) / "out"
        self.index = self.out / "index"
        self.index.mkdir(parents=True)
        self.slots = [Slot(1, place, f"case-{place}", arms[place % len(arms)], 1) for place in range(slots_count)]
        self.script, self.usual, self.seconds = script or {}, usual or {}, seconds
        self.launched, self.guard, self.running, self.widest, self.charged = [], threading.Lock(), 0, 0, 0.0
        self.on_launch = lambda: None
        self.plan = Plan(slots=self.slots, launch=self.launch, limit=1.0, settings=BATCH, pins={"freeze": "one"},
                         belongs=lambda record: True, lost_allowed=lost)

    def launch(self, slot):
        with self.guard:
            self.launched.append(slot.key)
            number = len(self.launched)
            self.running += 1
            self.widest = max(self.widest, self.running)
            self.on_launch()
        time.sleep(self.seconds)
        changes = self.script.get(number, self.script.get(slot.case, self.usual))
        try:
            if isinstance(changes, Exception):
                raise changes
            record = write_record(self.index, f"r{len(list(self.index.glob('*.json'))):03}-{number}", slot.key,
                                  self.launched.count(slot.key), changes)
            with self.guard:
                self.charged += slots.charge(record)
            return record
        finally:
            with self.guard:
                self.running -= 1

    def go(self, cap=100.0, parallel=3, lifted=False, dry=False, other=("none",)):
        lines = []
        args = SimpleNamespace(cap=cap, parallel=parallel, limit_lifted=lifted, dry_run=dry, other=other)
        code = slots.carry_out(self.plan, self.out, args, lines.append)
        return code, lines

    def attempts(self):
        text = (self.index / "attempts.csv").read_text(encoding="utf-8").splitlines()
        names = text[0].split(",")
        return [dict(zip(names, line.split(","))) for line in text[1:]]


def new_index(root):
    index = Path(tempfile.mkdtemp(dir=root)) / "index"
    index.mkdir()
    return index


def refuses(action, part=""):
    """Check that something is refused, and return the reason."""
    try:
        action()
    except Refused as why:
        expect(part in str(why), str(why))
        return str(why)
    raise AssertionError("it was not refused")


# --- the table of causes -----------------------------------------------------

def reasons_in_the_code():
    """Collect every reason that judge.py and run_step() can write, from their source."""
    def words(node):
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else ""
        parts = node.values if isinstance(node, ast.JoinedStr) else []
        return "".join(part.value if isinstance(part, ast.Constant) else "7" for part in parts)
    judge = ast.parse((HERE / "judge.py").read_text(encoding="utf-8"))
    case = ast.parse((HERE / "run_case.py").read_text(encoding="utf-8"))
    step = next(n for n in case.body if isinstance(n, ast.FunctionDef) and n.name == "run_step")
    found = set()
    for tree in (judge, step):
        skipped, inside = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
                skipped.add(node.body[0].value)
            if isinstance(node, ast.JoinedStr):
                skipped.update(node.values)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("ValueError", "TypeError"):
                skipped.update(node.args)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Unclear":
                inside.update(node.args)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Constant, ast.JoinedStr)) and node not in skipped:
                text = words(node)
                if node in inside:
                    found.add(f"Read: {text}")
                # A text that begins with the number of a step is an error, and no void reason.
                elif len(text.split()) >= 4 and not text.startswith("step "):
                    found.add(text)
    return found


def every_reason_is_in_the_table(root):
    found = reasons_in_the_code()
    expect(len(found) >= 24, sorted(found))
    for reason in found:
        fits = [row for row in slots.VOID_CAUSES if slots.re.match(row[0], reason)]
        expect(len(fits) == 1, (reason, fits))
    used = {row[0] for row in slots.VOID_CAUSES for reason in found if slots.re.match(row[0], reason)}
    expect(used == {row[0] for row in slots.VOID_CAUSES}, "a row of the table fits no reason in the code")


RULES, CUT = "the rules page was not read", "the events end in half a line"
READ_OUT = "Read: a path outside the allowed folders: x"
SORTED = {
    # name: (what the record and its events show, cause, code)
    "another setup": ({"void_reasons": ["the session did not start as expected, tools: []"]}, AWAY, "setup"),
    "cut events": ({"void_reasons": [CUT]}, AWAY, "events"),
    "an unknown cost": ({"void_reasons": ["the result gives no usable cost"]}, AWAY, "cost"),
    "an outside read": ({"void_reasons": [READ_OUT]}, SESSION, "reach"),
    "a tool that it lacks": ({"void_reasons": ["a tool that the arm does not have: Bash"]}, SESSION, "tool"),
    "changed inputs": ({"void_reasons": ["the session changed its inputs"]}, SESSION, "inputs"),
    "no rules read, whole stream": ({"void_reasons": [RULES]}, SESSION, "rules"),
    "no rules read, cut stream": ({"void_reasons": [CUT, RULES]}, AWAY, "events"),
    "no rules read, another setup": (
        {"void_reasons": ["the session did not start as expected, skills: []", RULES]}, AWAY, "setup"),
    "no rules read, no cost": ({"void_reasons": ["the result gives no usable cost", RULES]}, SESSION, "rules"),
    "an outside read, cut stream": ({"void_reasons": [CUT, READ_OUT, RULES]}, SESSION, "reach"),
    "an outside read, another setup": (
        {"void_reasons": ["the session did not start as expected, model: 'x'", READ_OUT]}, SESSION, "reach"),
    "signed out": (SIGNED_OUT, AWAY, "sign-in"),
    "the usage limit, by its error": (broken(failed("rate_limit", api_error_status=429)), AWAY, "usage-limit"),
    "a usage notice before the token limit": (
        broken([OVERAGE, *failed("max_output_tokens")]), SESSION, "failed"),
    "a usage notice before a reply that was cut": (
        broken([OVERAGE, TEXT, {**RESULT, "is_error": False, "terminal_reason": "completed"}]), SESSION, "failed"),
    "a usage notice before an unnamed host error": (broken([rejected(5), RESULT]), AWAY, "host"),
    "signed out, after an event that nobody knows": (
        {**SIGNED_OUT, "void_reasons": ["an event that is not understood: x/y"]}, AWAY, "sign-in"),
    "the host is full": (HOST_DOWN, AWAY, "host"),
    "an unnamed host error": (broken([RESULT]), AWAY, "host"),
    "no result at all": (broken([TEXT], cost_usd=None), AWAY, "host"),
    "the runner broke": (broken([], error="OSError: x"), AWAY, "runner"),
    "an old document in the way": (
        broken([TEXT, RESULT], error="step 2 did not start: its document was already there"), SESSION, "failed"),
    "a reply that was cut": (
        broken([TEXT, {**RESULT, "is_error": False, "terminal_reason": "completed"}]), SESSION, "failed"),
    "the token limit": (broken(failed("max_output_tokens")), SESSION, "failed"),
    "host error after an outside read": ({**HOST_DOWN, "void_reasons": [READ_OUT]}, SESSION, "reach"),
    "a dead runner": ({"state": "started", "output": None, "cost_usd": None}, AWAY, "runner-died"),
    "over the limit": (POOR, SESSION, "over-budget"),
    "no output": ({"state": "no-output", "output": None}, SESSION, "no-output"),
    "a timeout": ({**NO_END, "events": [TEXT]}, SESSION, "timeout"),
    "a timeout after a resolved retry": ({**NO_END, "events": [RETRY, TEXT]}, SESSION, "timeout"),
    "a timeout in an open retry": ({**NO_END, "events": [TEXT, RETRY]}, AWAY, "retrying"),
    "a timeout with half an answer to a retry": (
        {**NO_END, "events": [TEXT, RETRY], "tail": '{"type": "assis'}, SESSION, "timeout"),
}


def causes_are_sorted(root):
    index = new_index(root)
    for number, (name, (changes, cause, code)) in enumerate(SORTED.items()):
        record = write_record(index, f"r{number}", ("c", "a", 1), 1, {"output": None, **changes})
        attempt = slots.assess(record, index)
        expect((attempt.cause, attempt.code) == (cause, code), (name, attempt))


def last_step_decides(root):
    """A retry at the end of step one says nothing about a timeout in step two."""
    index = new_index(root)
    record = write_record(index, "r", ("c", "a", 1), 1, {**NO_END, "events": [TEXT, RETRY]})
    (index / "r.step2.events.jsonl").write_text(json.dumps(TEXT) + "\n", encoding="utf-8")
    expect(slots.assess(record, index).cause == SESSION, "the first step decided")


def repeat_rule(root):
    index = new_index(root)
    made = {name: slots.assess(write_record(index, name, ("c", "a", 1), 1, changes), index)
            for name, changes in (("good", {}), ("away", HOST_DOWN), ("poor", POOR), ("out", SIGNED_OUT),
                                  ("limit", broken(failed("rate_limit", api_error_status=429))))}
    # Such an attempt never counts, so it must always stop the batch. Else a slot could go on without an end.
    expect(made["out"].stop == "sign-in" and made["limit"].stop == "usage-limit", made)
    for tries, wanted in (("", "open"), ("good", "done"), ("away", "open"), ("away away", "open"),
                          ("away away away", "lost"), ("away away good", "done"), ("poor", "lost"),
                          ("away poor", "lost"), ("poor away", "lost"), ("limit limit out out", "open"),
                          ("away limit away out", "open"), ("away limit away away", "lost")):
        found = slots.standing([made[name] for name in tries.split()], 3)
        expect(found == wanted, (tries, found))


# --- the cap rule ------------------------------------------------------------

def cap_arithmetic(root):
    expect(slots.fits(9.0, 1.0, 1, 10.0) and not slots.fits(9.01, 1.0, 1, 10.0), "the edge is wrong")
    expect(slots.fits(7.0, 1.0, 3, 10.0) and not slots.fits(7.0, 1.0, 4, 10.0), "the number of runs does not count")
    known = {"cost_usd": 0.2, "cost_at_least_usd": 0.2, "limit_usd": 1.0}
    expect(slots.charge(known) == 0.2, "a known cost")
    expect(slots.charge({**known, "cost_usd": None}) == 1.0, "an unknown cost is the full limit")
    expect(slots.charge({**known, "cost_usd": None, "cost_at_least_usd": 1.3}) == 1.3, "a known part above it")


def cap_is_never_passed(root):
    """Play random courses. At each launch, the spent money and all open limits must fit under the cap."""
    for seed in range(12):
        rng = random.Random(seed)
        cap = rng.choice([1.0, 2.5, 4.0, 7.3])
        script = {n: rng.choice([{"cost_usd": rng.random()}, {}, HOST_DOWN, {**HOST_DOWN, "cost_usd": None},
                                 {"cost_usd": 1.0}]) for n in range(1, 60)}
        fake = Fake(root, 20, lost=99, script=script, seconds=0.002)
        over = []

        def look():
            if fake.charged + fake.running > cap + 1e-9:
                over.append((fake.charged, fake.running))
        fake.on_launch = look
        for _ in range(4):
            fake.go(cap=cap, parallel=rng.choice([1, 2, 5]))
        expect(not over and fake.charged <= cap + 1e-9, (seed, cap, over, fake.charged))


def cap_holds_with_overruns(root):
    """Each run passes its limit by 0.15. Near the cap runs go alone, so only one of them can pass it."""
    for cap in (7.6, 8.75, 9.9):
        fake = Fake(root, 20, usual={"cost_usd": 1.15}, seconds=0.01)
        fake.go(cap=cap)
        expect(fake.charged <= cap + 0.15 + 1e-9, (cap, fake.charged))


def uncertain_totals_free_no_money(root):
    """A run that reports 1.80 and then 0.10 dollars may have cost 1.80. A false total is no zero."""
    limit = CONFIG["limit_usd"]
    for call, charged in (({"results": [{"total_cost_usd": 1.8}, {"total_cost_usd": 0.1}]}, limit),
                          ({"results": [{"total_cost_usd": limit + 0.4}, {"total_cost_usd": 0.1}]}, limit + 0.4),
                          ({"result": {"total_cost_usd": False}}, limit)):
        bench = Bench(root, ("a-1",), nth={"1": call})
        code, lines = bench.go(cap=limit + 0.1)
        expect(code == 5 and bench.count_launches() == 1, (code, bench.count_launches(), lines))
        expect(f"counts ${charged:.2f} against the cap" in "\n".join(lines), lines)


def cap_stops_cleanly(root):
    fake = Fake(root, 8, usual={"cost_usd": 0.5})
    code, lines = fake.go(cap=2.6)
    expect(code == 5 and len(fake.launched) == 4, (code, fake.launched))
    expect("Left: 4 slots, for at most $4.00" in "\n".join(lines), lines)
    code, _ = fake.go(cap=2.6)
    expect(code == 5 and len(fake.launched) == 4, "a second start with the same cap launched a run")
    code, _ = fake.go(cap=10)
    expect(code == 0 and Counter(fake.launched).most_common(1)[0][1] == 1, (code, fake.launched))


def missing_cost_counts_full(root):
    fake = Fake(root, 3, script={1: {"output": None, "void_reasons": ["the result gives no usable cost"],
                                     "cost_usd": None}})
    code, lines = fake.go(cap=2.15)
    # 1.00 is assumed for the first run, and 0.10 is known for the second. The third does not fit.
    expect(code == 5 and len(fake.launched) == 3, (code, fake.launched, lines))
    expect(fake.attempts()[0]["cost_usd"] == "unknown" and fake.attempts()[0]["charged_usd"] == "1.0",
           fake.attempts())


def guards_are_needed(root):
    for drop in ("--cap", "--frozen", "--hashes"):
        given = {"--cap": "5", "--frozen": "f", "--hashes": "h"}
        del given[drop]
        line = ["arms", str(root), "out", *itertools.chain(*given.items())]
        refuses(lambda: run_batch.make_plan(run_batch.read_command(line)), f"missing: {drop}")
    for cap in ("0", "-1", "nan", "inf"):
        line = ["arms", str(root), "out", f"--cap={cap}", "--frozen", "f", "--hashes", "h"]
        refuses(lambda: run_batch.make_plan(run_batch.read_command(line)), "above zero")


# --- the order ---------------------------------------------------------------

def order_is_fixed(root):
    parts = {**{f"{a}-{n}": 1 for a in "ab" for n in range(1, 7)}, **{f"{a}-p{n}": 2 for a in "ab" for n in (1, 2, 3)}}
    planned = run_batch.rounds(CONFIG, parts)
    turned = run_batch.rounds(json.loads(json.dumps(CONFIG)), dict(reversed(parts.items())))
    expect(planned == turned, "the same inputs gave another order")
    expect(Counter(slot.arm for slot in planned) == {"plain": 36, "no-levels": 36, "statuses": 36,
                                                     "ordinary": 18, "workflow": 18}, "wrong counts")
    order = []
    for number in (1, 2, 3):
        mine = [slot for slot in planned if slot.round == number]
        expect(len(mine) == 48 == len({slot.key for slot in mine}) and {slot.run for slot in mine} == {number}, mine)
        order.append([slot.key[:2] for slot in mine])
        expect(order[-1] != sorted(order[-1]), "a round is not shuffled")
    expect(order[0] != order[1], "two rounds have one order")
    six = {(slot.case, slot.arm) for slot in run_batch.checks(CONFIG, parts)}
    expect(six == {("a-4", "investigate-plan"), ("a-6", "investigate-plan"), ("b-5", "investigate-plan"),
                   ("a-5", "investigate"), ("b-4", "investigate"), ("b-6", "investigate")}, six)


def repeats_wait_for_the_round(root):
    fake = Fake(root, 5, script={2: HOST_DOWN})
    fake.plan.slots[:] = [Slot(1 + place // 3, place % 3, f"case-{place}", "one", 1) for place in range(5)]
    code, _ = fake.go(parallel=1)
    expect(code == 0, code)
    expect([key[0][-1] for key in fake.launched] == ["0", "1", "2", "1", "3", "4"], fake.launched)
    second = [row for row in fake.attempts() if row["case"] == "case-1"]
    expect([(row["code"], row["repeat"]) for row in second] == [("host", "True"), ("", "False")], second)


def first_run_goes_alone(root):
    fake = Fake(root, 9, seconds=0.05)
    wide = []
    fake.on_launch = lambda: wide.append(fake.running)
    expect(fake.go()[0] == 0 and wide[0] == 1 and fake.widest == 3, wide)
    expect(fake.running == 0 and len(fake.launched) == 9, fake.launched)


# --- stops -------------------------------------------------------------------

def stops_with(code, script, launches=None, resume=0, **options):
    """Check that a course ends with this code, burns no slot twice, and can go on."""
    def check(root):
        fake = Fake(root, **{"slots_count": 8, "script": script, **options})
        found, lines = fake.go()
        expect(found == code, (found, lines))
        expect(launches is None or len(fake.launched) == launches, fake.launched)
        expect(max(Counter(fake.launched).values()) == 1, fake.launched)
        expect("Left: " in "\n".join(lines) and lines[-1].startswith("Stopped"), lines)
        fake.script, fake.usual = {}, {}
        expect(fake.go()[0] == resume, "it did not go on")
    return check


def wrong_setup_stops_it(root):
    """A host that loads no plugin also shows no read of the rules. That is not the session's fault."""
    bad = {"output": None, "void_reasons": ["the session did not start as expected, skills: []", RULES]}
    fake = Fake(root, 8, usual=bad)
    code, lines = fake.go()
    expect(code == 9 and len(fake.launched) == 2, (code, fake.launched, lines))
    expect([row["cause"] for row in fake.attempts()] == [AWAY, AWAY], fake.attempts())
    fake.usual = {}
    expect(fake.go()[0] == 0, "a slot was lost")
    # An outside read loses the slot. The wrong setup beside it must stop the batch all the same.
    fake = Fake(root, 8, usual={"output": None, "void_reasons": [*bad["void_reasons"], READ_OUT]})
    code, lines = fake.go()
    expect(code == 9 and [row["cause"] for row in fake.attempts()] == [SESSION, SESSION], (code, lines))
    expect("reach" not in lines[-1], "a fault of the session is given as a cause outside it")


def outage_costs_one_attempt_each(root):
    """An outage that starts in the middle must not use up the attempts of any slot."""
    fake = Fake(root, 12, script={n: HOST_DOWN for n in range(5, 40)}, seconds=0.01)
    for _ in range(3):
        expect(fake.go()[0] == 9, "it did not stop")
    expect(max(Counter(fake.launched).values()) == 1, fake.launched)
    fake.script = {}
    code, lines = fake.go()
    expect(code == 0 and "12 of 12 done, 0 lost" in "\n".join(lines), lines)


def usage_limit_waits_for_its_reset(root):
    later = time.time() + 3600
    limit = broken([rejected(later), *failed("rate_limit", api_error_status=429)])
    fake = Fake(root, 8, script={4: limit}, seconds=0.01)
    code, lines = fake.go()
    expect(code == 6 and time.strftime("%Y-%m-%d %H:%M", time.localtime(later)) in lines[-1], lines)
    before = len(fake.launched)
    code, lines = fake.go()
    expect(code == 6 and len(fake.launched) == before, "it went on before the reset")
    code, lines = fake.go(lifted=True)
    expect(code == 0, lines)
    fake = Fake(root, 8, script={2: broken([rejected(time.time() - 5), RESULT])})
    expect(fake.go()[0] == 6 and fake.go()[0] == 0, "it did not go on after the reset")


def usage_limit_in_a_sound_run(root):
    """Paid extra usage shows that the included usage is gone, although the run itself is sound."""
    fake = Fake(root, 8, script={2: {"events": [OVERAGE]}})
    code, lines = fake.go(parallel=1)
    expect(code == 6 and len(fake.launched) == 2 and "do not say when" in lines[-1], lines)
    fake = Fake(root, 8, script={2: broken([OVERAGE, *failed("max_output_tokens")])})
    expect(fake.go(parallel=1)[0] == 6 and fake.attempts()[1]["cause"] == SESSION, fake.attempts())
    fake.script = {}
    expect(fake.go()[0] == 0 and len(fake.launched) == 8, "a reply that ran out of tokens was repeated")


def usage_limit_uses_up_no_attempt(root):
    limit = broken([rejected(time.time() - 5), *failed("rate_limit", api_error_status=429)])
    fake = Fake(root, 1, usual=limit)
    for _ in range(4):
        expect(fake.go()[0] == 6, "it did not stop")
    fake.usual = {}
    expect(fake.go()[0] == 0 and len(fake.launched) == 5 and fake.attempts()[-1]["counts"] == "True", fake.attempts())
    normal = {"type": "rate_limit_event", "rate_limit_info": {
        "status": "allowed", "resetsAt": time.time() + 99, "overageStatus": "rejected", "isUsingOverage": False}}
    expect(Fake(root, 3, usual={"events": [normal]}).go()[0] == 0, "an ordinary notice stopped the batch")


def lost_slots_stop_it(root):
    script = {f"case-{n}": POOR for n in (0, 2, 4)}
    fake = Fake(root, 12, arms=("one", "two"), script=script)
    code, lines = fake.go(parallel=1)
    expect(code == 8 and len(fake.launched) == 5, (code, fake.launched))
    expect(fake.go()[0] == 8 and len(fake.launched) == 5, "it went on without a decision")
    fake.plan.lost_allowed = 3
    expect(fake.go()[0] == 0 and len(fake.launched) == 12, "the decision had no effect")
    fake = Fake(root, 12, arms=("one", "two"), script={f"case-{n}": POOR for n in (0, 1, 2, 3)})
    expect(fake.go()[0] == 0, "two lost slots in each arm are allowed")


def lost_slots_of_the_other_command(root):
    """The rule holds for every arm in the output folder, whichever command runs."""
    fake = Fake(root, 4)
    fake.plan.others = {("other", "plain", run) for run in (1, 2, 3)}
    (fake.index / "batch.pins").write_text(json.dumps({"freeze": "one"}))
    for run in (1, 2, 3):
        write_record(fake.index, f"lost{run}", ("other", "plain", run), 1, POOR)
    code, lines = fake.go()
    expect(code == 8 and not fake.launched and "plain" in lines[-1], (code, fake.launched, lines))
    fake.plan.lost_allowed = 3
    expect(fake.go()[0] == 0, "the decision had no effect")


def lost_slots_are_named_first(root):
    """Another stop that comes at the same time may not hide that too many slots are lost."""
    limit = {**POOR, "events": [rejected(time.time() + 99)]}
    for third in (limit, {**POOR, "void_reasons": [CUT]}):
        fake = Fake(root, 8, script={1: POOR, 2: {**POOR, "void_reasons": third.get("void_reasons", [])}, 3: third})
        for _ in range(2):
            code, lines = fake.go(parallel=1)
            expect(code == 8 and len(fake.launched) == 3, (code, lines))
    fake.plan.lost_allowed = 3
    expect(fake.go()[0] == 0, "the decision had no effect")


def left_running_wins(root):
    left = {**NO_END, "left_running": True, "error": "StillRunning: process 1 could not be stopped"}
    fake = Fake(root, 9, script={2: left, 3: SIGNED_OUT, 4: SIGNED_OUT}, seconds=0.03)
    code, lines = fake.go()
    expect(code == 10 and "README.md says how to find the process" in lines[-1], lines)


def refusal_burns_nothing(root):
    fake = Fake(root, 6, script={3: Refused("the host is 2, not 1")})
    code, lines = fake.go(parallel=1)
    expect(code == 11 and "the host is 2, not 1" in lines[-1] and len(fake.attempts()) == 2, lines)
    expect(fake.go()[0] == 0, "it did not go on")


def broken_runner_keeps_quiet(root):
    fake = Fake(root, 6, script={2: OSError(f"no such file: {SECRET}.csv")})
    code, lines = fake.go(parallel=1)
    expect(code == 4 and "OSError at" in lines[-1] and SECRET not in "\n".join(lines), lines)


def unknown_reason_stops_it(root):
    fake = Fake(root, 6, script={2: {"output": None, "void_reasons": [f"something new: {SECRET}"]}})
    code, lines = fake.go(parallel=1)
    expect(code == 12 and len(fake.launched) == 2 and SECRET not in "\n".join(lines), lines)
    code, lines = fake.go()
    expect(code == 12 and len(fake.launched) == 2 and "$0.20 against the cap" in "\n".join(lines), lines)


def stop_file_is_obeyed(root):
    fake = Fake(root, 9, seconds=0.05)
    fake.on_launch = lambda: (fake.out / "stop").touch() if len(fake.launched) == 4 else None
    code, lines = fake.go()
    expect(code == 3 and 4 <= len(fake.launched) < 9 and fake.running == 0, (code, fake.launched))
    expect(not (fake.out / "stop").exists() and fake.go()[0] == 0, "it did not go on")
    expect(max(Counter(fake.launched).values()) == 1 and len(fake.launched) == 9, fake.launched)


# --- going on from what is on disk -------------------------------------------

def dead_runner_is_repeated(root):
    fake = Fake(root, 4)
    # The limit is 1.00. The events show that the host reported more before the runner died.
    write_record(fake.index, "dead", fake.slots[1].key, 1, {
        **SORTED["a dead runner"][0], "events": [{"type": "result", "total_cost_usd": 1.6}]})
    (fake.index / "batch.pins").write_text(json.dumps({"freeze": "one"}))
    code, lines = fake.go()
    expect(code == 0 and len(fake.launched) == 4, fake.launched)
    rows = [row for row in fake.attempts() if row["case"] == "case-1"]
    expect([(row["code"], row["charged_usd"]) for row in rows] == [("runner-died", "1.6"), ("", "0.1")], rows)


def move_out(index, pattern):
    """Move files out of the output folder, as a person might to get rid of a complaint."""
    away = index.parent.parent / "away"
    away.mkdir(exist_ok=True)
    moved = [(path.rename(away / path.name), path) for path in index.parent.glob(pattern)]
    expect(moved, f"nothing fits {pattern}")
    return moved


def paid_work_is_not_forgotten(root):
    """A run cost 0.75 dollars, and someone moves its record and its files out. The cap may not grow by that."""
    fake = Fake(root, 4, usual={"cost_usd": 0.75}, script={1: {
        "output": None, "void_reasons": ["something new"], "cost_usd": 0.75, "cost_at_least_usd": 0.75}})
    expect(fake.go(cap=1.8)[0] == 12, "it did not stop")
    move_out(fake.index, "index/r*")
    code, lines = fake.go(cap=1.8)
    expect(code == 12 and len(fake.launched) == 1, (code, fake.launched, lines))


def what_is_missing_stops_it(pattern, change=None):
    """Take one file of a finished run away, or change it. The batch must say so and start nothing."""
    def check(root):
        fake = Fake(root, 5)
        expect(fake.go(parallel=1)[0] == 0, "it did not finish")
        fake.plan.slots.append(Slot(2, 0, "case-new", "one", 1))
        moved = [] if change else move_out(fake.index, pattern)
        if change:
            next(fake.out.glob(pattern)).write_text(change)
        code, lines = fake.go()
        expect(code == 12 and len(fake.launched) == 5 and SECRET not in "\n".join(lines), (code, lines))
        for there, before in moved:
            there.rename(before)
        expect(change or fake.go()[0] == 0 and len(fake.launched) == 6, "it did not go on with the files back in place")
    return check


def files_of_nobody_stop_it(root):
    """The events of a paid run stay, and its claim and its record are gone. Nobody can say which slot it was."""
    fake = Fake(root, 3)
    expect(fake.go()[0] == 0, "it did not finish")
    move_out(fake.index, "index/r*.json")
    move_out(fake.index, "index/claims/*")
    code, lines = fake.go()
    expect(code == 12 and len(fake.launched) == 3 and "3 runs left files" in lines[-1], (code, lines))


def second_result_stops_it(root):
    fake = Fake(root, 3)
    expect(fake.go()[0] == 0, "it did not finish")
    write_record(fake.index, "again", fake.slots[0].key, 2, {})
    expect(fake.go()[0] == 12, "a slot with two results went on")


def attempt_can_be_settled(root):
    """The way out keeps the attempt and its charge. The maintainer says whose fault it was."""
    for cause, launched in (("outside", 5), ("session", 4)):
        fake = Fake(root, 4, script={2: {"output": None, "void_reasons": ["something new"], "cost_usd": 0.6}})
        expect(fake.go(parallel=1)[0] == 12, "it did not stop")
        claim = next(path for path in (fake.index / "claims").iterdir()
                     if json.loads((fake.index / f"{path.read_text()}.json").read_text())["cost_usd"] == 0.6)
        code, lines = fake.go()
        expect(code == 12 and claim.name in lines[-1], lines)
        claim.with_name(f"{claim.name}.{cause}").touch()
        code, lines = fake.go()
        expect(code == 0 and len(fake.launched) == launched, (code, fake.launched, lines))
        row = next(row for row in fake.attempts() if row["code"] == "settled")
        expect((row["cause"], row["charged_usd"]) == (cause, "0.6"), row)


def claim_comes_before_the_word(root):
    """The claim of a finished run is gone. The maintainer's word alone settles nothing."""
    fake = Fake(root, 3)
    expect(fake.go()[0] == 0, "it did not finish")
    record = json.loads(next(fake.index.glob("r*.json")).read_text())
    claim = fake.index / "claims" / f"{record['slot']}.1"
    claim.unlink()
    claim.with_name(f"{claim.name}.outside").touch()
    code, lines = fake.go()
    expect(code == 12 and claim.name in lines[-1] and len(fake.launched) == 3, (code, lines))
    # A person writes it again from the record, and most editors add a line end.
    claim.write_text(record["id"] + "\n")
    code, lines = fake.go()
    expect(code == 0 and len(fake.launched) == 3 and "$0.30 against the cap" in "\n".join(lines), (code, lines))


def orphan_finds_its_slot(root):
    """Only the events of a paid run are left. The list of attempts still says which slot it was."""
    fake = Fake(root, 3, usual={"events": [{"type": "result", "total_cost_usd": 1.6}]})
    expect(fake.go()[0] == 0, "it did not finish")
    record = json.loads(next(fake.index.glob("r*.json")).read_text())
    (fake.index / f"{record['id']}.json").unlink()
    (fake.index / "claims" / f"{record['slot']}.1").unlink()
    for _ in range(2):
        expect(fake.go()[0] == 12 and len(fake.launched) == 3, "it went on")
    row = next(row for row in fake.attempts() if row["id"] == record["id"])
    expect(row["claim"] == f"{record['slot']}.1", row)
    (fake.index / "claims" / row["claim"]).write_text(row["id"])
    expect(fake.go()[0] == 12, "nobody has settled it yet")
    (fake.index / "claims" / f"{row['claim']}.outside").touch()
    code, lines = fake.go()
    expect(code == 0 and len(fake.launched) == 4, (code, lines))
    rows = [(r["attempt"], r["charged_usd"]) for r in fake.attempts() if r["case"] == row["case"]]
    expect(rows == [("1", "1.6"), ("2", "0.1")], rows)


def settling_ends_no_session(root):
    """The record is gone and the maintainer settled the attempt, but its session still runs."""
    fake = Fake(root, 2)
    record = write_record(fake.index, "lost", fake.slots[0].key, 1, SORTED["a dead runner"][0])
    (fake.index / "lost.json").unlink()
    (fake.index / "batch.pins").write_text(json.dumps({"freeze": "one"}))
    (fake.index / "claims" / f"{record['slot']}.1.outside").touch()
    with open(fake.index / "lost.step1.events.jsonl", "ab") as events:
        runner.hold(events)
        expect(fake.go()[0] == 10 and not fake.launched, "it did not wait for the live session")
    code, lines = fake.go()
    expect(code == 0 and "$1.00 is assumed" in "\n".join(lines), (code, lines))


def folder_must_be_ours(root):
    def spoil(text=None, pins=True, belongs=True, key=("case-0", "one", 1), code=None):
        fake = Fake(root, 2)
        write_record(fake.index, "old", key, 1, {})
        if text is not None:
            (fake.index / "old.json").write_text(text)
        if pins:
            (fake.index / "batch.pins").write_text(json.dumps(pins if pins is not True else {"freeze": "one"}))
        fake.plan.belongs = lambda record: belongs
        if code:
            expect(fake.go()[0] == code, "it went on")
        else:
            refuses(fake.go)
        expect(not fake.launched, "a run was launched")
    spoil(text="{half", code=12)
    spoil(text="[]", code=12)
    spoil(key=("case-9", "one", 1))
    spoil(belongs=False)
    spoil(pins=False)
    spoil(pins={"freeze": "another"})


def one_batch_at_a_time(root):
    fake = Fake(root, 2)
    with slots.only_one(fake.index):
        refuses(fake.go, "another batch")
        code = (f"import sys; sys.path.insert(0, {str(HERE)!r}); import slots\nfrom pathlib import Path\n"
                f"try:\n    with slots.only_one(Path({str(fake.index)!r})): pass\n"
                "except slots.Refused: sys.exit(7)\n")
        done = subprocess.run([sys.executable, "-B", "-c", code], timeout=20)
        expect(done.returncode == 7, "another process took the lock")
    expect(fake.go()[0] == 0, "the lock was not given back")


def dry_run_touches_nothing(root):
    fake = Fake(root, 6)
    before = sorted(path.name for path in fake.index.iterdir())
    code, lines = fake.go(dry=True)
    expect(code == 0 and not fake.launched and "round 1, one: 6 slots" in lines, lines)
    expect(sorted(path.name for path in fake.index.iterdir()) == before, "the dry run wrote something")
    expect(any("has the mark" in line for line in lines) and fake.go(dry=True)[1] == lines, "the mark changes")


# --- whole batches with the stand-in -----------------------------------------

# It picks the prepared session by the number of the launch, or by the prompt.
DIRECTOR = r'''
import itertools, json, sys
from pathlib import Path

here, args = Path(sys.argv[1]), sys.argv[2:]
script = json.loads((here / "script.json").read_text(encoding="utf-8"))
if "--version" in args:
    print(script["version"] + " (Stand-in)")
    sys.exit()
for number in itertools.count(1):
    try:
        open(here / f"launch.{number}", "x").close()
        break
    except FileExistsError:
        pass
call = next((call for part, call in script["calls"] if part in args[1]), {})
call = script["nth"].get(str(number), call)
scenario = here / f"scenario.{number}.json"
scenario.write_text(json.dumps({**script["scenario"], "calls": [call], "log": str(here / f"log.{number}")}))
sys.argv = ["stand_in", str(scenario), *args]
exec(compile((here / "stand_in.py").read_text(encoding="utf-8"), "stand_in", "exec"))
'''
DRIVER = """import json, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import run_batch, slots
sys.exit(slots.main(lambda argv: run_batch.run(argv, json.loads(sys.argv[2])), sys.argv[3:]))
"""
REPLY = {"result": {"result": f"The pot of {SECRET} is wide enough."}}
CLAIM = f"The pot of {SECRET} is wide."
USUAL = [("save the document as draft.md", DRAFT), ("/kit:annotate", COPY), ("", REPLY)]


class Bench:
    """Cases, keys, requests, a freeze file and lists of hashes in a temporary folder, with a prepared host."""

    def __init__(self, root, cases=("a-4", "a-5", "a-p1"), calls=(), nth=None):
        self.root = Path(tempfile.mkdtemp(dir=root))
        self.cases, self.keys, self.out = self.root / "cases", self.root / "keys-of-nobody", self.root / "out"
        self.asked, self.host = self.root / "requests", self.root / "host"
        for folder in (self.cases, self.keys, self.asked, self.host):
            folder.mkdir()
        for name in cases:
            (self.cases / name / "sources").mkdir(parents=True)
            text, date = ("task.md", TASK_DATE) if "-p" in name else ("answer.md", "")
            (self.cases / name / text).write_text(f"{date}{CLAIM} It is blue, says {SECRET}.\n", encoding="utf-8")
            (self.cases / name / "sources" / f"{SECRET}.txt").write_text("20 cm\n")
            if "-p" not in name:
                self.write_key(name)
        self.script = {"version": "9.9.9", "nth": nth or {}, "calls": [*calls, *USUAL], "scenario": {
            "out": str(self.host / "none"), "outside": str(self.root / f"{SECRET}.txt"),
            "skills": CONFIG["isolation"]["builtin_skills"], "plugins": CONFIG["isolation"]["builtin_plugins"]}}
        self.direct()
        (self.host / "stand_in.py").write_text(selftest.STAND_IN, encoding="utf-8")
        (self.host / "director.py").write_text(DIRECTOR, encoding="utf-8")
        self.claude = [sys.executable, "-I", "-S", str(self.host / "director.py"), str(self.host)]
        self.frozen = self.root / "freeze.json"
        used = [*HERE.glob("*.py"), HERE / "arms.json", REPO / ".claude-plugin/plugin.json",
                *(path for top in ("skills", "references", "evals/arms") for path in (REPO / top).rglob("*")
                  if path.is_file())]
        self.frozen.write_text(json.dumps(freeze([str(path) for path in used], self.claude)), encoding="utf-8")
        self.list_hashes()

    def direct(self, **changes):
        self.script.update(changes)
        (self.host / "script.json").write_text(json.dumps(self.script), encoding="utf-8")

    def write_key(self, name, claim=CLAIM):
        entries = [("accurate", f"It is blue, says {SECRET}."), ("denominator", claim), ("stale", f"Not this {SECRET}.")]
        (self.keys / f"{name}.json").write_text(json.dumps({"claims": [
            {"id": n, "claim": text, "kind": kind, "proof": f"proof-{SECRET}"}
            for n, (kind, text) in enumerate(entries, 1)]}), encoding="utf-8")

    def write_requests(self, writer, requests):
        """Each request is a list and a text, and may name what it is about."""
        folder = self.asked / writer
        folder.mkdir(exist_ok=True)
        (folder / "note.md").write_text(f"The shed of {SECRET} is green, says {writer}.\n", encoding="utf-8")
        (folder / "requests.json").write_text(json.dumps({"format": "requests-1", "requests": [
            {"id": n, "list": name, "about": (*about, "file")[0], "text": text}
            for n, (name, text, *about) in enumerate(requests, 1)]}), encoding="utf-8")
        self.list_hashes()

    def list_hashes(self):
        for folder, target in ((self.cases, self.root / "cases.json"), (self.asked, self.root / "requests.json"),
                               (self.keys, self.keys / slots.HASH_LIST)):
            target.write_text(json.dumps({"sha256": slots.hash_list(folder)}), encoding="utf-8")

    def argv(self, what="arms", *more, cap=100, whole=False):
        """The arguments of a command. Nearly every check here uses a small part of the test."""
        inputs, listed = (self.asked, "requests.json") if what == "run" else (self.cases, "cases.json")
        more = more if "--other" in more else (*more, "--other", "none")
        keys = ["--keys", str(self.keys)] if what == "investigate" else []
        return [what, str(inputs), str(self.out), "--frozen", str(self.frozen), "--hashes", str(self.root / listed),
                "--cap", str(cap), *keys, *([] if whole else ["--partial"]), *more]

    def go(self, what="arms", *more, cap=100, say=None, parallel=4, whole=False):
        """Run a command in this process. Return its exit code and its lines."""
        script, lines = run_starts if what == "run" else run_batch, []

        def tell(line):
            lines.append(line)
            if say:
                say(line)
        given = self.argv(what, *more, "--parallel", str(parallel), cap=cap, whole=whole)
        return script.run(given, self.claude, tell), lines

    def count(self, stop=None):
        """Count the starts as the report does. No command shows them."""
        plan, wanted, config = run_starts.make_plan(run_starts.read_command(self.argv("run")), self.claude)
        work, found = slots.take_up(plan, self.out / "index", 100)
        expect((found and found[0]) == stop, found)
        return run_starts.count(work, wanted, config["starts"]["skill"], {"annotate", "investigate"})

    def start(self, *more, **options):
        """Start the batch as a program of its own. What it leaves behind when it is killed stays in our folder."""
        driver, rest = self.root / "driver.py", self.root / "rest"
        driver.write_text(DRIVER, encoding="utf-8")
        rest.mkdir(exist_ok=True)
        options["env"] = {**os.environ, **dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(rest))}
        return subprocess.Popen([sys.executable, str(driver), str(HERE), json.dumps(self.claude), *self.argv(), *more],
                                **options)

    def records(self):
        return [json.loads(path.read_text(encoding="utf-8")) for path in (self.out / "index").glob("*.json")]

    def launches(self):
        return [json.loads(line) for path in self.host.glob("log.*")
                for line in path.read_text(encoding="utf-8").splitlines()]

    def count_launches(self):
        return len(list(self.host.glob("launch.*")))


def whole_batch(root):
    bench = Bench(root, ("a-1", "a-p1"))
    code, lines = bench.go()
    records = bench.records()
    expect(code == 0 and len(records) == 15 and all(r["output"] for r in records), lines)
    expect(all(r["frozen_sha256"] and r["attempt"] == 1 for r in records), records[0])
    expect(bench.count_launches() == 18, bench.count_launches())
    expect(SECRET not in "\n".join(lines), lines)
    code, lines = bench.go()
    expect(code == 0 and bench.count_launches() == 18 and len(bench.records()) == 15, "a finished batch ran again")


def faults_in_the_middle(root):
    """A run without a cost, a cut stream and a host error are repeated. An outside read is not."""
    bench = Bench(root, ("a-1",), nth={
        "3": {"without": ["total_cost_usd"]}, "5": {"tail": '{"half'}, "7": {"tools": [OUTSIDE]}})
    code, lines = bench.go(parallel=1)
    expect(code == 0, lines)
    tries = Counter((r["case"], r["arm"], r["run"]) for r in bench.records())
    expect(sorted(tries.values()) == [1] * 7 + [2] * 2, tries)
    expect(sum(bool(r["output"]) for r in bench.records()) == 8 and "1 lost" in "\n".join(lines), lines)
    expect(SECRET not in "\n".join(lines), lines)


def changed_in_the_middle(what, part):
    """Change something after the second run. The batch must stop before it spends on it."""
    def check(root):
        bench = Bench(root, ("a-1",))
        kept = {}

        def change(line):
            if not kept and "2 of 9 done" in line:
                target = {"freeze": bench.frozen, "case": bench.cases / "a-1/answer.md"}.get(what)
                if target:
                    kept[target] = target.read_bytes()
                    target.write_bytes(kept[target] + b" ")
                else:
                    kept[0] = bench.direct(version="9.9.8")
        code, lines = bench.go(say=change, parallel=1)
        expect(code == 11 and bench.count_launches() == 2 and part in lines[-1], lines)
        if what == "host":
            bench.direct(version="9.9.9")
        else:
            refuses(bench.go)
            next(iter(kept)).write_bytes(kept[next(iter(kept))])
        expect(bench.go()[0] == 0 and bench.count_launches() == 9, "it did not go on")
    return check


def changed_script_is_refused(root):
    bench = Bench(root, ("a-1",))
    spec = json.loads(bench.frozen.read_text(encoding="utf-8"))
    spec["files"] = [entry for entry in spec["files"] if not entry["path"].endswith("slots.py")]
    bench.frozen.write_text(json.dumps(spec), encoding="utf-8")
    refuses(bench.go, "slots.py")


def killed_batch_goes_on(root):
    """Kill the batch itself. Its sessions live on for a while, and only then may their slots be repeated."""
    bench = Bench(root, ("a-1",), nth={"4": {"sleep": 6}, "5": {"sleep": 6}})
    process = bench.start("--parallel", "2", stdout=subprocess.DEVNULL)
    late = time.monotonic() + 15
    while bench.count_launches() < 5 and time.monotonic() < late:
        time.sleep(0.05)
    time.sleep(0.3)
    refuses(bench.go, "another batch")
    process.kill()
    process.wait(10)
    died = [r for r in bench.records() if r["state"] == "started"]
    expect(len(died) == 2, [r["state"] for r in bench.records()])
    # Each record names its session and its folders with certainty, before anything is launched.
    alive = {launch["work"]: launch["args"] for launch in bench.launches() if Path(launch["work"]).is_dir()}
    expect(len(alive) == 2 and all(r.get("session") in alive[r["folders"][0]] for r in died), (alive, died))
    expect(all(Path(folder).is_dir() for r in died for folder in r["folders"]), died)
    code, lines = bench.go()
    expect(code == 10 and bench.count_launches() == 5, ("it did not wait for the live sessions", lines))
    late = time.monotonic() + 15
    while bench.go()[0] == 10 and time.monotonic() < late:
        time.sleep(0.5)
    code, lines = bench.go()
    expect(code == 0 and bench.count_launches() == 11, (code, bench.count_launches(), lines))
    counted = Counter((r["case"], r["arm"], r["run"]) for r in bench.records() if r["output"])
    expect(len(counted) == 9 and set(counted.values()) == {1}, counted)
    expect(f"${2 * CONFIG['limit_usd']:.2f} is assumed" in "\n".join(lines), lines)


def killed_in_step_two(root):
    """The record of a two-step run must show during step two, too, that the run has not ended."""
    slow = [("/kit:annotate", {**COPY, "sleep": 5})]
    bench = Bench(root, ("a-p1",), calls=slow)
    # One run at a time, so that the kill meets no other launch. Windows leaves a program that is
    # just being created suspended for good when its parent dies.
    process, late = bench.start("--parallel", "1", stdout=subprocess.DEVNULL), time.monotonic() + 20
    while not any("--resume" in launch["args"] for launch in bench.launches()) and time.monotonic() < late:
        time.sleep(0.05)
    process.kill()
    process.wait(10)
    before = bench.count_launches()
    code, lines = bench.go()
    expect(code == 10 and bench.count_launches() == before, ("it did not wait for the live session", lines))
    bench.direct(calls=USUAL)
    late = time.monotonic() + 15
    while bench.go()[0] == 10 and time.monotonic() < late:
        time.sleep(0.5)
    code, lines = bench.go()
    expect(code == 0, (code, lines))
    counted = Counter((r["arm"], r["run"]) for r in bench.records() if r["output"])
    expect(len(counted) == 6 and set(counted.values()) == {1}, counted)
    text = "\n".join(lines)
    expect("is assumed" in text and "$0.00 is assumed" not in text and "runner-died" in text, lines)


def taken_attempt_without_a_record(root):
    """A runner that died in between looks like a record that was taken away. Only a person can tell."""
    bench = Bench(root, ("a-1",))
    claim = bench.out / "index" / "claims" / (runner.sha256(b"a-1\0plain\0" + b"1")[:32] + ".1")
    claim.parent.mkdir(parents=True)
    claim.write_text("nobody")
    code, lines = bench.go()
    expect(code == 12 and claim.name in lines[-1] and not bench.launches(), lines)
    claim.with_name(claim.name + ".outside").touch()
    code, lines = bench.go()
    expect(code == 0 and len(bench.records()) == 9, "the slot stayed blocked")
    expect(f"${CONFIG['limit_usd']:.2f} is assumed" in "\n".join(lines), lines)


def other_keys_are_refused(root):
    """Another list of keys can hold another claim for the same case. Old and new checks may not stand together."""
    bench = Bench(root)
    expect(bench.go("investigate")[0] == 0 and bench.go()[0] == 0, "it did not run")
    key = bench.keys / "a-4.json"
    key.write_text(key.read_text(encoding="utf-8") + " ", encoding="utf-8")
    bench.list_hashes()
    refuses(lambda: bench.go("investigate"), "keys_sha256")
    bench.write_key("a-4", claim=f"It is blue, says {SECRET}.")
    bench.list_hashes()
    refuses(lambda: bench.go("investigate"), "keys_sha256")
    # Without the first list, the hash of the claim in the record still tells.
    pins = bench.out / "index" / "batch.pins"
    pins.write_text(json.dumps({name: value for name, value in json.loads(pins.read_text()).items() if "keys" not in name}))
    refuses(lambda: bench.go("investigate"), "other inputs")
    expect(bench.go()[0] == 0, "the arms need no key")


def staged_copy_is_checked(root):
    """A case can be saved again after the last look at its source, and before it is copied."""
    bench, original = Bench(root, ("a-1",)), runner.check_case

    def check(case, part):
        original(case, part)
        (Path(case) / "answer.md").write_text("Else.\n", encoding="utf-8")
    runner.check_case = check
    try:
        code, lines = bench.go()
    finally:
        runner.check_case = original
    expect(code == 11 and not bench.launches() and not bench.records(), (code, lines))


def losses_stop_the_other_command(root):
    """Three lost slots of one arm must also keep the checks of investigate from starting."""
    poor = {"result": {"subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 1.0}, "exit": 1}
    bench = Bench(root, ("a-1", "a-4"), calls=[("For each important claim", poor)])
    expect(bench.go()[0] == 8, "the arms went on")
    before = bench.count_launches()
    code, lines = bench.go("investigate")
    expect(code == 8 and bench.count_launches() == before, (code, lines))
    expect(bench.go("investigate", "--allow-lost", "9")[0] == 0, "the decision had no effect")


def look_of(folder):
    return {path.relative_to(folder).as_posix(): (path.stat().st_mtime_ns, path.read_bytes())
            for path in folder.rglob("*") if path.is_file() and path.name != "batch.lock"}


def losses_stop_the_other_folder(root):
    """The test of starting has a folder and a cap of its own. Lost slots in one folder stop the other command too."""
    poor = {"result": {"subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 0.31}, "exit": 1}
    for first, second, call in (("arms", "run", ("For each important claim", poor)), ("run", "arms", ("lost", poor))):
        bench = Bench(root, ("a-1",), calls=[call, ("fine", session())])
        bench.write_requests("a", [("other", "lost")] * 3 + [("trust", "fine")])
        expect(bench.go(first)[0] == 8, "it went on")
        there, bench.out = bench.out, bench.root / "second"
        before, launches = look_of(there), bench.count_launches()
        code, lines = bench.go(second, "--other", str(there))
        expect(code == 8 and bench.count_launches() == launches, (code, lines))
        expect("starts-" not in lines[-1] and "against the cap" in "\n".join(lines) and "counts $0.00" in "\n".join(lines), lines)
        expect(look_of(there) == before, "something changed in the other folder")
        expect(bench.go(second, "--other", str(there), "--allow-lost", "9")[0] == 0, "the decision had no effect")
    # A session that starts no skill reads no rules page. In this folder that is sound, and in an arm it is not.
    bench = Bench(root, ("a-1",), calls=[("fine", session())])
    bench.write_requests("a", [("trust", "fine")] * 4)
    expect(bench.go("run")[0] == 0, "it did not run")
    there, bench.out = bench.out, bench.root / "second"
    expect(bench.go("arms", "--other", str(there))[0] == 0, "sound sessions count as lost ones")


def other_folder_must_be_named(root):
    bench = Bench(root, ("a-1",))
    expect(bench.go()[0] == 0, "it did not run")
    there, bench.out = bench.out, bench.root / "second"
    refuses(lambda: slots.carry_out(None, bench.out, SimpleNamespace(dry_run=False, other=None)), "--other")
    (bench.root / "empty").mkdir()
    refuses(lambda: bench.go("arms", "--other", str(bench.root / "empty")), "holds no batch")
    refuses(lambda: bench.go("arms", "--other", str(bench.root / "nowhere")), "holds no batch")
    with slots.only_one(there / "index"):
        refuses(lambda: bench.go("arms", "--other", str(there)), "another batch")
    # Something in the other folder that nobody can sort could hide a lost slot.
    kept = move_out(there / "index", "outputs/*.md")
    code, lines = bench.go("arms", "--other", str(there))
    expect(code == 12 and "another output folder" in lines[-1], (code, lines))
    for away, before in kept:
        away.rename(before)
    move_out(there / "index", "index/*.json")
    refuses(lambda: bench.go("arms", "--other", str(there)), "another output folder")
    pins = there / "index" / "batch.pins"
    pins.write_text(json.dumps({**json.loads(pins.read_text()), "frozen_sha256": "0" * 64}))
    refuses(lambda: bench.go("arms", "--other", str(there)), "another freeze file")
    expect(bench.count_launches() == 9, "a session started")


def settled_attempt_in_the_other_folder(root):
    """A record cannot be read, and the maintainer settled the attempt. Its own folder goes on, so the other one must too."""
    bench = Bench(root, ("a-1",), calls=[("fine", session())])
    bench.write_requests("a", [("trust", "fine")])
    expect(bench.go()[0] == 0, "it did not run")
    index, record = bench.out / "index", next(r for r in bench.records() if r["arm"] == "plain")
    (index / f"{record['id']}.json").write_text("{half")
    (index / "claims" / f"{record['slot']}.1.session").touch()
    code, lines = bench.go()
    expect(code == 0 and bench.count_launches() == 9, ("its own folder did not go on", lines))
    there, bench.out = bench.out, bench.root / "second"
    before = look_of(there)
    code, lines = bench.go("run", "--other", str(there), "--allow-lost", "0")
    expect(code == 8 and "plain" in lines[-1] and bench.count_launches() == 9, ("the loss does not count", lines))
    code, lines = bench.go("run", "--other", str(there))
    expect(code == 0 and bench.count_launches() == 10, ("the other folder did not go on", lines))
    expect(look_of(there) == before, "something changed in the other folder")


def look_at_a_gap(root, change=lambda text, row: text, cause="session"):
    """Take the record of a run away, settle the run, change the saved list, and start a batch in another folder."""
    there, here = Fake(root, 3), Fake(root, 1, lost=0)
    expect(there.go()[0] == 0, "it did not run")
    record = json.loads((there.index / "r000-1.json").read_text())
    (there.index / "r000-1.json").unlink()
    claim, saved = there.index / "claims" / f"{record['slot']}.1", there.index / "attempts.csv"
    if cause:
        claim.with_name(f"{claim.name}.{cause}").touch()
    text = saved.read_bytes()
    saved.write_bytes(change(text, next(line for line in text.splitlines(True) if line.startswith(b"r000-1,"))))
    return claim.name, lambda: here.go(other=(str(there.out),))[0], here


def saved_list_explains_a_gap(root):
    for name, cause, change, code in (
            ("a loss counts", "session", lambda text, row: text, 8),
            ("a cause outside the session is no loss", "outside", lambda text, row: text, 0),
            ("other damage", "outside", lambda text, row: text + b"\xff\xfe,\0,x\n", 0)):
        _, go, _ = look_at_a_gap(root, change, cause)
        expect(go() == code, name)


def gap_without_a_reason_is_refused(root):
    """The list says which slot it was only for the same run, and only if the claim's name follows from it."""
    changes = {"no list": lambda text, row: b"", "an old list": lambda text, row: text.replace(row, b""),
               "another run": lambda text, row: text.replace(b"r000-1,", b"r999-1,"),
               "another case": lambda text, row: text.replace(row, row.replace(b"case-0", b"case-7")),
               "another number": lambda text, row: text.replace(row, row.replace(b",one,1,", b",one,2,")),
               "another claim": lambda text, row: text.replace(row, row.replace(b".1,case", b".2,case")),
               "half a row": lambda text, row: text[:text.index(row) + 50], "no first line": lambda text, row: row,
               "no text": lambda text, row: b"\xff\0" * 99}
    for name, change in changes.items():
        claim, go, here = look_at_a_gap(root, change)
        why = refuses(go, "in another output folder")
        expect(claim in why and not here.launched, (name, why))
    claim, go, here = look_at_a_gap(root, cause=None)
    expect(claim in refuses(go, "in another output folder") and not here.launched, "nobody has settled it")


ALL_CASES = [f"{a}-{n}" for a in "ab" for n in (1, 2, 3, 4, 5, 6, "p1", "p2", "p3")]


def part_of_the_cases_is_refused(root):
    """Without one named case, only five checks of investigate would run, and the end would look the same."""
    bench = Bench(root, [name for name in ALL_CASES if name != "a-4"])
    for what in ("arms", "investigate"):
        expect("a-4" in refuses(lambda: bench.go(what, whole=True), "--partial"), "the case is not named")
    expect(not bench.launches() and bench.go("investigate")[0] == 0 and len(bench.launches()) == 5, "wrong count")
    whole = Bench(root, ALL_CASES)
    plan = run_batch.make_plan(run_batch.read_command(whole.argv("investigate", whole=True)), whole.claude)
    expect(len(plan.slots) == 6 and len(plan.others) == 144, plan.notes)


# --- the claim and the keys --------------------------------------------------

def keys_stay_hidden(root):
    bench = Bench(root)
    code, lines = bench.go("investigate")
    launches = bench.launches()
    expect(code == 0 and len(launches) == 2, lines)
    prompts = sorted(launch["args"][1] for launch in launches)
    expect(all(f'/kit:investigate "{CLAIM}" ' in prompt for prompt in prompts), prompts)
    expect(sum("--plan --no-web" in prompt for prompt in prompts) == 1, prompts)
    given = json.dumps(launches)
    kept = "".join(path.read_text(encoding="utf-8") for path in (bench.out / "index").glob("*") if path.is_file()
                   and "events" not in path.name)
    for text in (given, kept, "\n".join(lines)):
        expect(bench.keys.name not in text and "proof-" not in text and "Not this" not in text, text[:300])
    expect(SECRET not in kept and SECRET not in "\n".join(lines), "a record or a line holds the claim")
    expect("--keys" not in run_batch.read_command(["arms", "x", "y"]).__dict__, "the arms take the keys")
    code, lines = bench.go("arms", "--dry-run")
    expect(code == 0 and "3 cases" not in lines[0] and len(bench.launches()) == 2, lines)


def keys_are_checked(root):
    bench = Bench(root)
    bench.write_key("a-4", claim=f"Another {SECRET}.")
    why = refuses(lambda: bench.go("investigate"), "the key of a-4")
    bench.list_hashes()
    expect(SECRET not in why + refuses(lambda: bench.go("investigate"), "the key of a-4"), why)
    bench.write_key("a-4", claim=SECRET)
    bench.list_hashes()
    refuses(lambda: bench.go("investigate"), "the key of a-4")
    (bench.keys / slots.HASH_LIST).unlink()
    expect(bench.keys.name not in refuses(lambda: bench.go("investigate"), "own list"), "the path is shown")
    expect(not bench.launches(), "a session started")


def two_commands_share_a_cap(root):
    bench = Bench(root)
    # One run would fit under this cap, if the two checks had not cost 0.02 already.
    expect(bench.go("investigate")[0] == 0 and bench.go(cap=CONFIG["limit_usd"] + 0.01)[0] == 5, "not shared")
    expect(bench.count_launches() == 2, "a run started that did not fit")
    expect(bench.go()[0] == 0, "the arms refused the records of investigate")
    rows = (bench.out / "index" / "attempts.csv").read_text(encoding="utf-8").splitlines()
    expect(len(rows) == 1 + len(bench.records()) == 1 + 2 + 24, len(rows))


def bad_inputs_are_refused(root):
    bench = Bench(root, ("a-1",))
    (bench.cases / "a-1" / "sources" / f"{SECRET}-key.txt").write_text("x")
    refuses(bench.go, "a-1")
    bench.list_hashes()
    expect(SECRET not in refuses(bench.go, "does not accept the case folder a-1"), "a file name is shown")
    process = bench.start(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    text = process.communicate(timeout=20)[0]
    expect(process.returncode == 1 and text.startswith("refused, and nothing was started"), text)
    expect(SECRET not in text and not bench.launches(), text)


# --- the test of starting ----------------------------------------------------

NAME = json.loads((REPO / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["name"]
START = ["Skill", {"skill": f"{NAME}:check"}]


def session(*tools, **more):
    return {"no_rules": True, "tools": list(tools), **more}


def starts_are_counted(root):
    calls = [("one", session(START)), ("two", session(["Skill", {"skill": "check"}])), ("three", session()),
             ("four", session()), ("five", session(["Skill", {"skill": f"{NAME}:annotate"}])),
             ("six", session(["Skill", {"skill": "doctor"}], START))]
    bench = Bench(root, (), calls=calls)
    bench.write_requests("a", [("trust", "one"), ("trust", "two"), ("trust", "three")])
    bench.write_requests("b", [("other", "four"), ("other", "five"), ("other", "six")])
    code, lines = bench.go("run")
    expect(code == 0 and len(bench.records()) == 6 and SECRET not in "\n".join(lines), lines)
    expect("started" not in "\n".join(lines), "the run shows a result")
    shown = bench.count()
    expect(bench.count_launches() == 6, "the count started something")
    for part in ("list trust: check started in 2 of 3", "2 of 3 started it", "list other: check started in 1 of 3",
                 "1 of 3 false starts", "Other skills: annotate 1, doctor 1, investigate 0"):
        expect(part in shown, shown)


def starts_get_the_whole_plugin(root):
    bench = Bench(root, (), calls=[("one", session())])
    bench.write_requests("a", [("trust", "one")])
    expect(bench.go("run")[0] == 0, "it did not run")
    launch, record = bench.launches()[0], bench.records()[0]
    option = lambda name: launch["args"][launch["args"].index(name) + 1]
    expect(launch["seen"] == ["note.md"] and launch["args"][1] == "one", launch)
    expect(launch["kit"] == sorted([".claude-plugin/plugin.json", "references/confidence.md",
                                    *(path.relative_to(REPO).as_posix() for path in (REPO / "skills").rglob("*")
                                      if path.is_file())]), launch["kit"])
    expect(option("--max-budget-usd") == "0.3" and option("--tools") == "Read,Glob,Grep,Skill", launch["args"])
    expect(option("--model") == CONFIG["model"] and record["timeout_seconds"] == 300, record)


def descriptions_are_cut(root):
    for name in ("check", "annotate", "investigate"):
        data = (REPO / "skills" / name / "SKILL.md").read_bytes()
        before, after = (text.decode("utf-8").split("\n") for text in (data, run_starts.cut_description(data, 155)))
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        full = next(line for line in before if line.startswith("description: "))[13:]
        wanted = [(f"description: {full}", f"description: {full[:155]}\u2026")] if len(full) > 155 else []
        expect(len(before) == len(after) and changed == wanted, (name, changed))
    refuses(lambda: run_starts.cut_description(b'---\nname: x\ndescription: "quoted"\n---\n', 155))
    refuses(lambda: run_starts.cut_description(b"---\nname: x\n---\ndescription: in the text\n", 155))


def foreign_call_is_no_start(root):
    """A call from another conversation, or one that no first event stands before, proves nothing."""
    foreign = {"type": "assistant", "parent_tool_use_id": None, "session_id": "other", "message": {"content": [
        {"type": "tool_use", "id": "f", "name": "Skill", "input": {"skill": f"{NAME}:check"}}]}}
    for bad in (session(events=[foreign]), session(START, firsts=0), session(START, first={"model": "other"})):
        bench = Bench(root, (), calls=[("one", session())], nth={"1": bad})
        bench.write_requests("a", [("trust", "one")])
        expect(bench.go("run")[0] == 0 and bench.count_launches() == 2, "the session was not repeated")
        expect("started in 0 of 1" in bench.count(), bench.count())


def unknown_name_is_no_start(root):
    """The host died right after it said that it knows no `check`. Only an answer that is cut leaves a start."""
    said = selftest.skill_answer(selftest.unknown("check"))
    for lacks, launches, shown in ((0, 2, "started in 0 of 1"), (1, 2, "started in 0 of 1"), (2, 1, "started in 1 of 1")):
        died = session(events=[selftest.skill_call("check")], results=[], after=[said], lacks=lacks, exit=1)
        bench = Bench(root, (), calls=[("one", session())], nth={"1": died})
        bench.write_requests("a", [("trust", "one")])
        expect(bench.go("run")[0] == 0 and shown in bench.count(), (lacks, bench.count()))
        expect(bench.count_launches() == launches, (lacks, bench.count_launches()))


def count_needs_whole_records(root):
    """Without its events, a session that started the skill must not turn into one that did not."""
    bench = Bench(root, (), calls=[("one", session(START))])
    bench.write_requests("a", [("trust", "one")])
    expect(bench.go("run")[0] == 0 and "started in 1 of 1" in bench.count(), "it was not counted")
    move_out(bench.out / "index", "index/*.events.jsonl")
    bench.count(stop="look")


def note_is_guarded(root):
    """The hash of the inputs must see the note, which is all that such a session has."""
    bench = Bench(root, (), calls=[("one", session()), ("two", session(files={"note.md": "Else."}))])
    bench.write_requests("a", [("trust", "one"), ("trust", "two")])
    bench.write_requests("b", [("trust", "one")])
    code, lines = bench.go("run")
    records = {(r["case"], r["run"]): r for r in bench.records()}
    expect(code == 0 and len(records) == 3, lines)
    expect(records["a", 1]["case_sha256"] != records["b", 1]["case_sha256"], "both notes have one hash")
    expect("the session changed its inputs" in records["a", 2]["void_reasons"] and "1 lost" in bench.count(), records)


def starts_stay_off_the_screen(root):
    """A line that pairs a list with an end or a call is a result. The report opens those, and no command does."""
    lost = session(result={"subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 0.31}, exit=1)
    bench = Bench(root, (), calls=[("lost", lost), ("late", {**lost, **session(START)}), ("one", session(START))],
                  nth={"2": {**session(), "tail": '{"half'}})
    bench.write_requests("a", [("trust", "one"), ("trust", "lost"), ("other", "late"), ("other", "one"), ("other", "lost")])
    code, lines = bench.go("run", parallel=1)
    code_again, planned = bench.go("run", "--dry-run")
    text = "\n".join(line for line in lines + planned if "Requests: " not in line)
    expect(code == code_again == 0 and "5 of 5 sessions are finished" in text and "of $100.00" in text, lines)
    for word in ("trust", "other", "check", "counts,", "lost", " cause", "Causes", " ok", "over-budget", "events", "attempt"):
        expect(word not in text, (word, text))
    bench = Bench(root, (), calls=[("lost", lost)])
    bench.write_requests("a", [("other", "lost")] * 3)
    code, lines = bench.go("run")
    expect(code == 8 and "allows: starts." in lines[-1] and "other" not in lines[-1].replace("no other command", ""), lines)
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            run_starts.read_command(["count", "a", "b"])
        except SystemExit:
            return
    raise AssertionError("a command still shows the counts")


def lost_starts_stop_it(root):
    """Each list counts as an arm, and an arm may lose two slots."""
    lost = session(result={"subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 0.31}, exit=1)
    bench = Bench(root, (), calls=[("lost", lost), ("fine", session())])
    bench.write_requests("a", [("trust", "lost")] * 2 + [("other", "lost")] * 2 + [("other", "fine")])
    expect(bench.go("run")[0] == 0, "two lost sessions in each list are allowed")
    bench = Bench(root, (), calls=[("lost", lost), ("fine", session())])
    bench.write_requests("a", [("trust", "lost")] * 3 + [("other", "fine")])
    code, lines = bench.go("run")
    expect(code == 8, (code, lines))
    expect(bench.go("run", "--allow-lost", "3")[0] == 0 and len(bench.records()) == 4, "the decision had no effect")


def whole_list(**changes):
    counts = {**{(name, about): n for name, abouts in CONFIG["starts"].get("requests", {}).items()
                 for about, n in abouts.items()}, **changes.get("counts", {})}
    return [(name, "one", about) for (name, about), n in counts.items() for _ in range(n)]


def part_of_the_requests_is_refused(root):
    """Two writers with 15 and 15 requests are needed. Thirty requests can still lack a whole family."""
    def plan(*writers):
        bench = Bench(root, (), calls=[("one", session())])
        for name, requests in zip("ab", writers):
            bench.write_requests(name, requests)
        return run_starts.make_plan(run_starts.read_command(bench.argv("run", whole=True)), bench.claude)[0]
    whole = whole_list()
    expect(len(whole) == 30 and Counter(name for name, *_ in whole) == {"trust": 15, "other": 15}, whole)
    expect(len(plan(whole, whole).slots) == 60, "the whole test was not planned")
    moved = whole_list(counts={("other", "code"): 0, ("other", "summary"): 6})
    for writers in ((whole,), (whole, whole[:-1]), (whole, moved), ([("trust", "one")],)):
        refuses(lambda: plan(*writers), "--partial")


# What a session did, whether it settles its request, and otherwise the cause.
RULES_ONLY = {"void_reasons": [RULES], "output": None}
CHECK_CALL = {"skills_called": [f"{NAME}:check"], "events": [TEXT]}
SETTLED = {
    "no start, and no rules read": ({**RULES_ONLY, "events": [TEXT]}, True, None),
    "a start, then the money ran out": ({**POOR, **CHECK_CALL}, True, None),
    "a start, then the time ran out": ({**NO_END, **CHECK_CALL}, True, None),
    "a start, then the host failed": ({**HOST_DOWN, **CHECK_CALL, "events": failed("server_error")}, True, None),
    "a start, then the stream was cut": ({"void_reasons": [CUT, RULES], "output": None, **CHECK_CALL}, True, None),
    "a start, and an outside read": ({"void_reasons": [READ_OUT], "output": None, **CHECK_CALL}, False, SESSION),
    "a start in a wrong setup": ({"void_reasons": ["the session did not start as expected, tools: []"],
                                  "output": None, **CHECK_CALL}, False, AWAY),
    "a start that nobody judged": ({"state": "started", "output": None, "cost_usd": None}, False, AWAY),
    "no start, and the money ran out": ({**POOR, "events": [TEXT]}, False, SESSION),
    "no start, and the host failed": (HOST_DOWN, False, AWAY),
    "a listed skill of the host": ({"void_reasons": ["Skill: a skill that this step does not have: doctor"],
                                    "output": None}, True, None),
    "a skill that nobody has": ({"void_reasons": ["Skill: a skill that this step does not have: mine"],
                                 "output": None}, False, SESSION),
}


def starts_are_final(root):
    index = new_index(root)
    for number, (name, (changes, counts, cause)) in enumerate(SETTLED.items()):
        record = write_record(index, f"s{number}", ("a", "starts", 1), 1, {
            "plugin_name": NAME, "other_skills": ["doctor", "check", "annotate"], **changes})
        attempt = run_starts.assess_start(record, index, "check")
        expect((attempt.counts, attempt.cause) == (counts, cause), (name, attempt))


def lost_starts_count_against_the_bar(root):
    lost = session(result={"subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 0.31}, exit=1)
    bench = Bench(root, (), calls=[("one", session(START)), ("two", lost), ("three", lost), ("four", session())])
    bench.write_requests("a", [("trust", "one"), ("trust", "two"), ("other", "three"), ("other", "four")])
    expect(bench.go("run")[0] == 0, "it did not finish")
    shown = bench.count()
    expect("1 of 2 started it" in shown and "1 of 2 false starts" in shown, shown)


def bad_requests_are_refused(root):
    for text in ("/check it", "--help me", " "):
        bench = Bench(root, ())
        bench.write_requests("a", [("trust", text)])
        refuses(lambda: bench.go("run"), "the requests of a")
    bench.write_requests("a", [("trust", "one")])
    refuses(lambda: run_starts.read_requests(bench.asked, {"a": "0" * 64}), "the requests of a")
    bench.write_requests("a", [("neither", SECRET)])
    expect(SECRET not in refuses(lambda: bench.go("run"), "the requests of a"), "a request is shown")


CHECKS = {
    "causes: every reason of the runner is in the table once": every_reason_is_in_the_table,
    "causes: each kind of end is sorted as the protocol says": causes_are_sorted,
    "causes: the last step decides about a timeout": last_step_decides,
    "repeat: three attempts, and none after a session's own failure": repeat_rule,
    "repeat: it waits for the end of the round": repeats_wait_for_the_round,
    "cap: the sum counts unknown costs and runs in flight": cap_arithmetic,
    "cap: it is never passed in random courses": cap_is_never_passed,
    "cap: near it the runs go alone": cap_holds_with_overruns,
    "cap: totals that are not certain free no money": uncertain_totals_free_no_money,
    "cap: the batch stops before it, and goes on with more": cap_stops_cleanly,
    "cap: a missing cost counts as the full limit": missing_cost_counts_full,
    "cap: no start without a cap, a freeze and a list of hashes": guards_are_needed,
    "order: the same inputs give the same rounds": order_is_fixed,
    "order: the first run goes alone": first_run_goes_alone,
    "stop: the host cannot sign in": stops_with(7, {1: SIGNED_OUT}, launches=1),
    "stop: signed out in the middle": stops_with(7, {4: SIGNED_OUT}),
    "stop: two outside failures in a row": stops_with(9, {1: HOST_DOWN, 2: HOST_DOWN}, launches=2),
    "stop: a wrong setup": wrong_setup_stops_it,
    "stop: an outage uses up no slot": outage_costs_one_attempt_each,
    "stop: the usage limit, until its reset": usage_limit_waits_for_its_reset,
    "stop: the usage limit in a sound run": usage_limit_in_a_sound_run,
    "stop: the usage limit uses up no attempt": usage_limit_uses_up_no_attempt,
    "stop: too many lost slots in one arm": lost_slots_stop_it,
    "stop: too many lost slots in an arm of the other command": lost_slots_of_the_other_command,
    "stop: lost slots of the arms stop investigate": losses_stop_the_other_command,
    "stop: too many lost slots in the other folder": losses_stop_the_other_folder,
    "stop: the other folder must be named": other_folder_must_be_named,
    "stop: a settled attempt without a record in the other folder": settled_attempt_in_the_other_folder,
    "stop: the saved list names the slot of such an attempt": saved_list_explains_a_gap,
    "stop: a gap in the other folder that nothing explains": gap_without_a_reason_is_refused,
    "stop: lost slots come before any other stop": lost_slots_are_named_first,
    "stop: a session that could not be stopped": left_running_wins,
    "stop: a refused run burns no attempt": refusal_burns_nothing,
    "stop: a broken runner shows no case text": broken_runner_keeps_quiet,
    "stop: a reason that the table does not know": unknown_reason_stops_it,
    "stop: a file asks for it": stop_file_is_obeyed,
    "resume: a dead runner's slot is repeated at full charge": dead_runner_is_repeated,
    "resume: a folder with other records is refused": folder_must_be_ours,
    "resume: a second batch is refused": one_batch_at_a_time,
    "resume: a killed batch waits for its sessions, and goes on": killed_batch_goes_on,
    "resume: a batch killed in the second step of a run": killed_in_step_two,
    "resume: an attempt without a record stops it": taken_attempt_without_a_record,
    "resume: files that were moved out free no money": paid_work_is_not_forgotten,
    "resume: a missing output": what_is_missing_stops_it("outputs/*.md"),
    "resume: a changed output": what_is_missing_stops_it("outputs/*.md", change="Else."),
    "resume: a missing event file": what_is_missing_stops_it("index/*.events.jsonl"),
    "resume: a missing record": what_is_missing_stops_it("index/*.json"),
    "resume: a missing claim": what_is_missing_stops_it("index/claims/*"),
    "resume: files without a claim and a record": files_of_nobody_stop_it,
    "resume: two results for one slot": second_result_stops_it,
    "resume: the maintainer settles an attempt": attempt_can_be_settled,
    "resume: no settlement without a claim": claim_comes_before_the_word,
    "resume: events alone find their slot again": orphan_finds_its_slot,
    "resume: a settled attempt whose session still runs": settling_ends_no_session,
    "dry run: it touches nothing": dry_run_touches_nothing,
    "batch: every slot runs once": whole_batch,
    "batch: faults in the middle": faults_in_the_middle,
    "batch: the freeze file changes in the middle": changed_in_the_middle("freeze", "frozen_sha256 of a-1"),
    "batch: a case changes in the middle": changed_in_the_middle("case", "case_sha256 of a-1"),
    "batch: the host changes in the middle": changed_in_the_middle("host", "9.9.8"),
    "batch: a script that the freeze does not hold": changed_script_is_refused,
    "batch: a part of the cases needs a word": part_of_the_cases_is_refused,
    "batch: bad inputs are refused without their names": bad_inputs_are_refused,
    "keys: a session gets the claim and nothing else": keys_stay_hidden,
    "keys: a changed or unfit key is refused": keys_are_checked,
    "keys: both commands share one cap": two_commands_share_a_cap,
    "keys: another list of keys is refused": other_keys_are_refused,
    "starts: they are counted for each list": starts_are_counted,
    "starts: no line shows a result": starts_stay_off_the_screen,
    "starts: the whole plugin under its real name": starts_get_the_whole_plugin,
    "starts: only long descriptions are cut": descriptions_are_cut,
    "starts: a start is final, unless a rule was broken": starts_are_final,
    "starts: a call from elsewhere is no start": foreign_call_is_no_start,
    "starts: an unknown name whose answer lacks its line end is no start": unknown_name_is_no_start,
    "starts: the count needs whole records": count_needs_whole_records,
    "starts: a changed note is seen": note_is_guarded,
    "starts: a lost session counts against the bar": lost_starts_count_against_the_bar,
    "starts: too many lost sessions in one list": lost_starts_stop_it,
    "starts: a part of the requests needs a word": part_of_the_requests_is_refused,
    "starts: a request that looks like a command is refused": bad_requests_are_refused,
}

if __name__ == "__main__":
    selftest.main(CHECKS, {"batch: a case that changes before its copy": staged_copy_is_checked})
