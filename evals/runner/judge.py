"""Decide from a session's event stream whether its run may be graded.

One rule covers everything: what the judge does not understand keeps the run out of grading,
and the reason is recorded.
"""
import contextlib
import json
import os
import re

KNOWN_EVENTS = {
    ("system", "init"), ("system", "thinking_tokens"), ("system", "permission_denied"),
    # The host repeats a request that failed. The event holds no tool call.
    ("system", "api_retry"),
    ("rate_limit_event", None), ("assistant", None), ("user", None)}
TEXT_BLOCKS = {"text", "thinking", "redacted_thinking"}
WILDCARD = re.compile(r"[*?\[]")
MISSHAPEN = (AttributeError, KeyError, TypeError, ValueError)


class Unclear(Exception):
    """A call that cannot be shown to stay within what the arm may do."""


# --- the stream --------------------------------------------------------------

# What a line without its end holds stands under this key. No line of JSON can have it, because it is no text.
CUT = 0


def _read_line(line):
    """Return the event in a line, or None when it cannot be read."""
    try:
        event = json.loads(line.decode("utf-8"))
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def read_stream(raw):
    """Return the events, and what is wrong with the lines that hold them.

    A line that cannot be read leaves an empty event in its place. A last line without its end is kept
    under CUT. Only read_cost() and _last_answers() look there. So it can show a total, or that the host knew
    no such skill, and it cannot end a session.
    """
    lines = raw.split(b"\n")
    rest = lines.pop()
    events, broken = [], []
    for number, line in enumerate(lines, 1):
        event = _read_line(line)
        if event is None:
            broken.append(f"line {number} of the events cannot be read")
        events.append(event or {})
    if rest:
        events.append({CUT: _read_line(rest) or {}})
        broken.append("the events end in half a line")
    return events, broken


def last_result(events):
    return next((e for e in reversed(events) if e.get("type") == "result"), {})


# --- paths -------------------------------------------------------------------

def real(path):
    return os.path.normcase(os.path.realpath(path))


def _literal(raw):
    """Return a path as the system reads it, or refuse one that the system would rewrite."""
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw or raw.startswith("~"):
        raise Unclear(f"no usable path: {raw!r}")
    if os.name != "nt":
        return raw
    drive = re.match(r"/([A-Za-z])(?=/|$)", raw)
    if drive:
        raw = f"{drive[1]}:{raw[2:] or '/'}"
    if raw.startswith(("/", "\\")):
        raise Unclear(f"a path that is not on a local drive: {raw}")
    for part in re.split(r"[\\/]", raw):
        if part not in (".", "..") and part != part.rstrip(". "):
            raise Unclear(f"a name that Windows would rewrite: {raw}")
    return raw


def _expand(pattern):
    """Return every spelling of a pattern that holds {a,b} groups."""
    group = re.search(r"\{([^{}]*)\}", pattern)
    if not group:
        return [pattern]
    before, after = pattern[:group.start()], pattern[group.end():]
    return [text for option in group[1].split(",") for text in _expand(before + option + after)]


class Folders:
    """The folders that a step may use."""

    def __init__(self, work, kit=None):
        self.work = real(work)
        self.roots = [self.work] + ([real(kit)] if kit else [])

    def check(self, raw, base=None):
        """Return the real path of a literal one, or raise Unclear when it lies outside."""
        path = real(os.path.join(base or self.work, _literal(raw)))
        if not any(path == root or path.startswith(root + os.sep) for root in self.roots):
            raise Unclear(f"a path outside the allowed folders: {raw}")
        return path

    def check_pattern(self, pattern, base):
        """A wildcard stands for any name below its folder, so nothing after it may climb."""
        for text in _expand(pattern):
            parts = re.split(r"[\\/]", text)
            fixed = next((n for n, part in enumerate(parts) if WILDCARD.search(part)), len(parts))
            if any(part.startswith("..") and not part.strip(". ") for part in parts[fixed:]):
                raise Unclear(f"a pattern that can leave its folder: {pattern}")
            if fixed:
                self.check("/".join(parts[:fixed]) + "/", base)


# --- the first event ---------------------------------------------------------

def _setup_faults(init, want):
    """Name everything in a first event that differs from what the step expects."""
    kit = [real(want["kit"])] if want["kit"] else []
    expected = {
        "model": want["model"], "permission mode": want["permission_mode"],
        "host version": want["host_version"], "output style": "default", "MCP servers": [],
        "tools": sorted(want["tools"]), "skills": sorted(want["skills"]),
        "plugins": sorted([[name, "builtin"] for name in want["builtin_plugins"]]
                          + [[want["kit_name"], path] for path in kit]),
        "working folder": real(want["work"]), "extra folders": kit}
    found = {
        "model": init["model"], "permission mode": init["permissionMode"],
        "host version": init["claude_code_version"], "output style": init["output_style"],
        "MCP servers": init["mcp_servers"],
        "tools": sorted(init["tools"]), "skills": sorted(init["skills"]),
        "plugins": sorted([p["name"], p["path"] if p["path"] == "builtin" else real(p["path"])]
                          for p in init["plugins"]),
        "working folder": real(init["cwd"]),
        "extra folders": [real(path) for path in init["additional_directories"]]}
    return [f"the session did not start as expected, {name}: {found[name]!r}"[:500]
            for name in expected if found[name] != expected[name]]


# --- the calls ---------------------------------------------------------------

def _is_first(event):
    return (event.get("type"), event.get("subtype")) == ("system", "init")


def _collect(event, want, calls, answers, denied):
    """Sort one event into the calls, the answers and the refusals. Return its faults."""
    if event["type"] != "result" and (event["type"], event.get("subtype")) not in KNOWN_EVENTS:
        raise ValueError("an unknown kind")
    if event.get("subtype") == "success" and not isinstance(event["result"], str):
        raise TypeError("a reply that is no text")
    faults = [] if event["session_id"] == want["session"] else ["an event of another conversation"]
    if event.get("subtype") == "init":
        faults += _setup_faults(event, want)
    if event.get("subtype") == "permission_denied":
        denied.add(event["tool_use_id"])
    if event["type"] not in ("assistant", "user"):
        return faults
    if event.get("parent_tool_use_id") is not None:
        raise ValueError("work by another agent")
    for block in event["message"]["content"]:
        if event["type"] == "assistant" and block["type"] == "tool_use":
            if block["id"] in calls:
                faults.append("two calls share an id")
            calls[block["id"]] = (block["name"], block["input"])
        elif event["type"] == "user" and block["type"] == "tool_result":
            ident = block["tool_use_id"]
            if ident not in calls or ident in answers:
                faults.append("an answer that belongs to no open call")
            answers[ident] = {
                "error": bool(block.get("is_error")), "returned": event.get("tool_use_result"),
                # The words can excuse a call, so they must come from an answer without a fault.
                "text": None if faults else block.get("content"),
                "not_run": any(meta["id"] == ident and meta.get("non_execution_kind")
                               for meta in event.get("tool_result_meta") or [])}
        elif block["type"] not in TEXT_BLOCKS:
            raise ValueError("an unknown kind of block")
    return faults


def _last_answers(events, want, calls, answers):
    """Return the answers in a last line without its end, to calls that have none yet.

    They pass the same checks as any other answer. The caller keeps them apart, so that they change nothing else.
    """
    found = dict(answers)
    for event in events:
        if CUT in event:
            with contextlib.suppress(*MISSHAPEN):
                _collect(event[CUT], want, dict(calls), found, set())
    return {ident: answer for ident, answer in found.items() if ident not in answers}


def _returned_paths(value):
    """Yield the paths that a tool reported back."""
    if isinstance(value, list):
        value = dict(enumerate(value))
    for key, item in value.items() if isinstance(value, dict) else ():
        if key == "filePath":
            yield item
        elif key == "filenames":
            yield from item if isinstance(item, list) else [item]
        else:
            yield from _returned_paths(item)


def _is_unknown(skill, answer):
    """Say whether the host knew no such skill, so that nothing ran. Only its own exact words prove that."""
    return answer["error"] and answer["text"] == f"<tool_use_error>Unknown skill: {skill}</tool_use_error>"


def _check_call(name, given, returned, folders, want):
    """Raise Unclear unless the call stayed inside. Return the real paths that it reported."""
    if name == "Skill":
        if given["skill"] not in want["own_skills"]:
            raise Unclear(f"a skill that this step does not have: {given['skill']}")
    elif name in ("Read", "Write"):
        folders.check(given["file_path"])
    elif name == "Glob":
        folders.check_pattern(given["pattern"], folders.check(given.get("path") or "."))
    elif name == "Grep":
        if not isinstance(given["pattern"], str):
            raise TypeError("no search text")
        base = folders.check(given.get("path") or ".")
        if given.get("glob"):
            folders.check_pattern(given["glob"], base)
    else:
        raise Unclear("a tool that the judge cannot read")
    return {folders.check(path) for path in _returned_paths(returned)}


def _completion_faults(events, calls, answers, want):
    """Name what a finished stream lacks."""
    faults = []
    firsts = [n for n, e in enumerate(events) if _is_first(e)]
    results = [n for n, e in enumerate(events) if e.get("type") == "result"]
    if firsts != [0]:
        faults.append("the stream does not begin with its only first event")
    if results != [len(events) - 1]:
        faults.append("the stream does not end with its only result")
    if set(calls) - set(answers):
        faults.append("a call without its answer")
    if set(last_result(events).get("modelUsage") or {}) != {want["model"]}:
        faults.append("the usage does not name the expected model alone")
    return faults


def review(events, broken, want, finished):
    """Judge one invocation.

    `want` holds what this step expects. `finished` is False for a session that was stopped or
    that failed, and its stream may then be incomplete. Return the reasons that keep the run out
    of grading, the names of the refused calls, the skills called, and the skills that the host did not know.

    A call of a skill is certain when everything up to it is in order, from the first event on. A result
    ends that, and so does a second first event. What breaks later cannot undo a call. Only the host's
    answer that it knows no such skill can, even if the stream stops right before the end of that line.
    """
    folders = Folders(want["work"], want["kit"])
    reasons, refused, skills, unknown, was_read = [], [], [], [], set()
    calls, answers, denied = {}, {}, set()
    # A stopped session often ends in half a line, so that alone gives no reason here. `broken` names it.
    whole = [event for event in events if CUT not in event]
    in_order = bool(whole) and _is_first(whole[0])
    for place, event in enumerate(whole):
        known = len(calls)
        try:
            faults = _collect(event, want, calls, answers, denied)
        except MISSHAPEN:
            faults = [f"an event that is not understood: {event.get('type')}/{event.get('subtype')}"]
        reasons += faults
        ended = event.get("type") == "result" or place > 0 and _is_first(event)
        in_order = in_order and not faults and not ended
        skills += [(ident, str(given.get("skill"))) for ident, (name, given) in list(calls.items())[known:]
                   if in_order and name == "Skill" and isinstance(given, dict)]
    late = _last_answers(events, want, calls, answers)
    for ident, (name, given) in calls.items():
        answer = answers.get(ident, {"error": False, "returned": None, "text": None, "not_run": False})
        if name not in want["tools"]:
            reasons.append(f"a tool that the arm does not have: {name}")
            continue
        # An error alone proves nothing, because it can follow a read.
        if answer["error"] and answer["not_run"] and ident in denied:
            refused.append(name)
            # A refusal excuses where a call wanted to go. The name of a skill is still checked.
            if name != "Skill":
                continue
        try:
            if name == "Skill" and _is_unknown(given["skill"], late.get(ident, answer)):
                unknown.append((ident, str(given["skill"])))
                continue
            paths = _check_call(name, given, answer["returned"], folders, want)
            # A search can list a file without reading it.
            was_read |= paths if name == "Read" and not answer["error"] else set()
        except Unclear as why:
            reasons.append(f"{name}: {why}"[:500])
        except MISSHAPEN:
            reasons.append(f"a call that is not understood: {name}")
    if finished:
        reasons += broken + _completion_faults(whole, calls, answers, want)
        if want["kit"] and real(want["rules_page"]) not in was_read:
            reasons.append("the rules page was not read")
    return {"reasons": list(dict.fromkeys(reasons)), "refused": refused,
            "skills": [call[1] for call in skills if call not in unknown], "unknown": [name for _, name in unknown]}
