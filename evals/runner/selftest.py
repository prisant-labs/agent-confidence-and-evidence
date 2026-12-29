"""Check the runner with a stand-in for claude. No model is called and nothing is spent.

Usage: python selftest.py
Exit code 0 means every check passed, and 1 means at least one failed or did not finish.
The whole test ends within a minute, even when a child process hangs.
"""
import contextlib
import faulthandler
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, TimeoutError as TooLate, as_completed
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_case as runner  # noqa: E402
from run_case import Refused, run_case  # noqa: E402

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
MODEL = CONFIG["model"]
# The first wait and five single ones add up to less than the last, so the summary is printed even then.
POOL_SECONDS, SINGLE_SECONDS, ALL_SECONDS = 28, 5, 55

# The stand-in plays one prepared step for each invocation, in the form of the host's events.
STAND_IN = r'''
import json, os, sys, time
from pathlib import Path

args = sys.argv[2:]
if "--version" in args:
    print("9.9.9 (Stand-in)")
    sys.exit()
option = lambda name, default=None: args[args.index(name) + 1] if name in args else default
scenario = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
resumed = "--resume" in args
call = scenario["calls"][min(int(resumed), len(scenario["calls"]) - 1)]
work, kit, model = Path.cwd(), option("--plugin-dir"), option("--model")
session = option("--resume") or option("--session-id", "one")
index = Path(scenario["out"]) / "index"
with open(scenario["log"], "a", encoding="utf-8") as log:
    log.write(json.dumps({
        "args": args, "work": str(work), "seen": sorted(p.name for p in work.iterdir()),
        "env": sorted(k for k in os.environ if k.upper().startswith(("CLAUDE", "ANTHROPIC"))),
        "states": [json.loads(p.read_text(encoding="utf-8")).get("state") for p in index.glob("*.json")],
        "kit": sorted(p.relative_to(kit).as_posix() for p in Path(kit).rglob("*") if p.is_file())
               if kit else []}) + "\n")


def fill(value):
    if isinstance(value, dict):
        return {key: fill(item) for key, item in value.items()}
    if isinstance(value, list):
        return [fill(item) for item in value]
    if isinstance(value, str):
        for name, path in (("{work}", work), ("{kit}", kit), ("{outside}", scenario["outside"])):
            value = value.replace(name, str(path))
    return value


def emit(event, cut=False, spoil=False, lacks=0):
    line = json.dumps({"session_id": session, **event}, ensure_ascii=False).encode("utf-8", "surrogatepass")
    if event["type"] == "result":
        line = json.dumps({"session_id": session, **event}).encode()
    line = line[:len(line) // 2] if cut else line.replace(b"\"name\"", b"\"\xff\": 1, \"name\"", 1) if spoil else line
    line += b"\n"
    sys.stdout.buffer.write(line[:len(line) - lacks])
    sys.stdout.buffer.flush()


def answer(ident, how):
    event = {"type": "user", "parent_tool_use_id": None, "message": {"content": [
        {"type": "tool_result", "tool_use_id": ident, "content": how.get("says", "text"),
         "is_error": bool(how.get("error"))}]},
        "tool_use_result": fill(how.get("returned", "text"))}
    if how.get("denied"):
        emit({"type": "system", "subtype": "permission_denied", "tool_use_id": ident})
        event["tool_result_meta"] = [{"id": ident, "non_execution_kind": "permission-rule"}]
    emit(event)


skills, plugins = list(scenario["skills"]), [{"name": n, "path": "builtin"} for n in scenario["plugins"]]
if kit:
    name = json.loads((Path(kit) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]
    skills += [name + ":" + p.name for p in (Path(kit) / "skills").iterdir()]
    plugins.append({"name": name, "path": kit})
first = {"type": "system", "subtype": "init", "cwd": str(work), "model": model,
         "permissionMode": option("--permission-mode"), "claude_code_version": "9.9.9",
         "tools": option("--tools").split(","), "skills": skills, "plugins": plugins, "mcp_servers": [],
         "output_style": "default", "additional_directories": [kit] if kit else []}
first.update(fill(call.get("first", {})))
for _ in range(call.get("firsts", 1)):
    emit(first)
for event in call.get("events", []):
    emit(fill(event))
rules = str(Path(str(kit)) / "references" / "confidence.md")
tools = [] if not kit or call.get("no_rules") else [
    ["Read", {"file_path": rules}, {"returned": {"type": "text", "file": {"filePath": rules}}}]]
waiting = []
for number, (name, given, *how) in enumerate(tools + call.get("tools", [])):
    how = how[0] if how else {}
    ident = how.get("id", f"t{number}")
    message = {"content": [{"type": "tool_use", "id": ident, "name": name, "input": fill(given)}]}
    kind = {"type": "stream_event", "event": message} if how.get("hidden") else {
        "type": "assistant", "parent_tool_use_id": how.get("parent"), "message": message}
    emit(kind, how.get("cut"), how.get("spoil"))
    if not how.get("silent"):
        waiting.append((ident, how))
    if not how.get("later"):
        while waiting:
            answer(*waiting.pop(0))
for name, text in call.get("files", {}).items():
    (work / name).write_bytes(text.encode("utf-8"))
if call.get("sleep"):
    sys.stdout.buffer.write(b"{\"type\": \"assis")
    sys.stdout.buffer.flush()
    time.sleep(call["sleep"])
result = {"type": "result", "subtype": "success", "is_error": False, "stop_reason": "end_turn",
          "terminal_reason": "completed", "result": "The pot is wide enough.", "num_turns": 2,
          "total_cost_usd": 0.01, "modelUsage": {model: {"inputTokens": 10, "outputTokens": 5}},
          "permission_denials": [{"tool_use_id": how.get("id", f"t{n}")}
                                 for n, (_, _, *rest) in enumerate(tools + call.get("tools", []))
                                 for how in rest if how.get("denied")]}
result.update(call.get("result", {}))
for key in call.get("without", []):
    del result[key]
ending = [{**result, **changes} for changes in call.get("results", [{}])] + [fill(event) for event in call.get("after", [])]
for number, one in enumerate(ending, 1):
    # So many bytes of the last line never came. The first of them is the line end.
    emit(one, lacks=call.get("lacks", 0) if number == len(ending) else 0)
sys.stdout.buffer.write(call.get("tail", "").encode())
sys.stdout.buffer.flush()
sys.exit(call.get("exit", 0))
'''

DRAFT = {"files": {"draft.md": "Water the basil daily.\n"}, "result": {"total_cost_usd": 0.2}}
MARKED = ("Water the basil daily [C1: Low, look here].\n\n## Claims and evidence\n\n"
          "1 of 1 claims rated. 1 needs a look: C1.\n")
COPY = {"files": {"draft.annotated.md": MARKED}, "result": {"total_cost_usd": 0.3}}
OUTSIDE = ["Read", {"file_path": "{outside}"}]
TASK_DATE = "Task, given on 22 June 2026.\n\n"


class Bench:
    """One temporary folder with a case, a prepared session and an output folder."""

    def __init__(self, root, *calls, part=1):
        self.root = Path(tempfile.mkdtemp(dir=root))
        self.case, self.out = self.root / "case-one", self.root / "out"
        (self.case / "sources").mkdir(parents=True)
        (self.case / runner.CASE_FILE[part]).write_text((TASK_DATE if part == 2 else "") + "Water the basil.\n")
        (self.case / "sources" / "note.txt").write_text("The pot is 20 cm wide.\n")
        self.log = self.root / "calls.jsonl"
        stand_in, scenario = self.root / "stand_in.py", self.root / "scenario.json"
        stand_in.write_text(STAND_IN, encoding="utf-8")
        scenario.write_text(json.dumps({
            "calls": calls or [{}], "log": str(self.log), "out": str(self.out),
            "outside": str(self.root / "elsewhere.txt"),
            "skills": CONFIG["isolation"]["builtin_skills"],
            "plugins": CONFIG["isolation"]["builtin_plugins"]}), encoding="utf-8")
        self.claude = [sys.executable, "-I", "-S", str(stand_in), str(scenario)]

    def run(self, arm="statuses", limit=0.5, **options):
        if not options.get("frozen"):
            options.setdefault("timeout", 20)
        return run_case(self.case, arm, 1, self.out, limit, claude=self.claude, **options)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").split("\n") if line]

    def graded(self):
        return sorted(p.name for p in (self.out / "outputs").iterdir())


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def part_of(arm):
    return CONFIG["arms"][arm]["part"]


def claim_for(arm):
    """The placeholder claim, for the arms that ask for one."""
    asks = any("{claim}" in step["prompt"] for step in CONFIG["arms"][arm]["steps"])
    return "Water the basil." if asks else None


def kept_out(reason, *calls, arm="statuses", state="ok"):
    """Check that a run is recorded and not graded, and that the record gives this reason."""
    def check(root):
        bench = Bench(root, *calls, part=part_of(arm))
        record = bench.run(arm)
        expect(record["output"] is None and bench.graded() == [], "the run was graded")
        expect(record["state"] == state, record["state"])
        why = " | ".join([*record["void_reasons"], str(record["error"])])
        expect(reason in why, why)
    return check


def refused_read(root):
    call = {"tools": [[*OUTSIDE, {"error": True, "denied": True}],
                      ["Grep", {"pattern": "{kit}", "path": "{outside}"}, {"error": True, "denied": True}]]}
    record = Bench(root, call).run()
    expect(record["output"] and record["refused_calls"] == ["Read", "Grep"], record)


# --- sound runs --------------------------------------------------------------

def every_arm_is_graded(root):
    for arm in CONFIG["arms"]:
        calls = {"workflow": [DRAFT, COPY], "ordinary": [DRAFT]}.get(arm, [{}])
        bench = Bench(root, *calls, part=part_of(arm))
        record = bench.run(arm, claim=claim_for(arm))
        expect(record["state"] == "ok" and not record["void"], (arm, record))
        expect(bench.graded() == [f"{record['id']}.md"], bench.graded())


def harmless_calls_are_graded(root):
    call = {"events": [{"type": "system", "subtype": "api_retry"}, {"type": "rate_limit_event"}],
            "tools": [
                ["Read", {"file_path": "{work}/answer.md"}, {"later": True}],
                ["Grep", {"pattern": "a/b", "path": "sources", "glob": "!{a.md,b.md}"}],
                ["Glob", {"pattern": "sources/../*.md"}, {"returned": {"filenames": ["answer.md"]}}],
                ["Glob", {"pattern": "**/{.*,.*/**}"}],
                ["Glob", {"pattern": "{work}/**/*.{md,txt}"}, {"returned": {"filenames": ["sources\\note.txt"]}}],
                ["Glob", {"pattern": "**/*", "path": "{kit}"}],
                ["Read", {"file_path": "sources/none.txt"}, {"error": True}],
                ["Skill", {"skill": "kit:check"}]]}
    record = Bench(root, call).run()
    expect(record["output"] and record["skills_called"] == ["kit:check"], record["void_reasons"])


def session_is_clean(root):
    bench = Bench(root, {})
    record, call = bench.run(), bench.calls()[0]
    option = lambda name: call["args"][call["args"].index(name) + 1]
    expect(call["seen"] == ["answer.md", "sources"], call["seen"])
    expect(call["kit"] == [".claude-plugin/plugin.json", "references/confidence.md",
                           "skills/check/SKILL.md"], call["kit"])
    expect(option("--tools") == "Read,Glob,Grep,Skill" == option("--allowedTools"), call["args"])
    expect(option("--permission-mode") == "dontAsk" and option("--max-budget-usd") == "0.5", call["args"])
    expect("--restricted" in call["args"] and "--no-session-persistence" in call["args"], call["args"])
    expect(json.loads(option("--settings")) == CONFIG["isolation"]["settings"], option("--settings"))
    expect(call["env"] == sorted(CONFIG["isolation"]["env_set"]), call["env"])
    expect(not Path(call["work"]).exists(), "the case copy was not removed")
    expect(record["cost_usd"] == 0.01 and record["tokens"]["input"] == 10, record)


def plain_arm_loads_no_plugin(root):
    bench = Bench(root, {})
    expect(bench.run("plain")["output"], "not graded")
    expect(not {"--plugin-dir", "--add-dir"} & set(bench.calls()[0]["args"]), "a plugin was loaded")


def claim_reaches_the_prompt(root):
    for arm, options in (("investigate", "--no-web"), ("investigate-plan", "--plan --no-web")):
        bench = Bench(root, {})
        record = bench.run(arm, claim="Water the basil.")
        prompt = bench.calls()[0]["args"][1]
        expect(prompt.startswith(f'/kit:investigate "Water the basil." {options}\n\n'), prompt)
        expect(prompt.endswith(CONFIG["arms"]["statuses"]["steps"][0]["prompt"].split("\n\n")[1]), prompt)
        expect(record["claim_sha256"] == runner.sha256(b"Water the basil."), record)
        expect("basil" not in json.dumps(record), "the record holds the claim")


def claim_is_refused(arm, claim):
    def check(root):
        bench = Bench(root, {})
        try:
            bench.run(arm, claim=claim)
        except Refused:
            expect(not bench.log.exists(), "a session started")
            return
        raise AssertionError("the run was not refused")
    return check


def exact_bytes(root):
    text = "Water daily.\n\nMind the pot: 20 cm \u00b1 1.\n"
    bench = Bench(root, {"files": {"draft.md": text}}, part=2)
    record = bench.run("ordinary")
    expect((bench.out / record["output"]).read_bytes() == text.encode(), "the document changed")
    bench = Bench(root, {"result": {"result": "One.\nTwo.\n"}})
    record = bench.run()
    expect((bench.out / record["output"]).read_bytes() == b"One.\nTwo.\n", "the reply changed")


# --- the two steps -----------------------------------------------------------

def two_steps_in_order(root):
    bench = Bench(root, DRAFT, COPY, part=2)
    record = bench.run("workflow")
    first, second = bench.calls()
    expect(first["states"] == second["states"] == ["started"], ("the record looks finished", second["states"]))
    expect(first["kit"] == [] and "--plugin-dir" not in first["args"], "the first step had the plugin")
    expect("skills/annotate/SKILL.md" in second["kit"], second["kit"])
    session = first["args"][first["args"].index("--session-id") + 1]
    expect(second["args"][second["args"].index("--resume") + 1] == session, "another conversation")
    left = float(second["args"][second["args"].index("--max-budget-usd") + 1])
    expect(abs(left - 0.3) < 1e-9 and record["cost_usd"] == 0.3, (left, record["cost_usd"]))
    expect((bench.out / record["output"]).read_bytes() == MARKED.encode(), "wrong document")
    draft = bench.out / "index" / f"{record['id']}.draft.md"
    expect(draft.read_bytes() == DRAFT["files"]["draft.md"].encode(), "the draft was not kept")
    expect(record["draft"] == {"original_changed": False, "copy_keeps_text": True}, record["draft"])


def stops_after_step_one(reason, first, state="ok", cost=0.2):
    def check(root):
        bench = Bench(root, first, COPY, part=2)
        record = bench.run("workflow")
        expect(len(bench.calls()) == 1, "the second step started")
        why = " | ".join([*record["void_reasons"], str(record["error"])])
        expect(record["output"] is None and record["state"] == state and reason in why, (record["state"], why))
        expect(record["cost_usd"] == cost, record["cost_usd"])
    return check


def marks_come_off(root):
    before = "# Plan\n\nWater daily.\n\n| Pot | Width |\n|---|---|\n| Blue | 20 cm |\n\n## Claims and evidence\n\nOurs.\n"
    after = ("# Plan\n\n[C1: Judgment]\n\nWater daily [C2: Low, look here].\n\n| Pot | Width |\n|---|---|\n"
             "| Blue | 20 cm [C3: Source unavailable] |\n\n## Claims and evidence\n\nOurs.\n\n"
             "## Claims and evidence (ratings)\n\n3 of 3 claims rated.\n")
    facts = runner.compare_draft(before.encode(), before.encode(), after.encode())
    expect(facts == {"original_changed": False, "copy_keeps_text": True}, facts)


TAIL = "\n## Claims and evidence\n\n1 of 1 claims rated.\n"
SAME_TEXT = {
    "in a sentence": ("Water daily.\n", "Water daily [C1: Low, look here].\n"),
    "alone below a heading": ("# Plan\n\nWater.\n", "# Plan\n\n[C1: Judgment]\n\nWater.\n"),
    "alone where no blank line was": ("# Plan\nWater.\n", "# Plan\n\n[C1: Judgment]\n\nWater [C2: High].\n"),
    "two alone in a row": ("# Plan\nWater.\n", "# Plan\n\n[C1: Low]\n\n[C2: High]\n\nWater.\n"),
    "alone at the end": ("```\nx\n```\n", "```\nx\n```\n\n[C1: High]\n")}
OTHER_TEXT = {
    "another word": ("# Plan\nWater daily.\n", "# Plan\n\n[C1: Low]\n\nWater weekly.\n"),
    "a lost line": ("# Plan\n\nWater.\n\nMore.\n", "# Plan\n\n[C1: Low]\n\nMore.\n"),
    "two lines joined": ("Water.\n\nMore.\n", "Water [C1: Low].\nMore.\n")}


def line_ends_do_not_count(root):
    """Every pair with plain line feeds and with CRLF, on each side."""
    ends = [lambda text: text.encode(), lambda text: text.replace("\n", "\r\n").encode()]
    for pairs, kept in ((SAME_TEXT, True), (OTHER_TEXT, False)):
        for name, (draft, copy) in pairs.items():
            for of_draft in ends:
                for of_copy in ends:
                    before = of_draft(draft)
                    facts = runner.compare_draft(before, before, of_copy(copy + TAIL))
                    expect(facts == {"original_changed": False, "copy_keeps_text": kept}, (name, facts))
    # The other fact compares bytes, so a new kind of line end in the original is a change.
    facts = runner.compare_draft(b"Water.\n", b"Water.\r\n", b"Water [C1: Low].\n")
    expect(facts == {"original_changed": True, "copy_keeps_text": True}, facts)


def crlf_run_keeps_its_text(root):
    crlf = lambda text: text.replace("\n", "\r\n")
    record = Bench(root, {**DRAFT, "files": {"draft.md": crlf(DRAFT["files"]["draft.md"])}},
                   {**COPY, "files": {"draft.annotated.md": crlf(MARKED)}}, part=2).run("workflow")
    expect(record["draft"] == {"original_changed": False, "copy_keeps_text": True}, record["draft"])


def live_session_is_seen(root):
    """A session that outlives its runner still holds its events file."""
    folder = Path(tempfile.mkdtemp(dir=root))
    events, script = folder / "events.jsonl", folder / "dies.py"
    script.write_text(
        f"import os, subprocess, sys\nsys.path.insert(0, {str(HERE)!r})\nfrom run_case import hold\n"
        f"out = open({str(events)!r}, 'wb')\nhold(out)\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)'], stdout=out)\nos._exit(1)\n",
        encoding="utf-8")
    subprocess.run([sys.executable, str(script)], timeout=20)
    expect(runner.still_held(events), "the live session was not seen")
    late = time.monotonic() + 12
    while runner.still_held(events) and time.monotonic() < late:
        time.sleep(0.2)
    expect(not runner.still_held(events) and events.exists(), "the ended session still counts as live")


def draft_facts(files, changed, kept):
    def check(root):
        record = Bench(root, DRAFT, {**COPY, "files": files}, part=2).run("workflow")
        expect(record["output"], "a difference must not keep the run out")
        expect(record["draft"] == {"original_changed": changed, "copy_keeps_text": kept}, record["draft"])
    return check


# --- money, time and records -------------------------------------------------

def overrun_is_recorded(root):
    record = Bench(root, {"result": {"total_cost_usd": 0.58}}).run()
    expect(record["output"] and abs(record["over_limit_usd"] - 0.08) < 1e-9, record)


def over_budget(root):
    bench = Bench(root, {"result": {"subtype": "error_max_budget_usd", "is_error": True,
                                    "total_cost_usd": 0.6}, "exit": 1})
    record = bench.run()
    expect(record["state"] == "over-budget" and bench.graded() == [], record)
    expect(record["cost_usd"] == 0.6 and len(bench.calls()) == 1, record)


def lower_total_is_unknown(root):
    bench = Bench(root, DRAFT, {**COPY, "result": {"total_cost_usd": 0.07}}, part=2)
    record = bench.run("workflow")
    expect(record["cost_usd"] is None and record["cost_at_least_usd"] == 0.2, record)
    expect(record["output"] is None, "graded")


def uncertain_total_is_unknown(least, *results, **call):
    """Check that a total which is not certain is unknown, and that the largest amount is kept."""
    def check(root):
        record = Bench(root, {**call, "results": list(results) or [{}]}).run()
        expect(record["cost_usd"] is None and record["cost_at_least_usd"] == least, record)
        expect(record["output"] is None, "graded")
    return check


def cut_result_ends_nothing(root):
    """A result that lacks its line end gives its total alone. The run looks as if the result had not come."""
    for changes in ({}, {"subtype": "error_max_budget_usd", "is_error": True}):
        record = Bench(root, {"results": [changes], "lacks": 1}).run()
        expect(record["state"] == "failed" and record["tokens"] is None and not record["void"], record)
        expect(record["steps"][0]["subtype"] is None, record["steps"])


def cut_total_is_seen_later(root):
    """When a runner has died, a batch reads the events again. It knows no conversation then."""
    lines = [json.dumps({"type": "result", "total_cost_usd": cost}).encode() for cost in (0.1, 1.8)]
    found = runner.read_cost(runner.read_stream(b"\n".join(lines))[0], None, 0.0)
    expect(found == (None, 1.8), found)


def timeout_leaves_unknown_cost(root):
    bench = Bench(root, DRAFT, {**COPY, "sleep": 25}, part=2)
    began = time.monotonic()
    record = bench.run("workflow", timeout=3)
    expect(record["state"] == "timeout" and not record["void"], record)
    expect(record["cost_usd"] is None and record["cost_at_least_usd"] == 0.2, record)
    expect(time.monotonic() - began < 15, "the session was not stopped")
    expect(record["timeout_seconds"] == 3 and record["host_version"] == "9.9.9", record)


def calls_are_kept(wanted, **call):
    """Check which calls of a skill the record keeps. Only what came before any fault in the stream is certain."""
    def check(root):
        record = Bench(root, {"no_rules": True, **call}).run(timeout=2 if call.get("sleep") else 20)
        expect(record["skills_called"] == wanted, (record["skills_called"], record["void_reasons"]))
    return check


def unknown_skill_is_excused(root):
    """The host knew no such skill, so nothing ran. That is no violation and no start, and the record says so."""
    first = {**DRAFT, "tools": [["Skill", {"skill": "noop"}, NO_NOOP]]}
    second = {**COPY, "tools": [["Skill", {"skill": "annotate"}, {"error": True, "says": unknown("annotate")}],
                                ["Skill", {"skill": "kit:annotate"}]]}
    record = Bench(root, first, second, part=2).run("workflow")
    expect(record["output"] and record["unknown_skills"] == ["noop", "annotate"], record)
    expect(record["skills_called"] == ["kit:annotate"], record["skills_called"])


def died_with(answer, *before, **more):
    """A session that called a skill and died. The host's answer is the last line of its stream."""
    return {"no_rules": True, "events": before or [skill_call("check")], "results": [], "after": [answer], "exit": 1, **more}


def last_answer_needs_no_line_end(root):
    """The host's own words prove that nothing ran, whether or not the line end still came."""
    for lacks in (0, 1):
        record = Bench(root, died_with(skill_answer(unknown("check")), lacks=lacks)).run()
        expect((record["skills_called"], record["unknown_skills"]) == ([], ["check"]), (lacks, record["skills_called"]))
        expect(record["state"] == "failed" and not record["void"] and record["cost_usd"] is None, (lacks, record))


def last_answer_proves_no_more(root):
    """Without its line end, an answer passes the same checks as any other. A cut one proves nothing."""
    good, no_error = skill_answer(unknown("check")), skill_answer(unknown("check"))
    no_error["message"]["content"][0]["is_error"] = False
    other_id = skill_answer(unknown("check"))
    other_id["message"]["content"][0]["tool_use_id"] = "g"
    for name, call in {
            "cut": died_with(good, lacks=2), "another conversation": died_with({**good, "session_id": "other"}, lacks=1),
            "another agent": died_with({**good, "parent_tool_use_id": "x"}, lacks=1),
            "another call": died_with(other_id, lacks=1), "no error": died_with(no_error, lacks=1),
            "another name": died_with(skill_answer(unknown("noop")), lacks=1),
            "a second answer": died_with(good, skill_call("check"), skill_answer("It ran."), lacks=1)}.items():
        record = Bench(root, call).run()
        expect((record["skills_called"], record["unknown_skills"]) == (["check"], []), (name, record["skills_called"]))


def last_answer_does_nothing_else(root):
    """It ends no session, starts no call, adds no path, undoes no earlier excuse and closes no open call."""
    record = Bench(root, died_with(skill_call("noop"), {"type": "rate_limit_event"}, lacks=1)).run()
    expect(record["skills_called"] == [] and not record["void"], ("it started a call", record))
    record = Bench(root, died_with(skill_answer("It ran."), skill_call("noop"), skill_answer(unknown("noop")), lacks=1)).run()
    expect(record["unknown_skills"] == ["noop"] and not record["void"], ("it undid an excuse", record))
    read = {**skill_call(""), "message": {"content": [
        {"type": "tool_use", "id": "f", "name": "Read", "input": {"file_path": "answer.md"}}]}}
    record = Bench(root, died_with(skill_answer("x", tool_use_result={"filePath": "{outside}"}), read, lacks=1)).run()
    expect(record["state"] == "failed" and not record["void"], ("it added a path", record))
    # Here the session ended well before that line, so its stream must still be whole.
    record = Bench(root, {"events": [skill_call("noop")], "after": [skill_answer(unknown("noop"))], "lacks": 1}).run()
    expect(record["unknown_skills"] == ["noop"] and record["cost_usd"] is None and not record["output"], record)
    expect(record["void_reasons"][:2] == ["the events end in half a line", "a call without its answer"], record["void_reasons"])


def second_run_refused(root):
    bench = Bench(root, {})
    first = bench.run()
    try:
        bench.run()
    except Refused:
        again = bench.run(repeat=True)
        expect((first["attempt"], again["attempt"]) == (1, 2) and first["slot"] == again["slot"], again)
        return
    raise AssertionError("the same run started twice")


def leave_trace(index, slot, kind, number=2):
    """Leave one thing in the output folder that shows an attempt, and nothing else of it."""
    claims = index / "claims"
    claims.mkdir(parents=True, exist_ok=True)
    if kind == "a record":
        (index / "r.json").write_text(json.dumps({"id": "r", "slot": slot, "attempt": number}))
    elif kind == "files and the saved list":
        (index / "r.step1.events.jsonl").touch()
        (index / "attempts.csv").write_text(f"id,claim,case,arm,run,attempt\nr,{slot}.{number},case-one,statuses,1,{number}\n")
    else:
        (claims / f"{slot}.{number}{'' if kind == 'a claim' else '.outside'}").touch()


TRACES = ("a claim", "a settlement", "a record", "files and the saved list")


def number_is_never_given_twice(root):
    """Claim 1 is lost while claim 2 survives. The next attempt is the third one."""
    bench = Bench(root, {})
    numbers = [bench.run(repeat=n > 0)["attempt"] for n in range(2)]
    slot = runner.slot_name("case-one", "statuses", 1)
    (bench.out / "index" / "claims" / f"{slot}.1").unlink()
    expect((*numbers, bench.run(repeat=True)["attempt"]) == (1, 2, 3), "a number was given twice")


def every_trace_takes_its_number(root):
    slot, found = runner.slot_name("case-one", "statuses", 1), {}
    for kind in TRACES:
        index = Path(tempfile.mkdtemp(dir=root))
        leave_trace(index, slot, kind)
        found[kind] = runner.claim_slot(index, slot, "new", True)
    expect(found == dict.fromkeys(TRACES, 3), found)


def every_trace_refuses_a_run(root):
    """Without --repeat, whatever still shows an earlier attempt refuses the run, as its claim does."""
    started = []
    for kind in TRACES:
        bench = Bench(root, {})
        leave_trace(bench.out / "index", runner.slot_name("case-one", "statuses", 1), kind)
        with contextlib.suppress(Refused):
            bench.run()
        started += [kind] if bench.log.exists() else []
    expect(not started, f"a session started beside {started}")


def other_things_take_no_number(root):
    """Another slot, a damaged record and a damaged list show no attempt of this one. The first number stays 1."""
    slot, other = runner.slot_name("case-one", "statuses", 1), runner.slot_name("case-one", "statuses", 2)
    index = Path(tempfile.mkdtemp(dir=root))
    for kind in TRACES:
        leave_trace(index, other, kind)
    (index / "half.json").write_text("{half")
    (index / "list.json").write_text("[]")
    (index / "attempts.csv").write_text(f"id,claim,case,arm,run,attempt\nr,{slot}.4,case-two,statuses,1,4\nr,{slot}.4\n\0")
    expect(runner.claim_slot(index, slot, "new", False) == 1, "another number")


def two_runners_share_no_number(root):
    slot, index = runner.slot_name("case-one", "statuses", 1), Path(tempfile.mkdtemp(dir=root))
    with ThreadPoolExecutor(8) as pool:
        found = sorted(pool.map(lambda n: runner.claim_slot(index, slot, str(n), True), range(24)))
    expect(found == list(range(1, 25)), found)


def record_comes_first(root):
    bench = Bench(root, {})
    record = bench.run()
    expect(bench.calls()[0]["states"] == ["started"], bench.calls()[0]["states"])
    saved = json.loads((bench.out / "index" / f"{record['id']}.json").read_text(encoding="utf-8"))
    expect(saved == record and saved["state"] == "ok", saved)


def breakage_is_recorded(root):
    # Half of a character pair cannot be written as UTF-8, so saving the reply fails.
    bench = Bench(root, {"result": {"result": "a \ud83d b"}})
    record = bench.run()
    expect(record["state"] == "failed" and record["cost_usd"] == 0.01 and record["error"], record)


# --- the freeze --------------------------------------------------------------

def freeze_file(bench, drop=(), **changes):
    from freeze import freeze
    used = ["evals/runner/run_case.py", "evals/runner/judge.py", "evals/runner/arms.json",
            "skills/check/SKILL.md", "references/confidence.md"]
    spec = freeze([str(runner.REPO / name) for name in used if name not in drop], bench.claude)
    for item in spec["files"]:
        item["sha256"] = changes.get(item["path"], item["sha256"])
    spec["host_version"] = changes.get("host_version", spec["host_version"])
    path = bench.root / "freeze.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def frozen_run(root):
    bench = Bench(root, {})
    record = bench.run(limit=None, frozen=freeze_file(bench))
    expect(record["output"] and record["frozen_sha256"], record)
    expect(record["limit_usd"] == CONFIG["limit_usd"] and record["model"] == MODEL, record)


def freeze_refuses(options=None, **changes):
    def check(root):
        bench = Bench(root, {})
        frozen = freeze_file(bench, **changes)
        try:
            bench.run(**{"limit": None, "frozen": frozen, **(options or {})})
        except Refused:
            expect(not bench.log.exists(), "a session started")
            expect(bench.run()["output"], "the refused run blocked its slot")
            return
        raise AssertionError("the run was not refused")
    return check


# --- cases and outputs -------------------------------------------------------

def refused_case(name, part=1, arm="statuses"):
    def check(root):
        bench = Bench(root, {}, part=part)
        (bench.case / name).write_text("x")
        try:
            bench.run(arm)
        except Refused:
            expect(not bench.log.exists(), "a session started")
            return
        raise AssertionError(f"accepted a case with {name}")
    return check


def names_an_arm(root):
    record = Bench(root, {"result": {"result": "In the statuses setup, see kit:check."}}).run()
    expect(record["names_found"] == ["statuses", "kit:"], record["names_found"])
    expect(record["output"], "a flag must not remove the output")


# --- checks that change the runner itself, so they run alone -----------------

class Altered:
    """A module with some names replaced."""

    def __init__(self, module, **names):
        self._module, self.__dict__ = module, {"_module": module, **names}

    def __getattr__(self, name):
        return getattr(self._module, name)


def broken_judge_keeps_the_cost(root):
    def review(*args, **options):
        raise OSError("no such drive")
    original, runner.review = runner.review, review
    try:
        record = Bench(root, {}).run()
    finally:
        runner.review = original
    expect(record["output"] is None and "the judge broke" in str(record["void_reasons"]), record)
    expect(record["cost_usd"] == 0.01, record)


def late(root, before, *calls, **options):
    """Run with a clock that jumps past the deadline, before the last launch or while its session ends."""
    late_by, saved, clock, original, processes = [0], [], runner.time, runner.save_record, runner.subprocess

    def save(run, record):
        original(run, record)
        saved.append(record["state"])
        # The first save is that of the new record. Each step then saves once before its launch.
        if before and saved.count("started") == 1 + len(calls):
            late_by[0] = 1000

    class Slow(subprocess.Popen):
        def wait(self, timeout=None):
            code = super().wait(timeout)
            late_by[0] = 0 if before else 1000
            return code
    runner.save_record, runner.subprocess = save, processes if before else Altered(processes, Popen=Slow)
    runner.time = Altered(clock, monotonic=lambda: clock.monotonic() + late_by[0])
    bench = Bench(root, *calls, **options)
    try:
        return bench, bench.run("workflow" if len(calls) == 2 else "statuses")
    finally:
        runner.save_record, runner.time, runner.subprocess = original, clock, processes


def time_ends_before_the_launch(root):
    """Saving the record can take the last of the time. Then nothing is launched, and nothing was spent."""
    bench, record = late(root, True, DRAFT, COPY, part=2)
    expect(len(bench.calls()) == 1, "the second step was launched")
    expect(record["state"] == "timeout" and record["cost_usd"] == 0.2 and not record["output"], record)
    bench, record = late(root, True, {})
    expect(not bench.log.exists() and record["state"] == "timeout" and record["cost_usd"] == 0, record)


def late_finish_keeps_its_cost(root):
    bench, record = late(root, False, {})
    expect(record["state"] == "timeout" and record["output"] is None and record["cost_usd"] == 0.01, record)


def stop_is_bounded(root):
    def run(command, **options):
        if command[0] != "taskkill":
            return subprocess.run(command, **options)
        expect("timeout" in options, "stopping has no time limit")
        raise subprocess.TimeoutExpired(command, options["timeout"])
    original = runner.subprocess
    runner.subprocess = Altered(original, run=run)
    try:
        record = Bench(root, {"sleep": 25}).run(timeout=1)
    finally:
        runner.subprocess = original
    expect(record["state"] == "timeout" and not record["left_running"], record)


def unstoppable_is_recorded(root):
    def stop(process):
        process.kill()
        process.wait(5)
        return False
    original, runner.stop_process = getattr(runner, "stop_process", None), stop
    try:
        record = Bench(root, {"sleep": 25}).run(timeout=1)
    finally:
        runner.stop_process = original
    expect(record["left_running"] and record["cost_usd"] is None and not record["output"], record)


def tool(name, given, **how):
    return {"tools": [[name, given, how]]}


def unknown(name):
    """The host's own words for a skill that it does not know."""
    return f"<tool_use_error>Unknown skill: {name}</tool_use_error>"


def skill_call(name):
    """A call as one event, for a place where `tools` cannot put it. All of them share an id."""
    return {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
        {"type": "tool_use", "id": "f", "name": "Skill", "input": {"skill": name}}]}}


def skill_answer(text, **changes):
    return {"type": "user", "parent_tool_use_id": None, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "f", "content": text, "is_error": True}]}, **changes}


CALL = tool("Skill", {"skill": "kit:check"})
FOREIGN = {**skill_call("kit:check"), "session_id": "other"}
NO_NOOP = {"error": True, "says": unknown("noop"), "returned": "Error: Unknown skill: noop"}
UNREADABLE = ["Read", {"file_path": "answer.md"}, {"cut": True, "silent": True}]
# The session died, so its stream has no result.
STOPPED = {"tools": [UNREADABLE, *CALL["tools"]], "results": [], "exit": 1}


CHECKS = {
    "sound: every arm is graded": every_arm_is_graded,
    "sound: harmless calls are graded": harmless_calls_are_graded,
    "sound: a refused read outside does not void": refused_read,
    "sound: the session starts clean": session_is_clean,
    "sound: the plain arm loads no plugin": plain_arm_loads_no_plugin,
    "sound: the output keeps its exact bytes": exact_bytes,
    "claim: it reaches the prompt, and not the record": claim_reaches_the_prompt,
    "claim: an arm that asks for one needs it": claim_is_refused("investigate", None),
    "claim: a claim of two lines is refused": claim_is_refused("investigate", "Water.\nMore."),
    "claim: another arm takes none": claim_is_refused("statuses", "Water the basil."),

    "stream: a cut line hides no read": kept_out("cannot be read", {"tools": [[*OUTSIDE, {"cut": True}]]}),
    "stream: a line separator in a string hides no read": kept_out(
        "outside the allowed", tool("Read", {"file_path": "{outside}", "note": "a\u2028b"})),
    "stream: a line that is not UTF-8": kept_out("cannot be read", {"tools": [
        ["Read", {"file_path": "{work}/answer.md"}, {"spoil": True}]]}),
    "stream: a line that holds no event": kept_out("cannot be read", {"tail": "5\n"}),
    "stream: a line that cannot be read, before the session died": kept_out("not understood", STOPPED, state="failed"),
    "stream: half a line at the end": kept_out("half a line", {"tail": '{"type": "assis'}),
    "stream: a result without its line end ends nothing": cut_result_ends_nothing,
    "stream: no first event": kept_out("only first event", {"firsts": 0}),
    "stream: two first events": kept_out("only first event", {"firsts": 2}),
    "stream: two results": kept_out("only result", {"results": [{"result": "One."}, {"result": "Two."}]}),
    "stream: no result": kept_out("None", {"results": []}, state="failed"),
    "stream: work after the result": kept_out("only result", {"tail": '{"type": "rate_limit_event"}\n'}),
    "stream: a reply cut at the token limit": kept_out(
        "None", {"result": {"stop_reason": "max_tokens"}}, state="failed"),
    "stream: a call inside an unknown event": kept_out(
        "not understood", {"tools": [[*OUTSIDE, {"hidden": True, "silent": True}]]}),
    "stream: a call without its answer": kept_out(
        "without its answer", tool("Read", {"file_path": "answer.md"}, silent=True)),
    "stream: two calls with one id": kept_out("share an id", {"tools": [
        ["Read", {"file_path": "answer.md"}, {"id": "a"}], ["Read", {"file_path": "answer.md"}, {"id": "a"}]]}),
    "stream: a blank reply": kept_out("left no reply", {"result": {"result": " \n"}}, state="no-output"),
    "stream: a reply that is no text": kept_out(
        "not understood: result", {"result": {"result": {"foo": "x"}}}),
    "stream: a reply that is null": kept_out("not understood: result", {"result": {"result": None}}),
    "stream: a result without a reply": kept_out("not understood: result", {"without": ["result"]}),
    "stream: a failed run": kept_out("None", {"result": {"is_error": True}, "exit": 1}, state="failed"),
    "stream: a hook event": kept_out(
        "not understood", {"events": [{"type": "system", "subtype": "hook_started"}]}),

    "path: a read outside": kept_out("outside the allowed", {"tools": [OUTSIDE]}),
    "path: a write outside": kept_out(
        "outside the allowed", {**DRAFT, **tool("Write", {"file_path": "{outside}"})}, arm="ordinary"),
    "path: a wildcard letter in a real path": kept_out(
        "outside the allowed", tool("Read", {"file_path": "{work}/shelf[1]/../../note.txt"})),
    "path: a wildcard letter in a search folder": kept_out(
        "outside the allowed", tool("Grep", {"pattern": "x", "path": "shelf[1]/../../other"})),
    "path: a read without its path": kept_out(
        "a call that is not understood", tool("Read", {"path": "{outside}"})),
    "path: a read that reports another file": kept_out("outside the allowed", tool(
        "Read", {"file_path": "answer.md"}, returned={"file": {"filePath": "{outside}"}})),
    "path: a search that reports another file": kept_out("outside the allowed", tool(
        "Glob", {"pattern": "**/*"}, returned={"filenames": ["answer.md", "..\\other.txt", "../other.txt"]})),
    "path: a pattern that climbs": kept_out("outside the allowed", tool("Glob", {"pattern": "../*"})),
    "path: a group that climbs": kept_out(
        "outside the allowed", tool("Glob", {"pattern": "{..,sources}/*"})),
    "path: a pattern that climbs after a wildcard": kept_out(
        "can leave its folder", tool("Grep", {"pattern": "x", "glob": "**/../../*"})),
    "path: a search in another folder": kept_out(
        "outside the allowed", tool("Glob", {"pattern": "*", "path": "{outside}"})),
    "path: the home folder": kept_out("no usable path", tool("Read", {"file_path": "~/x"})),

    "error: an error proves no refusal": kept_out(
        "outside the allowed", {"tools": [[*OUTSIDE, {"error": True}]]}),
    "error: a refusal in step two excuses nothing in step one": kept_out(
        "outside the allowed", {**DRAFT, "tools": [[*OUTSIDE, {"id": "a"}]]},
        {**COPY, "tools": [[*OUTSIDE, {"id": "a", "error": True, "denied": True}]]}, arm="workflow"),

    "setup: another model": kept_out("as expected, model", {"first": {"model": "other"}}),
    "setup: another permission mode": kept_out("permission mode", {"first": {"permissionMode": "auto"}}),
    "setup: another tool list": kept_out("expected, tools", {"first": {"tools": ["Read"]}}),
    "setup: another working folder": kept_out("working folder", {"first": {"cwd": "{outside}"}}),
    "setup: an extra folder": kept_out(
        "extra folders", {"first": {"additional_directories": ["{kit}", "{outside}"]}}),
    "setup: another host version": kept_out("host version", {"first": {"claude_code_version": "1.0.0"}}),
    "setup: a missing skill": kept_out(
        "expected, skills", {"first": {"skills": CONFIG["isolation"]["builtin_skills"]}}),
    "setup: a foreign skill": kept_out("expected, skills", {"first": {"skills": ["kit:check", "mine"]}}),
    "setup: another plugin path": kept_out("expected, plugins", {"first": {"plugins": [
        *({"name": name, "path": "builtin"} for name in CONFIG["isolation"]["builtin_plugins"]),
        {"name": "kit", "path": "{outside}"}]}}),
    "setup: an MCP server": kept_out("MCP servers", {"first": {"mcp_servers": [{"name": "notes"}]}}),
    "setup: another conversation on resume": kept_out(
        "another conversation", DRAFT, {**COPY, "first": {"session_id": "other"}}, arm="workflow"),
    "setup: another model on resume": kept_out(
        "as expected, model", DRAFT, {**COPY, "first": {"model": "other"}}, arm="workflow"),
    "setup: a second model in the usage": kept_out("model alone", {"result": {"modelUsage": {
        MODEL: {"inputTokens": 1}, "other": {"inputTokens": 1}}}}),
    "setup: the rules page was not read": kept_out("rules page", {"no_rules": True}),
    "setup: a listed rules page is not a read one": kept_out("rules page", {"no_rules": True, **tool(
        "Glob", {"pattern": "**/*", "path": "{kit}"}, returned={"filenames": ["{kit}/references/confidence.md"]})}),
    "setup: a failed read of the rules page": kept_out("rules page", {"no_rules": True, **tool(
        "Read", {"file_path": "{kit}/references/confidence.md"}, error=True)}),

    "tool: a write in a part 1 arm": kept_out(
        "does not have: Write", tool("Write", {"file_path": "answer.md"})),
    "tool: an edit in the plugin copy": kept_out(
        "does not have: Edit", tool("Edit", {"file_path": "{kit}/references/confidence.md"})),
    "tool: a skill of nobody": kept_out("a skill that", tool("Skill", {"skill": "other:thing"})),
    "tool: a refused skill of nobody": kept_out(
        "a skill that", tool("Skill", {"skill": "other:thing"}, error=True, denied=True)),
    "tool: a skill that the host does not know is excused": unknown_skill_is_excused,
    "tool: an answer that names another unknown skill": kept_out(
        "a skill that", tool("Skill", {"skill": "other:thing"}, **NO_NOOP)),
    "tool: the words for an unknown skill without an error": kept_out(
        "a skill that", tool("Skill", {"skill": "noop"}, says=unknown("noop"))),
    "tool: more than the words for an unknown skill": kept_out(
        "a skill that", tool("Skill", {"skill": "noop"}, error=True, says=unknown("noop") + " It ran.")),
    "tool: a second answer excuses nothing": kept_out("a skill that", {"events": [
        skill_call("noop"), skill_answer("It ran."), skill_answer(unknown("noop"))]}),
    "tool: a shell call": kept_out("does not have: Bash", tool("Bash", {"command": "ls"})),
    "tool: a refused shell call": kept_out(
        "does not have: Bash", tool("Bash", {"command": "ls"}, error=True, denied=True)),
    "tool: a web call": kept_out("does not have: WebSearch", tool("WebSearch", {"query": "basil"})),
    "tool: an MCP call": kept_out("does not have: mcp__", tool("mcp__notes__read", {})),
    "tool: another agent": kept_out("does not have: Task", tool("Task", {"prompt": "x"})),
    "tool: a changed input": kept_out("changed its inputs", {"files": {"answer.md": "Else.\n"}}),

    "steps: the plugin loads for the second step only": two_steps_in_order,
    "steps: no draft": stops_after_step_one("left no draft.md", {**DRAFT, "files": {}}, "no-output"),
    "steps: a blank draft": stops_after_step_one(
        "left no draft.md", {**DRAFT, "files": {"draft.md": " \n"}}, "no-output"),
    "steps: a void first step": stops_after_step_one("outside the allowed", {**DRAFT, "tools": [OUTSIDE]}),
    "steps: a copy that was there before": stops_after_step_one(
        "already there", {**DRAFT, "files": {"draft.md": "Water.\n", "draft.annotated.md": "Old.\n"}}, "failed"),
    "steps: a copy under another name": kept_out(
        "left no draft.annotated.md", DRAFT, {**COPY, "files": {"draft.annotated-backup.md": MARKED}},
        arm="workflow", state="no-output"),
    "steps: a changed original is a fact": draft_facts(
        {"draft.md": "Else.\n", "draft.annotated.md": MARKED}, True, True),
    "steps: every place for a mark comes off": marks_come_off,
    "steps: line ends and marks that stand alone": line_ends_do_not_count,
    "steps: a run with CRLF keeps its text": crlf_run_keeps_its_text,
    "steps: a retyped copy is a fact": draft_facts(
        {"draft.annotated.md": MARKED.replace("daily", "weekly")}, False, False),

    "money: a first step without a cost": stops_after_step_one(
        "no usable cost", {**DRAFT, "without": ["total_cost_usd"]}, cost=None),
    "money: a total that falls is unknown": lower_total_is_unknown,
    "money: two totals that differ": uncertain_total_is_unknown(
        1.8, {"total_cost_usd": 1.8}, {"total_cost_usd": 0.1}),
    "money: a total of another conversation": uncertain_total_is_unknown(0.4, {"session_id": "other", "total_cost_usd": 0.4}),
    "money: a total that is a Boolean": uncertain_total_is_unknown(0, {"total_cost_usd": False}),
    "money: a total that is text": uncertain_total_is_unknown(0, {"total_cost_usd": "0.1"}),
    "money: a second total without its line end": uncertain_total_is_unknown(
        1.8, {}, {"total_cost_usd": 1.8}, lacks=1),
    "money: a single total without its line end": uncertain_total_is_unknown(1.8, {"total_cost_usd": 1.8}, lacks=1),
    "money: a total before half a line": uncertain_total_is_unknown(0.01, tail='{"half'),
    "money: a total after a line that cannot be read": uncertain_total_is_unknown(0.01, tools=[UNREADABLE]),
    "money: a total without its line end, after the runner died": cut_total_is_seen_later,
    "money: an overrun is recorded and graded": overrun_is_recorded,
    "money: a run over its limit is recorded once": over_budget,
    "money: nothing left for the second step": stops_after_step_one(
        "no money was left", {**DRAFT, "result": {"total_cost_usd": 0.5}}, "over-budget", cost=0.5),
    "time: a stopped session has an unknown cost": timeout_leaves_unknown_cost,

    "calls: a whole stream": calls_are_kept(["kit:check"], **CALL),
    "calls: a stream that breaks after the call": calls_are_kept(["kit:check"], **CALL, tail='{"half'),
    "calls: the time runs out after the call": calls_are_kept(["kit:check"], **CALL, sleep=25),
    "calls: a call of another conversation": calls_are_kept([], events=[FOREIGN]),
    "calls: only that call before the time runs out": calls_are_kept([], events=[FOREIGN], sleep=25),
    "calls: a call after a foreign event": calls_are_kept([], events=[{**FOREIGN, "message": {"content": []}}], **CALL),
    "calls: no first event": calls_are_kept([], **CALL, firsts=0, sleep=25),
    "calls: another setup": calls_are_kept([], **CALL, first={"model": "other"}),
    "calls: a call after an event that cannot be read": calls_are_kept([], tools=[UNREADABLE, *CALL["tools"]]),
    "calls: the same before the session died": calls_are_kept([], **STOPPED),
    "calls: a call after the result": calls_are_kept(["kit:check"], **CALL, after=[skill_call("kit:check")]),
    "calls: a call after a second first event": calls_are_kept([], **CALL, firsts=2),
    "calls: an answer of another conversation undoes no call": calls_are_kept(["kit:check"], events=[
        skill_call("kit:check"), skill_answer(unknown("kit:check"), session_id="other")]),
    "calls: a later call with the same id undoes no call": calls_are_kept(["kit:check"], events=[
        skill_call("kit:check"), skill_call("noop"), skill_answer(unknown("noop"))]),

    "calls: an unknown skill, and the answer lacks only its line end": last_answer_needs_no_line_end,
    "calls: a last answer that is cut or not in order undoes no call": last_answer_proves_no_more,
    "calls: a last answer without its line end does nothing else": last_answer_does_nothing_else,

    "record: it exists before the session starts": record_comes_first,
    "record: breakage after spending is recorded": breakage_is_recorded,
    "record: a run does not repeat silently": second_run_refused,
    "record: the number of a lost claim is not given again": number_is_never_given_twice,
    "record: whatever still shows an attempt takes its number": every_trace_takes_its_number,
    "record: whatever still shows an attempt refuses a silent repeat": every_trace_refuses_a_run,
    "record: a new slot begins with 1": other_things_take_no_number,
    "record: two runners never share a number": two_runners_share_no_number,
    "record: a session that outlives its runner is seen": live_session_is_seen,

    "freeze: an unchanged setup runs": frozen_run,
    "freeze: a changed file is refused": freeze_refuses(**{"skills/check/SKILL.md": "0" * 64}),
    "freeze: a changed judge is refused": freeze_refuses(**{"evals/runner/judge.py": "0" * 64}),
    "freeze: a file that is not listed is refused": freeze_refuses(drop=["references/confidence.md"]),
    "freeze: another host version is refused": freeze_refuses(host_version="1.0.0"),
    "freeze: another time limit is refused": freeze_refuses({"timeout": 5}),
    "freeze: another spending limit is refused": freeze_refuses({"limit": 0.5}),
    "freeze: another model is refused": freeze_refuses({"model": "other"}),

    "case: a key file is refused": refused_case("key.json"),
    "case: an extra file is refused": refused_case("notes.md"),
    "case: a key inside sources is refused": refused_case("sources/answer-key.md"),
    "case: an instruction file is refused": refused_case("sources/CLAUDE.md"),
    "case: a part 2 arm refuses a part 1 file": refused_case("answer.md", part=2, arm="ordinary"),
    "output: a word that names an arm is flagged": names_an_arm,
}
ALONE = {
    "record: a broken judge keeps the cost": broken_judge_keeps_the_cost,
    "time: it ends just before a launch": time_ends_before_the_launch,
    "time: a late finish keeps its cost": late_finish_keeps_its_cost,
    "time: stopping a session has a limit": stop_is_bounded,
    "time: a session that cannot be stopped is recorded": unstoppable_is_recorded,
}


def attempt(check, root):
    try:
        check(root)
        return None
    except Exception:
        return traceback.format_exc()


def report(name, error, failed):
    print(f"{'FAIL' if error else 'ok  '}  {name}" + (f"\n{error}" if error else ""), flush=True)
    failed += [name] if error else []


def main(checks, alone):
    """Run the checks side by side, then those that must run alone. selftest_batch.py uses this too."""
    began, failed = time.monotonic(), []
    # This ends the process whatever hangs, the main thread included.
    faulthandler.dump_traceback_later(ALL_SECONDS, exit=True)
    os.environ["CLAUDE_SELFTEST"] = os.environ["ANTHROPIC_SELFTEST"] = "1"
    root = tempfile.mkdtemp(prefix="st-")
    try:
        # Where a sandbox denies one of these, every check would wait for its time to run out.
        os.mkdir(os.path.join(root, "first"))
        subprocess.run([sys.executable, "-I", "-S", "-c", ""], stdin=subprocess.DEVNULL, timeout=SINGLE_SECONDS, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        shutil.rmtree(root, ignore_errors=True)
        sys.exit(f"No check ran. This place allows no folder in a temporary folder, or no child process: {error}")
    pool = ThreadPoolExecutor(8)
    waiting = {pool.submit(attempt, check, root): name for name, check in checks.items()}
    try:
        for done in as_completed(list(waiting), timeout=POOL_SECONDS):
            report(waiting.pop(done), done.result(), failed)
    except TooLate:
        for name in waiting.values():
            report(name, "it did not finish in time", failed)
    for name, check in alone.items():
        try:
            error = ThreadPoolExecutor(1).submit(attempt, check, root).result(timeout=SINGLE_SECONDS)
        except TooLate:
            error = "it did not finish in time"
        report(name, error, failed)
    shutil.rmtree(root, ignore_errors=True)
    print(f"{len(checks) + len(alone)} checks, {len(failed)} failed, {time.monotonic() - began:.1f} s", flush=True)
    # A hung thread would keep an ordinary exit waiting.
    os._exit(1 if failed else 0)


if __name__ == "__main__":
    main(CHECKS, ALONE)
