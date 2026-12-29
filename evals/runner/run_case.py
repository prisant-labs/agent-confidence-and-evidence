"""Run one case in one arm, one time, and record what happened.

Usage: python run_case.py CASE_FOLDER ARM RUN_NUMBER OUTPUT_FOLDER
Exit code 0: an output for grading was saved. 1 or 2: nothing was run.
3: the run was recorded and must not be graded. 4: the runner broke, and a session may have run.
"""
import argparse
import contextlib
import csv
import hashlib
import io
import itertools
import json
import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import CUT, last_result, read_stream, review  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CONFIG = HERE / "arms.json"
# How long to wait for the host to stop, or to give its version.
HOST_SECONDS = 30
CASE_FILE = {1: "answer.md", 2: "task.md"}
INSTRUCTION_NAMES = {"claude.md", "claude.local.md", "agents.md"}
KEY_NAME = re.compile(
    r"(^|[-_. ])(key|keys|answer|answers|solution|solutions|rubric|grader|grading|"
    r"marks|expected|seeded|defect|defects)([-_. ]|$)", re.I)


class Refused(Exception):
    """A reason not to start a run at all."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


# These hashes are taken once, because Python keeps the code that it loaded here.
RUNNER_FILES = {path.relative_to(REPO).as_posix(): sha256(path.read_bytes())
                for path in (HERE / "run_case.py", HERE / "judge.py")}


# --- the freeze --------------------------------------------------------------

def load_freeze(path):
    """Read a freeze file, and refuse when a listed file differs from its hash."""
    try:
        data = Path(path).read_bytes()
        spec = json.loads(data)
        files = {entry["path"]: entry["sha256"] for entry in spec["files"]}
        version = spec["host_version"]
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise Refused(f"the freeze file cannot be read ({type(error).__name__})") from error
    differ = [name for name, wanted in files.items()
              if not (REPO / name).is_file() or sha256((REPO / name).read_bytes()) != wanted]
    differ += [name for name, used in RUNNER_FILES.items() if files.get(name) != used]
    if differ:
        raise Refused(f"these files differ from the freeze: {sorted(set(differ))}")
    return {"files": files, "host_version": version, "sha256": sha256(data)}


def read_source(path, freeze):
    """Return the bytes of a file that this run uses. A frozen run uses listed bytes only."""
    data = path.read_bytes()
    name = path.relative_to(REPO).as_posix()
    if freeze and freeze["files"].get(name) != sha256(data):
        raise Refused(f"this run uses a file that the freeze does not hold: {name}")
    return data


def host_version(claude):
    """Ask the host for its version, such as 2.1.358."""
    try:
        done = subprocess.run([*claude, "--version"], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=HOST_SECONDS)
        return done.stdout.split()[0]
    except (OSError, IndexError, subprocess.TimeoutExpired) as error:
        raise Refused(f"the host gave no version ({type(error).__name__})") from error


def find_claude(given):
    path = given or shutil.which("claude")
    if not path:
        raise Refused("claude was not found. Pass --claude.")
    if path.lower().endswith((".cmd", ".bat")):
        raise Refused("a batch file would mangle the prompts. Pass --claude with the program.")
    return [path]


# --- the case folder ---------------------------------------------------------

def _is_link(path):
    info = os.lstat(path)
    reparse = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISLNK(info.st_mode) or bool(reparse)


def _check_source(path):
    name = path.name.lower()
    if _is_link(path):
        raise Refused(f"a link in sources: {path.name}")
    if name.startswith(".") or name in INSTRUCTION_NAMES:
        raise Refused(f"a hidden file or an instruction file in sources: {path.name}")
    if KEY_NAME.search(path.stem if path.is_file() else path.name):
        raise Refused(f"a name in sources that could be an answer key: {path.name}")
    if path.is_dir():
        for child in path.iterdir():
            _check_source(child)


def check_case(case, part):
    """Accept exactly one text file and a folder of sources."""
    if not case.is_dir() or _is_link(case):
        raise Refused(f"not a case folder: {case}")
    wanted = {CASE_FILE[part], "sources"}
    found = {entry.name for entry in case.iterdir()}
    if found != wanted:
        raise Refused(f"the case folder must hold {sorted(wanted)} and nothing else. "
                      f"Extra: {sorted(found - wanted)}. Missing: {sorted(wanted - found)}")
    text, sources = case / CASE_FILE[part], case / "sources"
    if _is_link(text) or not text.is_file() or _is_link(sources) or not sources.is_dir():
        raise Refused("the text file must be a file, and sources must be a folder")
    for child in sources.iterdir():
        _check_source(child)


# --- what a session gets -----------------------------------------------------

def hash_files(files):
    """Hash named bytes together, in the order of their names."""
    return sha256("".join(f"{name}\0{sha256(files[name])}\n" for name in sorted(files)).encode())


def tree_hash(folder, names=("",)):
    """Hash the files under a folder, or only the named files and folders in it."""
    tops = [folder / name for name in names]
    paths = {p for top in tops for p in ([top] if top.is_file() else top.rglob("*")) if p.is_file()}
    return hash_files({path.relative_to(folder).as_posix(): path.read_bytes() for path in paths})


def input_hash(run):
    """Hash what the session was given to work with. A document that it writes beside that does not count."""
    return tree_hash(run["work"], run["inputs"])


def build_plugin(config, spec, folder, freeze):
    """Write a plugin copy that holds only what the arm needs, under a neutral name."""
    parts = {".claude-plugin/plugin.json": json.dumps(config["plugin"], indent=2).encode(),
             "references/confidence.md": read_source(REPO / spec["rules"] / "confidence.md", freeze)}
    for name, source in spec["skills"].items():
        parts[f"skills/{name}/SKILL.md"] = read_source(REPO / source / "SKILL.md", freeze)
    for name, data in parts.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)


def with_claim(arm, claim):
    """Put the claim into the prompts of an arm that asks for one. No other arm takes a claim."""
    asks = any("{claim}" in step["prompt"] for step in arm["steps"])
    if not asks and claim is None:
        return arm
    if not asks or not claim or not claim.strip() or len(claim.splitlines()) != 1:
        raise Refused("an arm that asks for a claim needs one line, and no other arm takes one")
    steps = [{**step, "prompt": step["prompt"].replace("{claim}", claim)} for step in arm["steps"]]
    return {**arm, "steps": steps}


def session_env(isolation):
    drop = tuple(prefix.upper() for prefix in isolation["env_drop_prefixes"])
    env = {name: value for name, value in os.environ.items()
           if not name.upper().startswith(drop)}
    env.update(isolation["env_set"])
    return env


def expected_setup(run, record, kit):
    """What the first event of a step must show. The plugin counts only in a step that loads it."""
    isolation, name = run["config"]["isolation"], run["config"]["plugin"]["name"]
    own = [f"{name}:{skill}" for skill in run["arm"]["plugin"]["skills"]] if kit else []
    return {
        "session": run["session"], "model": record["model"], "host_version": record["host_version"],
        "permission_mode": isolation["permission_mode"],
        "tools": isolation["tools"][str(record["part"])],
        "builtin_plugins": isolation["builtin_plugins"], "kit_name": name,
        "skills": isolation["builtin_skills"] + own, "own_skills": own,
        "work": str(run["work"]), "kit": str(kit) if kit else None,
        "rules_page": str(kit / "references" / "confidence.md") if kit else None}


def build_command(run, record, step, number, kit, left_usd):
    isolation = run["config"]["isolation"]
    tools = ",".join(isolation["tools"][str(record["part"])])
    command = [*run["claude"], "-p", step["prompt"], "--output-format", "stream-json", "--verbose",
               "--model", record["model"], "--effort", record["effort"],
               "--max-budget-usd", str(left_usd), *isolation["args"],
               "--permission-mode", isolation["permission_mode"],
               "--settings", json.dumps(isolation["settings"]),
               "--tools", tools, "--allowedTools", tools,
               "--resume" if number > 1 else "--session-id", run["session"]]
    if len(run["arm"]["steps"]) == 1:
        command.append("--no-session-persistence")
    if kit:
        # Without --add-dir the host refuses to read the rules page in the plugin copy.
        command += ["--plugin-dir", str(kit), "--add-dir", str(kit)]
    return command


# --- one session -------------------------------------------------------------

def stop_process(process):
    """Stop a session that this script started, with its children. Return whether it ended."""
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], timeout=HOST_SECONDS,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(OSError):
        process.kill()
    try:
        process.wait(timeout=HOST_SECONDS)
        return True
    except subprocess.TimeoutExpired:
        return False


def hold(file):
    """Let still_held() see a session that outlives this script. Windows needs no lock for that."""
    if os.name != "nt":
        import fcntl
        fcntl.flock(file, fcntl.LOCK_EX)


def still_held(path):
    """Say whether a session still has its events file open, even one whose runner has died."""
    if os.name == "nt":
        try:
            os.rename(path, path)
        except PermissionError:
            return True
        return False
    import fcntl
    with open(path, "rb") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


def run_process(command, cwd, env, deadline, events_path, errors_path):
    """Run with a closed input. Return the exit code, and whether the time ran out.

    The exit code is None when no time was left to start at all.
    Output goes to files, so a stopped session keeps its events.
    """
    with open(events_path, "wb") as out, open(errors_path, "wb") as errors:
        hold(out)
        if time.monotonic() >= deadline:
            return None, True
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=errors, start_new_session=os.name != "nt")
        try:
            code = process.wait(timeout=max(0, deadline - time.monotonic()))
            return code, time.monotonic() > deadline
        except BaseException as error:
            if not stop_process(process):
                raise StillRunning(f"process {process.pid} could not be stopped") from error
            if isinstance(error, subprocess.TimeoutExpired):
                return process.returncode, True
            raise


class StillRunning(Exception):
    """A session that could not be stopped, so it may still spend."""


def step_state(result, exit_code, timed_out):
    if timed_out:
        return "timeout"
    if result.get("subtype") == "error_max_budget_usd":
        return "over-budget"
    clean = {"subtype": "success", "is_error": False, "terminal_reason": "completed",
             "stop_reason": "end_turn"}
    ended_well = all(result.get(key) == value for key, value in clean.items())
    return "ok" if ended_well and exit_code == 0 else "failed"


def total_cost(result, before):
    """Return what the conversation has cost so far, or None when the host did not say.

    A resumed session reports the cost of the whole conversation, so the total never falls.
    """
    cost = result.get("total_cost_usd")
    # A Boolean is a number in Python, and it is no cost.
    known = type(cost) in (int, float) and math.isfinite(cost) and cost >= before
    return cost if known else None


def read_cost(events, session, before):
    """Return the total so far, or None when it is not certain, and the least that was spent.

    A total is certain when every line could be read, and every result belongs to this conversation and
    gives the same plain number. What was lost could be a higher total.
    """
    results = [event for event in (event.get(CUT, event) for event in events) if event.get("type") == "result"]
    totals = {total_cost(result, before) for result in results}
    least = max([before, *(totals - {None})])
    whole = all("type" in event for event in events)
    certain = whole and totals == {least} and all(result.get("session_id") == session for result in results)
    return (least if certain else None), least


def count_tokens(result):
    """Read the usage of the whole conversation from a result. None means unknown."""
    if not result.get("modelUsage"):
        return None
    names = {"input": "inputTokens", "output": "outputTokens",
             "cache_read": "cacheReadInputTokens", "cache_write": "cacheCreationInputTokens"}
    used = result["modelUsage"].values()
    return {short: sum(usage.get(key) or 0 for usage in used) for short, key in names.items()}


# --- the document ------------------------------------------------------------

def read_document(path):
    """Return the exact bytes of a document, or None when it is missing or blank."""
    if not path.is_file() or _is_link(path):
        return None
    data = path.read_bytes()
    return data if data.decode("utf-8", errors="replace").strip() else None


def keeps_text(draft, copy):
    """Say whether a copy is the draft plus what the annotate skill adds: marks and a last section.

    A mark that stands alone brings its own blank lines, so any number of line ends may replace it.
    """
    mark = r"\[C\d+: [A-Za-z ]+(?:, look here)?\]"
    cut = max(copy.rfind(f"\n## Claims and evidence{end}\n") for end in ("", " (ratings)"))
    body = (copy[:cut] if cut >= 0 else copy).rstrip("\n")
    pieces = re.split(rf"\n*^[ \t]*{mark}[ \t]*$\n*", body, flags=re.M)
    wanted = r"\n+".join(re.escape(re.sub(rf" {mark}", "", piece)) for piece in pieces if piece)
    return bool(re.fullmatch(wanted, draft.rstrip("\n")))


def compare_draft(draft, now, copy):
    """Return two separate facts: whether the original changed, and whether the copy keeps its text.

    The first compares every byte. The second takes both kinds of line end as the same.
    """
    before, after = (data.decode("utf-8", errors="replace").replace("\r\n", "\n") for data in (draft, copy))
    return {"original_changed": now != draft, "copy_keeps_text": keeps_text(before, after)}


def names_found(text, terms):
    """Terms in the output that could tell a grader which arm it came from."""
    found = []
    for term in terms:
        left = r"(?<![\w-])" if term[0].isalnum() else ""
        right = r"(?![\w-])" if term[-1].isalnum() else ""
        if re.search(left + re.escape(term) + right, text, re.I):
            found.append(term)
    return found


# --- the record --------------------------------------------------------------

def save_record(run, record):
    """Replace the record in one move, so that a reader never sees half of it."""
    target = run["index"] / f"{record['id']}.json"
    fresh = target.with_suffix(".tmp")
    fresh.write_text(json.dumps(record, indent=2), encoding="utf-8")
    for pause in (0.1, 0.5, 2, None):
        try:
            return os.replace(fresh, target)
        except PermissionError:
            # On Windows another program can hold the file open for a moment.
            if pause is None:
                raise
            time.sleep(pause)


def slot_name(case, arm, number):
    return sha256(f"{case}\0{arm}\0{number}".encode())[:32]


def saved_attempts(index):
    """Return what the saved list of a batch still tells: the run and the slot of each attempt, by the name of its claim.

    A row counts only if its case, arm and run number give the name of its claim again. So a list that is missing,
    old or damaged tells less, and nothing false.
    """
    known = {}
    with contextlib.suppress(OSError, csv.Error):
        # It is read in one go, because on Windows an open list could not be replaced.
        text = (index / "attempts.csv").read_bytes().decode("utf-8", errors="replace")
        for row in csv.DictReader(io.StringIO(text, newline="")):
            with contextlib.suppress(KeyError, TypeError, ValueError):
                key = row["case"], row["arm"], int(row["run"])
                if row["claim"] == f"{slot_name(*key)}.{int(row['attempt'])}":
                    known[row["claim"]] = row["id"], key
    return known


def last_attempt(index, slot):
    """Return the highest number of an attempt that a claim, a settlement, a record or the saved list still shows, or 0."""
    names = [*(path.name for path in (index / "claims").iterdir()), *saved_attempts(index)]
    for path in index.glob("*.json"):
        # A record that cannot be read tells nothing. One that is being replaced has its claim.
        with contextlib.suppress(OSError, KeyError, TypeError, ValueError):
            record = json.loads(path.read_bytes())
            names.append(f"{record['slot']}.{record['attempt']}")
    found = (re.fullmatch(rf"{slot}\.(\d+)(\..*)?", name) for name in names)
    return max((int(one[1]) for one in found if one), default=0)


def claim_slot(index, slot, run_id, repeat):
    """Take the next attempt of a slot, above all that still show. Refuse a second one unless the caller asks for it.

    A gap below them is a lost claim, and its number is not free. Each claim is a new file, so two runners never
    share a number.
    """
    claims = index / "claims"
    claims.mkdir(exist_ok=True)
    for attempt in itertools.count(last_attempt(index, slot) + 1):
        if attempt > 1 and not repeat:
            raise Refused("this case, arm and run number already has a record, or a trace of one. "
                          "Pass --repeat to run it again.")
        with contextlib.suppress(FileExistsError), open(claims / f"{slot}.{attempt}", "x", encoding="ascii") as file:
            file.write(run_id)
            return attempt


# --- one run -----------------------------------------------------------------

def run_step(run, record, step, number, deadline, spent):
    """Run one invocation, judge it, and write what it showed into the record."""
    kit = run["kit"] if "skill" in step else None
    events_path = run["index"] / f"{record['id']}.step{number}.events.jsonl"
    command = build_command(run, record, step, number, kit, record["limit_usd"] - spent)
    # Until this step ends, the record must not look like that of a finished run.
    record.update(state="started", cost_usd=None, cost_at_least_usd=spent)
    save_record(run, record)
    code, timed_out = run_process(command, run["work"], run["env"], deadline, events_path,
                                  events_path.with_name(f"{record['id']}.step{number}.stderr.txt"))
    events, broken = read_stream(events_path.read_bytes())
    result = last_result(events)
    state, (cost, least) = step_state(result, code, timed_out), read_cost(events, run["session"], spent)
    if code is None:
        # Nothing was launched, so nothing was spent.
        cost, record["error"] = spent, f"step {number} did not start: no time was left"
    try:
        seen = review(events, broken, expected_setup(run, record, kit), finished=state == "ok")
    except Exception as error:
        why = f"the judge broke: {type(error).__name__}: {error}"[:500]
        seen = {"reasons": [why], "refused": [], "skills": [], "unknown": []}
    reasons = seen["reasons"]
    if state == "ok" and cost is None:
        reasons.append("the result gives no usable cost")
    if input_hash(run) != record["case_sha256"]:
        reasons.append("the session changed its inputs")
    if run["kit"] and tree_hash(run["kit"]) != record["plugin_sha256"]:
        reasons.append("the session changed the plugin copy")
    record["steps"].append({
        "state": state, "void": bool(reasons), "skill": step.get("skill"), "exit_code": code,
        "subtype": result.get("subtype"), "terminal_reason": result.get("terminal_reason"),
        "stop_reason": result.get("stop_reason"), "turns": result.get("num_turns"),
        "total_cost_usd": cost})
    record.update(state=state, void=record["void"] or bool(reasons),
                  void_reasons=record["void_reasons"] + reasons,
                  refused_calls=record["refused_calls"] + seen["refused"],
                  skills_called=record["skills_called"] + seen["skills"],
                  unknown_skills=record["unknown_skills"] + seen["unknown"],
                  cost_usd=cost, cost_at_least_usd=least, tokens=count_tokens(result))
    return result


def why_not_start(record, document):
    """Return the state and the reason that keep a step from starting, or None."""
    if record["cost_at_least_usd"] >= record["limit_usd"]:
        return "over-budget", "no money was left"
    if document and document.exists():
        return "failed", "its document was already there"
    return None


def run_steps(run, record):
    """Run the arm's prompts in one conversation. Return the bytes for the grader, or None.

    A step starts only when everything before it was sound, and one limit and one clock cover all.
    """
    deadline = time.monotonic() + record["timeout_seconds"]
    draft = output = None
    for number, step in enumerate(run["arm"]["steps"], 1):
        document = run["work"] / step["makes"] if "makes" in step else None
        trouble = why_not_start(record, document)
        if trouble:
            record.update(state=trouble[0], error=f"step {number} did not start: {trouble[1]}")
            return output
        draft = output
        reply = run_step(run, record, step, number, deadline, record["cost_at_least_usd"]).get("result")
        is_text = isinstance(reply, str)
        if document:
            output = read_document(document)
        else:
            output = reply.replace("\r\n", "\n").encode("utf-8") if is_text and reply.strip() else None
        # The judge has already refused a reply that is no text.
        if record["state"] == "ok" and output is None and (document or is_text):
            record.update(state="no-output", error=f"step {number} left no {step.get('makes', 'reply')}")
        if draft and output:
            now = read_document(run["work"] / run["arm"]["steps"][number - 2]["makes"])
            record["draft"] = compare_draft(draft, now, output)
        if record["state"] != "ok" or record["void"]:
            return output
        if number < len(run["arm"]["steps"]):
            (run["index"] / f"{record['id']}.draft.md").write_bytes(output)
    return output


def save_output(run, record, output):
    """Save the output for the grader, or beside the record when it must not be graded."""
    if output is None:
        return
    if record["state"] == "ok" and not record["void"]:
        terms = run["config"]["unblinding_terms"]
        record["names_found"] = names_found(output.decode("utf-8", errors="replace"), terms)
        (run["outputs"] / f"{record['id']}.md").write_bytes(output)
        record["output"] = f"outputs/{record['id']}.md"
    else:
        (run["index"] / f"{record['id']}.rejected.md").write_bytes(output)


def list_files(run, record):
    """Hash every file that a run left, so that a restart can see whether one is missing or changed."""
    found = [path for folder in (run["index"], run["outputs"]) for path in folder.glob(f"{record['id']}.*")
             if path.suffix not in (".json", ".tmp")]
    return {path.relative_to(run["index"].parent).as_posix(): sha256(path.read_bytes()) for path in sorted(found)}


def carry_out(run, record, accepted, repeat):
    """Run the session part, unless something differs from what the caller accepted.

    Whatever breaks from the first session on ends up in the record.
    """
    differ = [name for name, value in accepted.items() if record[name] != value]
    if differ:
        raise Refused(f"{', '.join(differ)} of {record['case']}: this changed after it was accepted")
    for folder in (run["outputs"], run["index"]):
        folder.mkdir(parents=True, exist_ok=True)
    record["attempt"] = claim_slot(run["index"], record["slot"], record["id"], repeat)
    began = time.monotonic()
    save_record(run, record)
    try:
        save_output(run, record, run_steps(run, record))
        record["files"] = list_files(run, record)
    except BaseException as error:
        record.update(state="failed", output=None, error=f"{type(error).__name__}: {error}"[:500])
        if isinstance(error, StillRunning):
            record.update(state="timeout", left_running=True)
        if not isinstance(error, Exception):
            raise
    finally:
        record["over_limit_usd"] = round(max(0.0, record["cost_at_least_usd"] - record["limit_usd"]), 6)
        record["seconds"] = round(time.monotonic() - began, 1)
        save_record(run, record)
    return record


def new_record(run, config_bytes, version, case, arm_name, number, settings, freeze):
    """Describe the run before it starts. The README explains each field."""
    run_id, part = uuid.uuid4().hex, run["arm"]["part"]
    return {
        "id": run_id, "slot": slot_name(case, arm_name, number), "attempt": None,
        "case": case, "arm": arm_name, "part": part, "run": number,
        "state": "started", "error": None, "void": False, "void_reasons": [], "output": None,
        "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds": None,
        **settings, "effort": run["config"]["effort"],
        "cost_usd": None, "cost_at_least_usd": 0.0, "over_limit_usd": None, "tokens": None,
        "steps": [], "refused_calls": [], "skills_called": [], "unknown_skills": [],
        "draft": None, "names_found": [], "files": {},
        # A process of this run has the session in its command line, and it works in the first folder.
        "session": run["session"], "folders": run["folders"], "left_running": False, "host_version": version,
        "config_sha256": sha256(config_bytes), "runner_sha256": RUNNER_FILES,
        "plugin_sha256": tree_hash(run["kit"]) if run["kit"] else None,
        "case_sha256": input_hash(run),
        "claim_sha256": None, "frozen_sha256": freeze["sha256"] if freeze else None}


def choose_settings(config, given, freeze):
    """Take the settings from arms.json, unless the caller replaces one outside a freeze."""
    replaced = {name: value for name, value in given.items() if value is not None}
    if freeze and replaced:
        raise Refused(f"a frozen run takes no other {', '.join(sorted(replaced))}")
    settings = {name: replaced.get(name, config[name]) for name in given}
    for name in ("limit_usd", "timeout_seconds"):
        if not 0 < settings[name] < math.inf:
            raise Refused(f"{name} must be a number above zero")
    return settings


def run_case(case, arm_name, number, out, limit=None, *, claude=None, model=None, timeout=None,
             repeat=False, frozen=None, claim=None, accepted=None):
    """Run one case in one arm, and return its record. Raise Refused when nothing was run.

    `claim` is for the arms that ask for one. The record keeps its hash, and never its words.
    `accepted` gives values that the record must show before a session starts, such as `case_sha256`.
    """
    freeze = load_freeze(frozen) if frozen else None
    config_bytes = read_source(CONFIG, freeze)
    config = json.loads(config_bytes)
    if arm_name not in config["arms"]:
        raise Refused(f"unknown arm. Arms: {', '.join(config['arms'])}")
    settings = choose_settings(
        config, {"model": model, "limit_usd": limit, "timeout_seconds": timeout}, freeze)
    arm, case, out = with_claim(config["arms"][arm_name], claim), Path(case).absolute(), Path(out).resolve()
    check_case(case, arm["part"])
    if Path(tempfile.gettempdir()).resolve().is_relative_to(REPO) or out.is_relative_to(case.resolve()):
        raise Refused("the temporary folder or the output folder is in the wrong place")
    with tempfile.TemporaryDirectory(prefix="w-", ignore_cleanup_errors=True) as work, \
            tempfile.TemporaryDirectory(prefix="p-", ignore_cleanup_errors=True) as kit:
        run = {"config": config, "arm": arm, "claude": claude or find_claude(None),
               "session": str(uuid.uuid4()), "env": session_env(config["isolation"]),
               "work": Path(work).resolve(), "kit": Path(kit).resolve() if "plugin" in arm else None,
               "folders": [str(Path(folder).resolve()) for folder in (work, kit)],
               "inputs": (CASE_FILE[arm["part"]], "sources"),
               "outputs": out / "outputs", "index": out / "index"}
        shutil.copytree(case, run["work"], dirs_exist_ok=True)
        if run["kit"]:
            build_plugin(config, arm["plugin"], run["kit"], freeze)
        version = host_version(run["claude"])
        if freeze and version != freeze["host_version"]:
            raise Refused(f"the host is {version}, not {freeze['host_version']}")
        record = new_record(run, config_bytes, version, case.name, arm_name, number, settings, freeze)
        record["claim_sha256"] = sha256(claim.encode("utf-8")) if claim else None
        return carry_out(run, record, accepted or {}, repeat)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case")
    parser.add_argument("arm")
    parser.add_argument("run", type=int)
    parser.add_argument("out")
    parser.add_argument("--frozen", help="a freeze file. The run is refused if anything differs from it")
    parser.add_argument("--limit", type=float, help="dollars for the whole run, for a trial")
    parser.add_argument("--timeout", type=float, help="seconds for the whole run, for a trial")
    parser.add_argument("--model", help="the full name of another model, for a trial")
    parser.add_argument("--claude", help="path of the claude program")
    parser.add_argument("--repeat", action="store_true", help="run again what already has a record")
    args = parser.parse_args(argv)
    try:
        record = run_case(args.case, args.arm, args.run, args.out, args.limit,
                          claude=find_claude(args.claude), model=args.model, timeout=args.timeout,
                          repeat=args.repeat, frozen=args.frozen)
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 1
    except Exception:
        traceback.print_exc()
        return 4
    print(f"{record['id']} state={record['state']} void={record['void']} "
          f"cost={record['cost_usd']} seconds={record['seconds']}")
    return 0 if record["output"] else 3


if __name__ == "__main__":
    sys.exit(main())
