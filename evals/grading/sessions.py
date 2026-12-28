"""Start one judging session, give it a message, and read from its events and its log what happened.

The message goes through the standard input, which ends after it. The session opens no file and calls no tool.
What this script does not understand in the events counts as a tool call.
Nothing here opens a sign-in file. Of the Codex home folder, only the log of the session itself is read.
"""
import contextlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402
from rules import HERE, Refused, sha256  # noqa: E402
from judge import last_result, read_stream, review  # noqa: E402
from run_case import find_claude, host_version, session_env, step_state, stop_process, total_cost  # noqa: E402

SETTINGS = HERE / "grader.json"
# How a session ended.
ANSWERED, FAILED, OUTSIDE = "answered", "failed", "outside"

# The items of an event stream that are no tool call.
QUIET_ITEMS = {"agent_message", "reasoning", "error"}
QUIET_EVENTS = {"thread.started", "turn.started", "turn.completed", "turn.failed", "error"}
# The parts of a session's log that come from the host itself, by the names that the log gives.
HOST_PARTS = {"model.base_instructions", "permissions.instructions", "tools.deferred_namespaces",
              "environments.environment_context"}


# --- the message -------------------------------------------------------------

def build_message(instructions, texts, make_code=lambda: secrets.token_hex(8)):
    """Put the texts behind the instructions, each between two marker lines with one new random code."""
    everything, code = instructions + "".join(texts.values()), make_code()
    while code in everything:
        code = make_code()
    blocks = [f"BEGIN {name} {code}\n{text.rstrip(chr(10))}\nEND {name} {code}\n" for name, text in texts.items()]
    return "\n".join([instructions.rstrip("\n") + "\n", *blocks])


# --- one process -------------------------------------------------------------

def feed(pipe, data):
    """Write the message into the pipe and close it. A session that ends early breaks it, and its events show that."""
    with contextlib.suppress(OSError), pipe:
        pipe.write(data)


def run_process(command, message, room, env, seconds, events_path):
    """Run a session in an empty folder. Return its exit code, and whether the time ran out.

    Codex on Windows reads its message from a pipe only, and not from a file.
    """
    with open(events_path, "wb") as out, open(events_path.with_suffix(".stderr.txt"), "wb") as errors:
        process = subprocess.Popen(command, cwd=room, env=env, stdin=subprocess.PIPE, stdout=out, stderr=errors,
                                   start_new_session=os.name != "nt")
        # A thread writes, because a session that never reads would hold the writer beyond the time limit.
        threading.Thread(target=feed, args=(process.stdin, message.encode("utf-8")), daemon=True).start()
        try:
            return process.wait(timeout=seconds), False
        except BaseException as error:
            if not stop_process(process):
                raise Refused("a judging session could not be stopped. End it by hand") from error
            if isinstance(error, subprocess.TimeoutExpired):
                return process.returncode, True
            raise


@contextlib.contextmanager
def empty_room(path):
    """Give a session its empty working folder. A conversation keeps one folder, and it brings the path."""
    room = Path(path) if path else Path(tempfile.mkdtemp(prefix="r-"))
    room.mkdir(exist_ok=True)
    if any(room.iterdir()):
        raise Refused("the folder of a judging session is not empty")
    try:
        yield room.resolve()
    finally:
        if not path:
            shutil.rmtree(room, ignore_errors=True)


# --- Codex -------------------------------------------------------------------

def read_codex_events(raw):
    """Return what the event stream shows: the thread, the last answer, the usage, tool calls and the end."""
    events, broken = read_stream(raw)
    seen = {"thread": None, "text": None, "usage": None, "tools": bool(broken), "ended": False, "trouble": False}
    for event in events:
        kind, item = event.get("type"), event.get("item") if isinstance(event.get("item"), dict) else None
        if kind == "thread.started":
            seen["thread"] = event.get("thread_id")
        elif kind == "turn.completed":
            seen.update(ended=True, usage=event.get("usage"))
        elif kind == "turn.failed":
            seen["trouble"] = True
        elif str(kind).startswith("item.") and item:
            if item.get("type") not in QUIET_ITEMS:
                seen["tools"] = True
            elif item["type"] == "agent_message" and kind == "item.completed" and item.get("phase") != "commentary":
                seen["text"] = item.get("text")
        elif kind not in QUIET_EVENTS:
            seen["tools"] = True
    return seen


def find_log(home, thread):
    """Find the host's own log of a session by the id of its thread."""
    logs = list((home / "sessions").rglob(f"*{thread}*.jsonl")) if thread and re.fullmatch(r"[\w-]+", thread) else []
    return logs[0] if len(logs) == 1 else None


def print_of(message):
    """The hash by which a message is found again in a log. A host may cut the blank ends."""
    return sha256(message.strip().encode("utf-8"))


def read_codex_log(lines, ours, home):
    """Name everything in a session's log that is neither the host's own nor one of our messages.

    `ours` holds the hashes of our messages. Return those names, and whether the log shows a tool call.
    No text of an instruction is returned.
    """
    own_skills = str(home / "skills" / ".system").replace("\\", "/").lower()
    names, tools = set(), False
    for line in lines:
        payload = json.loads(line).get("payload")
        if not isinstance(payload, dict):
            continue
        if "call" in str(payload.get("type")):
            tools = True
        state = payload.get("state")
        if isinstance(state, dict) and isinstance(state.get("agents_md"), dict) and state["agents_md"].get("text"):
            names.add("agents_md.instructions")
        if payload.get("type") != "message" or payload.get("role") == "assistant":
            continue
        about = payload.get("internal_chat_message_metadata_passthrough") or {}
        kinds, parts = about.get("content_item_kinds") or [], payload.get("content") or []
        for number, part in enumerate(parts):
            kind, text = kinds[number] if number < len(kinds) else "unknown", str(part.get("text", ""))
            if kind in HOST_PARTS or print_of(text) in ours:
                continue
            if kind == "host_skills.instructions":
                roots = re.findall(r"^- `r\d+` = `(.+?)`", text, re.M)
                if roots and all(root.replace("\\", "/").lower() == own_skills for root in roots):
                    continue
                kind = "skills outside the host's own"
            names.add(kind)
    return sorted(names), tools


class Codex:
    """The host of the grader. Its settings stand in grader.json. It gives no cost, so it has no limit in dollars."""
    name, limit = "codex", None

    def __init__(self, home=None, program=None):
        self.settings = rules.read_json(SETTINGS)
        found = program or [shutil.which("codex.cmd") or shutil.which("codex")]
        if not found[0]:
            raise Refused("codex was not found")
        self.program = found
        if home and not Path(home).is_dir():
            raise Refused("the separate Codex home folder is missing. This script never makes one")
        self.clean_home = bool(home)
        self.home = Path(home or os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
        self.env = {**os.environ, "CODEX_HOME": str(self.home)} if home else dict(os.environ)
        self.version = self.ask_version()

    def ask_version(self):
        done = subprocess.run([*self.program, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=60, env=self.env)
        version = (done.stdout.split() or ["none"])[-1]
        if version != self.settings["version"]:
            raise Refused(f"codex is {version}, and the settings hold {self.settings['version']}")
        return version

    def about(self):
        """What a record says about the host. It must be the same for all gradings."""
        return {"host": self.name, "version": self.version, "model": self.settings["model"],
                "effort": self.settings["effort"], "separate_home": self.clean_home}

    def command(self, schema_path, room, thread):
        model = ["-m", self.settings["model"], "--effort", self.settings["effort"]]
        rest = ["--output-schema", str(schema_path), "--json"]
        if thread:
            return [*self.program, "exec", "resume", *self.settings["resume_args"], *model, *rest, thread, "-"]
        return [*self.program, "exec", "-C", str(room), *self.settings["start_args"], *model, *rest, "-"]

    def ask(self, message, schema, events_path, thread=None, room=None, earlier=()):
        """Send one message, and return what happened. `earlier` holds the hashes of the messages before it."""
        with tempfile.TemporaryDirectory(prefix="s-") as aside, empty_room(room) as room:
            schema_path = Path(aside) / "schema.json"
            schema_path.write_text(json.dumps(schema), encoding="utf-8")
            began = time.monotonic()
            code, late = run_process(self.command(schema_path, room, thread), message, room, self.env,
                                     self.settings["timeout_seconds"], events_path)
            seconds = round(time.monotonic() - began, 1)
        return self.read(events_path, code, late, seconds, {*earlier, print_of(message)})

    def read(self, events_path, code, late, seconds, ours):
        """Read what a finished session left. `code` is None when the script that started it has died."""
        seen = read_codex_events(events_path.read_bytes())
        log = find_log(self.home, seen["thread"])
        names, tools = (read_codex_log(log.read_text(encoding="utf-8").splitlines(), ours, self.home)
                        if log else (["the host's log was not found"], False))
        # A session that ended with an answer is judged by it. One that the host broke says nothing.
        ended = seen["ended"] and code in (0, None) and not seen["trouble"]
        state = ANSWERED if ended and seen["text"] is not None else FAILED if late or ended else OUTSIDE
        return {"state": state, "timeout": late, "tool_called": seen["tools"] or tools, "not_ours": names,
                "text": seen["text"], "thread": seen["thread"], "seconds": seconds, "exit_code": code,
                "usage": seen["usage"], "cost_usd": None}


# --- Claude Code, in the clean setup of the runner ---------------------------

class Claude:
    """The host for the check of author B's cases. It starts as the runner's sessions do, without any tool."""
    name = "claude"

    def __init__(self, limit_usd, program=None):
        self.config, self.limit = rules.read_json(rules.CONFIG), limit_usd
        self.program = program or find_claude(None)
        self.version = host_version(self.program)
        self.env = session_env(self.config["isolation"])

    def about(self):
        return {"host": self.name, "version": self.version, "model": self.config["model"],
                "effort": self.config["effort"], "separate_home": True}

    def ask(self, message, schema, events_path, thread=None, room=None, earlier=()):
        """Send one message. The schema is checked afterwards, because the host has no such option without a tool."""
        with empty_room(room) as room:
            return self.ask_in(room, message, events_path, thread)

    def read(self, events_path, code, late, seconds, ours):
        """A session whose script died is asked again, because its money and its end are unknown."""
        return {"state": OUTSIDE, "timeout": False, "tool_called": False, "not_ours": [], "text": None, "thread": None,
                "seconds": None, "exit_code": None, "usage": None, "cost_usd": None}

    def ask_in(self, room, message, events_path, thread):
        isolation, session = self.config["isolation"], thread or str(uuid.uuid4())
        command = [*self.program, "-p", "--output-format", "stream-json", "--verbose",
                   "--model", self.config["model"], "--effort", self.config["effort"],
                   "--max-budget-usd", str(self.limit), *isolation["args"],
                   "--permission-mode", isolation["permission_mode"], "--settings", json.dumps(isolation["settings"]),
                   "--tools", "", "--resume" if thread else "--session-id", session]
        began = time.monotonic()
        code, late = run_process(command, message, room, self.env, self.config["timeout_seconds"], events_path)
        events, broken = read_stream(events_path.read_bytes())
        result, builtin = last_result(events), isolation["builtin_skills"]
        # Without the Skill tool the host may list none of its own skills. One that is missing adds nothing to a session.
        listed = [name for name in (events[0].get("skills") if events else None) or [] if name in builtin]
        want = {"session": session, "model": self.config["model"], "host_version": self.version,
                "permission_mode": isolation["permission_mode"], "tools": [], "kit_name": None, "own_skills": [],
                "builtin_plugins": isolation["builtin_plugins"], "skills": listed,
                "work": str(room), "kit": None, "rules_page": None}
        ended = step_state(result, code, late) == "ok"
        try:
            reasons = review(events, broken, want, finished=ended)["reasons"]
        except Exception:
            reasons = ["the judge broke"]
        tool = any(reason.startswith(("a tool that", "Skill:")) for reason in reasons)
        # The reasons of the judge can hold a path, so only their number and sort leave this function.
        other = sorted({reason.split(":")[0].split(",")[0] for reason in reasons} if reasons and not tool else [])
        return {"state": ANSWERED if ended else FAILED if late else OUTSIDE, "timeout": late, "tool_called": tool,
                "not_ours": other, "text": result.get("result"), "thread": session,
                "seconds": round(time.monotonic() - began, 1), "exit_code": code, "usage": result.get("usage"),
                "cost_usd": total_cost(result, 0)}


# --- the first look ----------------------------------------------------------

HARMLESS = "Answer with one JSON object that says that you are ready. Open no file, and use no tool."
READY = {"type": "object", "additionalProperties": False, "required": ["ready"], "properties": {"ready": {"type": "boolean"}}}


def first_look(host, folder, accept, say):
    """Start one harmless session before the first scored one, and see what it received.

    With a separate home folder the start must be clean, unless the maintainer accepts what is left.
    Without one, the record says what was in view. Return that record.
    """
    path = folder / "clean-start.json"
    if path.exists():
        record = rules.read_json(path)
        if record["about"] == host.about():
            return check_start(host, record, accept)
    folder.mkdir(parents=True, exist_ok=True)
    seen = host.ask(HARMLESS, READY, folder / "clean-start.events.jsonl")
    if seen["state"] != ANSWERED or seen["tool_called"]:
        raise Refused("the harmless first session gave no answer, or it called a tool. Its events are kept")
    record = {"about": host.about(), "not_ours": seen["not_ours"], "message_sha256": print_of(HARMLESS)}
    rules.write_json(path, record)
    say("First look: " + ("a clean start." if not record["not_ours"] else "not clean: " + ", ".join(record["not_ours"]) + "."))
    return check_start(host, record, accept)


def check_start(host, record, accept):
    if record["not_ours"] and host.about()["separate_home"] and not accept:
        raise Refused("the session started with something that is not ours: " + ", ".join(record["not_ours"])
                      + ". The maintainer can accept it with --accept-start")
    return record
