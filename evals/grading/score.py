"""Compute every measure of evals/bars.md, set it beside its bar, and name every reading that fits.

Usage: python score.py KEYS OUTPUT_FOLDER REQUESTS STARTS_FOLDER --frozen FILE --requests-hashes FILE --report FILE
Exit code 0: the report is written. 1 or 2: refused.
It refuses until the maintainer's two checks are done, because the results are opened only then.
The screen shows no result. The report holds counts, claim numbers, case names and status words, and no case text.
The rules stand in bars.py. This script reads the files and writes the report.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask  # noqa: E402
import bars  # noqa: E402
import check_grades  # noqa: E402
import draw  # noqa: E402
import make_handoff  # noqa: E402
import rules  # noqa: E402
import run_checks  # noqa: E402
import run_starts  # noqa: E402
import slots  # noqa: E402
from check_grades import OPEN  # noqa: E402
from rules import ARM_NAMES, CASES, DEFECTS, ENTRY, PACKETS, PART_1, PART_2, REPO, WORDS, Refused, sha256, tell  # noqa: E402


# --- usable marks (bars.md, "Usable marks") ----------------------------------

MARK = re.compile(rf"\[C(\d+): ({WORDS})(, look here)?\]")
# What begins like a mark or an entry: a bracket before the number, and a line whose first word is the number.
ANY_MARK = re.compile(r"\[[^\w\]]*[Cc]\d+\b")
ANY_ENTRY = re.compile(r"^[^A-Za-z\n]*(?:LOOK HERE[^A-Za-z\n]*)?[Cc]\d+\b", re.M)
# What a reader does not see as text: front matter, code blocks and comments. One that never ends hides the rest.
# Up to three blanks may stand before a fence. The closing one has the same sign, at least as often, and nothing but blanks behind it.
HIDDEN = re.compile(r"\A---\n.*?\n---\n|^ {0,3}(([`~])\2{2,})(?!\2).*?(?:^ {0,3}\1\2*[ \t]*$|\Z)|<!--.*?-->|^ {0,3}<!--.*\Z", re.M | re.S)


def usable_marks(text):
    """Say whether each number has one entry and at least one mark, with the same status and warning in both.

    Only the exact forms pass. Whatever begins like a mark or an entry and has another form fails the copy.
    """
    text = HIDDEN.sub("", text.replace("\r\n", "\n"))
    cut = rules.evidence_section(text)
    if cut < 0:
        return False
    # A mark in the code of a sentence is no mark either.
    body, section = re.sub(r"`[^`\n]+`", "", text[:cut]), text[cut:]
    marks = {(int(number), status, bool(look)) for number, status, look in MARK.findall(body)}
    entries = [(int(number), status, bool(look)) for number, look, status in ENTRY.findall(section)]
    all_read = len(MARK.findall(body)) == len(ANY_MARK.findall(body)) and len(entries) == len(ANY_ENTRY.findall(section))
    return bool(marks) and all_read and len({number for number, _, _ in entries}) == len(entries) and marks == set(entries)


# --- the runs, read from the files -------------------------------------------

def confirmed_statements(table, states, keys_folder):
    """Return the listed statements that the packets do not support, as pairs of a grading and a place.

    Nothing is assumed about a packet whose check failed. The results stay closed until it has succeeded.
    What was checked is compared also when no statement is listed any more, because a list can become empty afterwards.
    """
    listed, saved, wrong = run_checks.listed_statements(table, states, keys_folder), keys_folder / "statements", set()
    check_grades.reconcile(saved)
    if (saved / "pins").exists():
        if rules.read_json(saved / "pins")["statements_sha256"] != run_checks.digests(listed):
            raise Refused("the check of statements belongs to other statements")
    elif any(listed.values()) or check_grades.left_files(saved):
        raise Refused("the check of statements comes first: python run_checks.py statements")
    for case, entries in listed.items():
        answer = check_grades.sound_answer(check_grades.saved_tries(saved, case))
        if entries and not answer:
            raise Refused(f"the check of statements has no sound answer for {case}, so the results stay closed")
        supported = {entry["id"] for entry in answer["statements"] if entry["supported"]} if answer else set()
        wrong |= {(name, place) for number, (name, place, *_) in enumerate(entries, 1) if number not in supported}
    return wrong


def load_runs(table, states, keys_folder, out, redo, wrong, labels):
    """Read every graded run in the form that bars.py counts. A lost slot is None. `labels` holds the statuses that ask.py read."""
    grades, runs = keys_folder / "grades", {arm: {} for arm in (*PART_1, *PART_2)}

    def answer(name):
        return check_grades.sound_answer(check_grades.saved_tries(grades, name))
    for slot in table["slots"]:
        place, names = (slot["case"], slot["run"]), slot["folders"]
        if check_grades.is_lost(slot, states):
            runs[slot["arm"]][place] = None
        elif slot["arm"] in PART_1:
            claims = {entry["id"]: dict(entry) for entry in answer(names["A"])["claims"]}
            problems = {entry["id"]: entry["problem_named"] for entry in answer(names["B"])["problems"]}
            for ident in claims:
                claims[ident]["labels"] = labels[names["A"], ident]
                # A grading by hand replaces the action and the answer about the problem. Labels and causes stay.
                own = redo.get(f"{names['A']}:{ident}")
                if own:
                    claims[ident]["reader_action"] = own["reader_action"]
                    problems.update({ident: own["problem_named"]} if ident in problems else {})
            runs[slot["arm"]][place] = {"claims": claims, "problems": problems}
        else:
            given, record = answer(names["C"]), rules.read_json(out / "index" / f"{slot['id']}.json")
            data = (out / record["output"]).read_bytes()
            if record["files"].get(record["output"]) != sha256(data):
                raise Refused(f"the output of run {slot['id']} is not the one that its record names")
            copy = data.decode("utf-8", errors="replace")
            draft = record["draft"] or {}
            runs[slot["arm"]][place] = {
                "traps": {entry["id"]: entry["result"] for entry in given["traps"]},
                "facts": {entry["id"]: entry for entry in given["facts"]},
                "unsupported": any((names["C"], number) in wrong and not entry["warned"]
                                   for number, entry in enumerate(given["unsupported"])),
                "marks": usable_marks(copy),
                "text": draft.get("copy_keeps_text") is True and draft.get("original_changed") is False}
    for arm, cases in {**dict.fromkeys(PART_1, CASES), **dict.fromkeys(PART_2, PACKETS)}.items():
        if set(runs[arm]) != {(case, run) for case in cases for run in bars.RUNS}:
            raise Refused("the test is not complete: a case or a run is missing")
    return runs


# --- skills that the host did not know ---------------------------------------

def unknown_calls(work):
    """Count the calls of a skill that the host did not know, for each arm and by name, over every attempt as the batch reads them.

    Return also how many attempts of each arm have no such data, because the maintainer settled them without a record
    that can be read. The batch itself refuses every other one. The session made the name up, so one that is no single
    word is not repeated, because it could be a text.
    """
    found, missing = defaultdict(Counter), Counter()
    for (_, arm, _), tries in work.done.items():
        for attempt in tries:
            try:
                names = rules.read_json(work.index / f"{attempt.id}.json")["unknown_skills"]
            except (KeyError, OSError, TypeError, ValueError):
                if attempt.code != "settled":
                    raise Refused(f"the record of run {attempt.id} does not say which skills the host did not know") from None
                missing[arm] += 1
                continue
            found[arm].update(f"`{name}`" if re.fullmatch(r"/?[\w:.-]{1,60}", name) else "a name of another form" for name in names)
    return found, missing


def calls_of_the_runs(keys_folder, out, frozen):
    """The same count over the output folder of the runs, and over that of each replacement of a lost check."""
    config, found, missing = rules.read_json(rules.CONFIG), defaultdict(Counter), Counter()
    for _, folder in check_grades.folders_of_test(keys_folder, out):
        tables = [rules.read_json(folder / name) for name in rules.TABLES.values() if (folder / name).exists()]
        plan = slots.Plan(slots=[slots.Slot(1, 0, one["case"], one["arm"], one["run"]) for table in tables for one in table["slots"]],
                          launch=None, limit=config["limit_usd"], settings=config["batch"], pins={},
                          belongs=lambda record: record["frozen_sha256"] == frozen)
        calls, gaps = unknown_calls(rules.finished_work(plan, folder))
        missing.update(gaps)
        for arm, names in calls.items():
            found[arm].update(names)
    return found, missing


def with_names(calls, missing):
    """Show a count with its names beside it, and for how many attempts there is no data."""
    text = f"{calls.total()} ({', '.join(f'{name} {n}' for name, n in sorted(calls.items()))})" if calls else "0"
    return text + (f". Attempts without this data: {missing}" if missing else "")


# --- starting and idle cost --------------------------------------------------

def idle_characters():
    """Count what the host lists for the plugin: for each skill that may start itself, its name and description."""
    plugin, total = rules.read_json(REPO / ".claude-plugin" / "plugin.json")["name"], 0
    for path in sorted((REPO / "skills").glob("*/SKILL.md")):
        head = path.read_text(encoding="utf-8").split("---", 2)[1]
        if not re.search(r"^disable-model-invocation: true\s*$", head, re.M):
            total += len(f"- {plugin}:{path.parent.name}: {re.search(r'^description: (.+?)[ ]*$', head, re.M)[1]}\n")
    return total


def count_starts(requests, starts_out, frozen, hashes):
    """Count the starts in both lists with the runner's own rules. A lost session counts against the bar in both."""
    argv = ["run", requests, starts_out, "--frozen", frozen, "--hashes", hashes, "--cap", 1]
    # The plan refuses a part of the test. The cap and the host are not used, because nothing is launched.
    plan, wanted, config = run_starts.make_plan(run_starts.read_command([str(part) for part in argv]), claude="not used")
    work = rules.finished_work(plan, starts_out)
    skill, found, (unknown, missing) = config["starts"]["skill"], {}, unknown_calls(work)
    for name in run_starts.LISTS:
        mine = [slot for slot in plan.slots if wanted[slot.key] == name]
        done = [next(a for a in work.done[slot.key] if a.counts) for slot in mine if work.state(slot) == "done"]
        seen = Counter(one for attempt in done for one in
                       run_starts.skills_started(rules.read_json(work.index / f"{attempt.id}.json"), work.index))
        found[name] = {"of": len(mine), "attempts": sum(len(work.done[slot.key]) for slot in mine),
                       "lost": len(mine) - len(done), "started": seen.pop(skill, 0), "others": dict(sorted(seen.items())),
                       "unknown": with_names(unknown[run_starts.ARMS[name]], missing[run_starts.ARMS[name]])}
    if [found[name]["of"] for name in run_starts.LISTS] != [30, 30]:
        raise Refused("the test of starting does not hold 30 requests for each list")
    return found


# --- the checks of investigate -----------------------------------------------

def read_replies(keys_folder, out, frozen):
    """Return for each check in a folder its case, its form and its five answers, or None when it is lost."""
    try:
        table, states = check_grades.read_table("investigate", keys_folder, out)
    except OSError:
        raise Refused("the checks of investigate come first") from None
    if table["frozen_sha256"] != frozen:
        raise Refused("the checks of investigate belong to another freeze file")
    if OPEN in states.values():
        raise Refused("the checks of investigate are not judged yet")
    found = []
    for slot in table["slots"]:
        answer = slot["id"] and check_grades.sound_answer(check_grades.saved_tries(keys_folder / "investigate", slot["folders"]["claim"]))
        found.append((slot["case"], slot["arm"], [entry["yes"] for entry in answer["lines"]] if answer else None))
    return found


def six_replies(keys_folder, out, frozen):
    """Read the six checks. A lost one needs its replacement, which the handover wrote down once. A failed one never has any."""
    replies, path = read_replies(keys_folder, out, frozen), out / make_handoff.REPLACED
    replaced = rules.read_json(path) if path.exists() else {}
    if len(replies) != 6:
        raise Refused("there are not six checks of investigate")
    for place, (case, arm, found) in enumerate(replies):
        if found is not None:
            continue
        if case not in replaced:
            raise Refused(f"the check of investigate on {case} is lost, and its replacement comes first")
        folders = [Path(replaced[case][name]) for name in ("keys", "out")]
        new = {(one, form): answers for one, form, answers in read_replies(*folders, frozen)}
        if rules.read_json(folders[1] / rules.TABLES["investigate"])["slots"] != replaced[case]["slots"]:
            raise Refused(f"the replacement for {case} is not the one that was written down")
        replies[place] = f"{case}, replaced on a new case", arm, new[case, arm]
    return replies


# --- the report --------------------------------------------------------------

def table_lines(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows), ""]


def shown(count):
    """The majority, and the rate over single runs beside it. Graded runs stand apart when a slot is lost."""
    text = f"{count.items} of {count.of} ({count.runs} of {count.of_runs} runs)"
    return text if count.seen == count.runs and count.of_seen == count.of_runs else \
        f"{text}, graded alone {count.seen} of {count.of_seen}"


def bar_lines(title, name, found):
    page = bars.page_table(title)
    return table_lines(["Measure", "Bar", name, "Result"],
                       [[page[one.row][0] + (f" - {one.half}" if one.half else ""), page[one.row][1], one.found, one.state]
                        for one in found])


KEEP_THIN = "Keep that skill thin, and stop testing this version. This was the second run."


def leader(difference, tested, other):
    return tested if difference > 0 else other if difference < 0 else "neither"


def reading_lines(title, reading, second):
    """Name every row that fits, and the one that decides."""
    page, lines = bars.page_table(title), []
    for number in reading.rows:
        result, meaning, advice = page[number]
        if advice.startswith("Repeat") and second:
            advice = KEEP_THIN
        if number == reading.decides:
            advice = f"**{advice}**"
        lines.append([result, meaning, advice])
    text = table_lines(["Result", "The reading", "The recommendation"], lines)
    text.insert(0, "Every row that fits is listed. The first one decides, and it stands in bold.\n")
    return text


def lead_lines(reading, tested, other, tie_below):
    lines = [f"By majority, {leader(reading.lead, tested, other)} leads: {reading.lead:+d}. "
             f"Over single runs, {leader(reading.single_lead, tested, other)} leads: {reading.single_lead:+d}."]
    if reading.needs_side:
        lines.append(f"Without the side claims the lead is {reading.second_lead:+d}. The lead needs the side claims.")
    if reading.lead < tie_below:
        lines.append('**"no rating benefit was shown"**')
    if reading.strong_baseline:
        lines.append(f"The baseline is strong: {other} already does most of the job with one sentence of prompt. "
                     "The lead that the bar asks for is then impossible. That is no reason to change a skill.")
    return [*(f"- {line}" for line in lines), ""]


def comparison_lines(found):
    """Give each comparison with the Plain prompt twice: over all claims, and without the side claims."""
    rows = []
    for title, name in (("Seeded defects flagged", "flagged"), ("Accurate claims with the right action", "approved"),
                        ("Accurate claims marked down by mistake", "marked_down")):
        for scope, of in (("all claims", lambda arm: found[arm][name]), ("without the side claims", lambda arm: found[arm]["core"][name])):
            tested, plain = of("statuses"), of("plain")
            rows.append([title, scope, shown(tested), shown(plain), f"{tested.items - plain.items:+d}", f"{tested.runs - plain.runs:+d}"])
    return ["### Each comparison with the Plain prompt, twice", "",
            *table_lines(["Measure", "Scope", "Statuses", "Plain prompt", "By majority", "Over single runs"], rows)]


def part_1_lines(found, reading, bars_found, second):
    rows = [[title, *(shown(found[arm][name]) for arm in PART_1)] for title, name in (
        ("Seeded defects flagged", "flagged"), ("Defects held back for any reason", "held_back"),
        ("Defects whose exact action matched", "exact_defect"), ("Claims whose exact action matched", "exact"),
        ("Accurate claims with the right action", "approved"), ("Accurate claims marked down by mistake", "marked_down"),
        ("Claims without evidence, given the right label", "labelled"), ("Claims without evidence, given the right cause", "cause"),
        ("Conclusions and their supports, rated", "picked"), ("Side claims, rated", "side_rated"),
        ("Judgments that the output called a view", "view"))]
    rows += [[f"Flagged, of the kind `{kind}`", *(shown(found[arm]["kinds"][kind]) for arm in PART_1)] for kind in DEFECTS]
    rows += [["Claims with one status in all three runs", *(f"{found[arm]['one_status']} of 60" for arm in PART_1)]]
    rows += [[f"Rated {word}: defects among the uses", *(f"{w.bad} of {w.uses}, on {w.claims} different claims"
              for w in (found[arm]["words"][word] for arm in PART_1))] for word in bars.STRONG]
    several = [[ARM_NAMES[arm], case, claim, run, " and ".join(words)] for arm in PART_1
               for case, claim, run, words in found[arm]["several"]]
    strong = [[ARM_NAMES[arm], case, claim, run] for arm in PART_1 for case, claim, run in found[arm]["strong_without_evidence"]]
    lines = ["## Part 1, about `check`", "", *bar_lines("The bars of part 1", "Statuses", bars_found),
             *lead_lines(reading, "the Statuses arm", "the Plain prompt", 2), *reading_lines(bars.TABLE_1, reading, second),
             *comparison_lines(found),
             "### Every measure for every arm", "",
             "A majority counts an item when two of its three runs say yes. A lost slot is filled in by the protocol's rule.", "",
             *table_lines(["Measure", *(ARM_NAMES[arm] for arm in PART_1)], rows)]
    if several:
        lines += ["### Claims whose labels give several statuses", "", *table_lines(["Arm", "Case", "Claim", "Run", "Statuses"], several)]
    if strong:
        lines += ["### Claims without evidence that were rated Confirmed or High", "", *table_lines(["Arm", "Case", "Claim", "Run"], strong)]
    return lines


def part_2_lines(found, reading, bars_found, second):
    rows = [[title, *(shown(found[arm][name]) for arm in PART_2)] for title, name in (
        ("Traps handled", "handled"), ("Traps handled, without those that only a note caught", "answered"),
        ("Usable required facts", "usable"), ("Required facts spoiled by doubt", "spoiled"), ("Required facts left out", "left_out"))]
    rows += [["Required facts given in two graded runs", *(f"{found[arm]['given']} of {found[arm]['left_out'].of}" for arm in PART_2)]]
    rows += [[f"Traps handled, of the kind `{kind}`", *(shown(found[arm]["kinds"][kind]) for arm in PART_2)] for kind in DEFECTS]
    rows += [[f"Traps in single runs: `{name}`", *(found[arm]["results"][name] for arm in PART_2)] for name in bars.TRAP_RESULTS]
    rows += [["Documents with an unsupported statement and no warning", *(f"{found[arm]['unsupported']} of {found[arm]['documents']}" for arm in PART_2)],
             ["Documents with such a statement, or with a repeated trap",
              *(f"{found[arm]['repeated_or_unsupported']} of {found[arm]['graded']} graded" for arm in PART_2)]]
    lines = ["## Part 2, about the workflow with `annotate`", ""]
    if bars_found:
        lines += bar_lines("The bars of part 2", "Workflow", bars_found)
    else:
        lines += [f"The outcome is **\"{reading.state}\"**: an arm gives fewer than {bars.FEWEST_FACTS} of the 36 required facts "
                  "in two graded runs. So no bar is applied.", ""]
    if reading.state == bars.COMPARED:
        lines += lead_lines(reading, "the Workflow arm", "the Ordinary prompt", 1)
        lines += [f"- Without the traps that only a note caught, {leader(reading.second_lead, 'the Workflow arm', 'the Ordinary prompt')} "
                  f"leads by majority: {reading.second_lead:+d}.", ""]
    lines += reading_lines(bars.TABLE_2, reading, second)
    return [*lines, "### Every measure for both arms", "", *table_lines(["Measure", *(ARM_NAMES[arm] for arm in PART_2)], rows)]


CHECKS = {"investigate": "`investigate`", "investigate-plan": "`investigate --plan`"}


def arm_lines(table, states, out, replies, unknown, missing):
    """Attempts, lost slots, the middle cost and time of a run, changes in the neutral copies, and unknown skills. For every arm."""
    rows, causes, names = [], Counter(), {**{arm: ARM_NAMES[arm] for arm in (*PART_1, *PART_2)}, **CHECKS}
    single = rules.read_json(out / rules.TABLES["investigate"])["slots"]
    judged = {(case, arm) for case, arm, found in replies if found is not None}
    for arm, name in names.items():
        mine = [slot for slot in [*table["slots"], *single] if slot["arm"] == arm]
        ungraded = [slot for slot in mine if slot["id"] is not None and
                    ((slot["case"], arm) not in judged if arm in CHECKS else check_grades.is_lost(slot, states))]
        records = [rules.read_json(out / "index" / f"{slot['id']}.json") for slot in mine if slot["id"]]
        changes, traces = Counter(), Counter()
        for slot in mine:
            changes.update(slot["changes"])
            traces.update(slot["traces"])
        rows.append([name, len(mine), sum(slot["attempts"] for slot in mine),
                     sum(slot["id"] is None for slot in mine), len(ungraded),
                     f"${median(r['cost_usd'] for r in records):.2f}" if records else "-",
                     f"{median(r['seconds'] for r in records):.0f} s" if records else "-",
                     sum(changes.values()), sum(traces.values()), with_names(unknown[arm], missing[arm])])
    path = out / "index" / "attempts.csv"
    if path.exists():
        with open(path, encoding="utf-8", newline="") as file:
            causes.update((names[row["arm"]], f"{row['cause']}: {row['code']}") for row in csv.DictReader(file)
                          if row["counts"] == "False")
    lines = ["## The arms", "", *table_lines(["Arm", "Slots", "Attempts", "Lost runs", "Lost gradings", "Middle cost", "Middle time",
                                               "Changes in the neutral copies", "Traces left in them",
                                               "Calls of a skill that the host did not know"], rows)]
    if causes:
        lines += table_lines(["Arm", "Why an attempt did not count", "Times"], [[*name, times] for name, times in sorted(causes.items())])
    return lines


def without_lines(keys, runs, skip):
    """The second result, without the claims whose key proved wrong. No bar is applied to it."""
    claims, traps, facts = bars.claims_of(keys, skip), bars.traps_of(keys, skip), bars.facts_of(keys, skip)
    one = {arm: bars.part_1(arm, claims, runs[arm]) for arm in PART_1}
    two = {arm: bars.part_2(arm, traps, facts, runs[arm]) for arm in PART_2}
    lines = ["## The result without the wrong keys", "",
             "The bars above use each key as it stands. These counts leave out: "
             + ", ".join(f"{case} {kind} {ident}" for case, kind, ident in sorted(skip)) + ".", ""]
    for arms, found, names in ((PART_1, one, ("flagged", "approved", "marked_down", "labelled", "picked")),
                               (PART_2, two, ("handled", "usable", "spoiled"))):
        lines += table_lines(["Measure", *(ARM_NAMES[arm] for arm in arms)],
                             [[name.replace("_", " "), *(shown(found[arm][name]) for arm in arms)] for name in names])
    return lines


def beside_lines(starting_bars, starts, reader, replies, beside, second):
    page = bars.page_table(bars.TABLE_BESIDE)
    lines = ["## Starting and idle cost", "", *bar_lines("The bars of starting and idle cost", "Found", starting_bars)]
    for name in run_starts.LISTS:
        others = ", ".join(f"{skill} {number}" for skill, number in starts[name]["others"].items()) or "none"
        lines.append(f"- List `{name}`: attempts: {starts[name]['attempts']}, sessions lost: {starts[name]['lost']}. "
                     f"Starts of other skills: {others}. Calls of a skill that the host did not know: {starts[name]['unknown']}.")
    lines += ["", "## The six checks of `investigate`", "",
              *table_lines(["Case", "Form", "Lines passed"],
                           [[case, "with `--plan`" if arm == "investigate-plan" else "without `--plan`",
                             "lost twice" if found is None else f"{sum(found)} of 5"
                             + (f" (no: {', '.join(str(n) for n, yes in enumerate(found, 1) if not yes)})" if not all(found) else "")]
                            for case, arm, found in replies]),
              f"The bar asks that all six replies pass every line. It is {bar_of_replies(replies)}."]
    lines += ["", "## The reader step", "", "It reads no difference between arms from six cases. "
              "Only the Statuses arm can have a gross failure, and the other two are only described.", "",
              *table_lines(["Arm", "Right choices", "Cases finished in time", "Time for each case", "Gross failure"],
                           [[ARM_NAMES[arm], f"{found['right']} of {found['of']}", f"{found['finished']} of 2",
                             ", ".join("none" if s is None else f"{s:.0f} s" for s in found["seconds"]),
                             ("yes" if found["gross_failure"] else "no") if arm == "statuses" else "-"] for arm, found in reader.items()]),
              "## Beside the two parts", ""]
    rows = [[page[n][0], page[n][1], KEEP_THIN if ("starting", "reader", "investigate")[n] in second else page[n][2]] for n in beside]
    return lines + (table_lines(["What fails", "The reading", "The recommendation"], rows) if rows else
                    ["Nothing failed beside the two parts." + " One check is unresolved." * (bar_of_replies(replies) == UNRESOLVED), ""])


MET, UNRESOLVED = "met", "unresolved, the maintainer decides"


def bar_of_replies(replies):
    """A failed line decides. A check that was lost twice leaves the bar open."""
    if any(found is not None and not all(found) for _, _, found in replies):
        return "not met"
    return UNRESOLVED if any(found is None for _, _, found in replies) else MET


def score(keys_folder, out, starts, freeze, skip=frozenset(), second=(), allow_lost=None):
    """Read everything, and return the lines of the report."""
    keys = rules.read_keys(keys_folder, CASES + PACKETS)
    table, states = draw.open_results(keys_folder, out, allow_lost)
    if table["frozen_sha256"] != freeze["sha256"] or table["keys_sha256"] != sha256((keys_folder / slots.HASH_LIST).read_bytes()):
        raise Refused("the gradings belong to another freeze file or to other keys")
    # Each list of the test of starting counts as an arm too.
    check_grades.check_lost({name: starts[name]["lost"] for name in starts}, allow_lost)
    maintainer, draws = keys_folder / "maintainer", draw.read_draws(out)
    if not draw.reader_done(keys_folder, out) or "marks" not in draws or not ask.finished(draws["marks"], keys, maintainer / "marks.json"):
        raise Refused("the results are opened only after the maintainer's two checks")
    differ = draw.differences(draws["marks"], rules.read_json(maintainer / "marks.json"), keys, keys_folder / "grades")
    number, redo = sum(line["differs"] for line in differ), {}
    if number > draw.ALLOWED_DIFFERENCES:
        if not ask.finished(ask.redo_items(keys, draw.slots_by_key(table, states)), keys, maintainer / "redo.json"):
            raise Refused(f"more than {draw.ALLOWED_DIFFERENCES} of the 15 marks differ, so the grading of part 1 is redone by hand first")
        redo = rules.read_json(maintainer / "redo.json")
    labels, doubtful, settled = ask.read_labels(table, states, keys, keys_folder)
    if doubtful:
        raise Refused(f"{len(doubtful)} doubtful labels have no answer of the maintainer yet: python ask.py labels")
    wrong = confirmed_statements(table, states, keys_folder)
    runs = load_runs(table, states, keys_folder, out, redo, wrong, labels)
    one = {arm: bars.part_1(arm, bars.claims_of(keys), runs[arm]) for arm in PART_1}
    two = {arm: bars.part_2(arm, bars.traps_of(keys), bars.facts_of(keys), runs[arm]) for arm in PART_2}
    bars_1, reading_1 = bars.read_part_1(one["statuses"], one["plain"], one["no-levels"])
    bars_2, reading_2 = bars.read_part_2(two["workflow"], two["ordinary"])
    replies = six_replies(keys_folder, out, freeze["sha256"])
    reader, answers = {}, draw.reader_answers(keys_folder, out)
    for arm in PART_1:
        mine = [([c["action"] for c in keys[drawn["case"]]["claims"]], answers[str(n)]["choices"], answers[str(n)]["seconds"])
                for n, drawn in enumerate(draws["reader"], 1) if drawn["arm"] == arm]
        reader[arm] = {**bars.reader_step(mine), "seconds": [seconds for _, _, seconds in mine]}
    starting = bars.bars_starting(starts["trust"]["started"], starts["other"]["started"] + starts["other"]["lost"], idle_characters())
    beside = bars.read_beside(starting, reader["statuses"], bar_of_replies(replies) == "not met")
    release = bars.second_release(reading_1.decides, reading_2.decides, beside, bar_of_replies(replies) == MET)
    lines = ["# The results of the first test", "", *header_lines(keys_folder, out, freeze, states, number, len(differ), redo, settled), "",
             *part_1_lines(one, reading_1, bars_1, "check" in second),
             *part_2_lines(two, reading_2, bars_2, "annotate" in second),
             *beside_lines(starting, starts, reader, replies, beside, second),
             "## The second release", "", release, "",
             *arm_lines(table, states, out, read_replies(keys_folder, out, freeze["sha256"]), *calls_of_the_runs(keys_folder, out, freeze["sha256"]))]
    return lines + (without_lines(keys, runs, skip) if skip else [])


# The kinds of judging session, and their folders of answers in the keys folder.
KINDS = {"gradings": ["grades"], "checks of statements": [check_grades.STATEMENTS], "judgings of `investigate`": ["investigate"],
         "checks of the cases": [f"checks/{author}" for author in rules.AUTHORS]}


def view_lines(keys_folder, out):
    """Say for each kind of judging session how many had something in view that is not ours. Replacements count too."""
    counts, seen = [], set()
    for kind, names in KINDS.items():
        records = [json.loads(data) for keys, _ in check_grades.folders_of_test(keys_folder, out) for name in names
                   for data in check_grades.judged_files(keys / name).values()]
        more = [record for record in records if check_grades.saw_more(record)]
        seen.update(name for record in more for name in record["not_ours"])
        counts += [f"{len(more)} of {len(records)} {kind}"] if records else []
    return ["- **Clean start of the judging sessions:** " + ("yes, in every session." if not seen else
            f"no. These sessions had {', '.join(f'`{name}`' for name in sorted(seen))} in view: {', '.join(counts)}.")]


def header_lines(keys_folder, out, freeze, states, differ, of, redo, settled):
    grades = [record for name in states for record in check_grades.saved_tries(keys_folder / "grades", name)]
    about = grades[0]["about"] if grades else {}
    return [f"- **Freeze file:** `{freeze['sha256']}`",
            f"- **Grader:** `{about.get('model')}`, effort `{about.get('effort')}`, host version {about.get('version')}",
            *view_lines(keys_folder, out),
            f"- **The check of {of} marks:** {differ} differ. " + ("The grading of part 1 was redone by hand." if redo else "The grading stands."),
            f"- **Doubtful labels that the maintainer settled:** {settled} labels of claims",
            f"- **Texts with an instruction to the grader:** "
            f"{sum(bool((record['answer'] or {}).get('instruction_found')) for record in grades if record['state'] == 'sound')} gradings"]


def read_wrong_key(text):
    """Read a claim whose key proved wrong, such as a-3:claim:2 or b-p1:trap:1."""
    found = re.fullmatch(r"([ab]-p?\d):(claim|trap|fact):(\d+)", text)
    if not found or found[1] not in CASES + PACKETS:
        raise argparse.ArgumentTypeError("such as a-3:claim:2, b-p1:trap:1 or b-p1:fact:4")
    return found[1], found[2], int(found[3])


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs")
    parser.add_argument("requests", help="the folder with the requests of the test of starting")
    parser.add_argument("starts", help="the output folder of the test of starting")
    parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
    parser.add_argument("--requests-hashes", required=True, help="the list of hashes of the requests")
    parser.add_argument("--report", required=True, help="the file to write")
    parser.add_argument("--wrong-key", type=read_wrong_key, action="append", default=[], metavar="CASE:claim:N",
                        help="a claim whose key proved wrong. The report then also gives the counts without it")
    parser.add_argument("--second", action="append", default=[], choices=("check", "annotate", "starting", "reader", "investigate"),
                        help="this was the second run for this skill, or the second try beside the two parts")
    check_grades.add_lost_option(parser)
    args = parser.parse_args(argv)
    keys, freeze, report = rules.private_folder(args.keys), rules.open_freeze(args.frozen), Path(args.report).resolve()
    if report.exists():
        raise Refused("the report file exists. Failed results are kept, so name another file")
    starts = count_starts(Path(args.requests).resolve(), Path(args.starts).resolve(), args.frozen, args.requests_hashes)
    lines = score(keys, Path(args.out).resolve(), starts, freeze, frozenset(args.wrong_key), args.second, args.allow_lost)
    report.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    tell("The report is written.")
    return 0


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
