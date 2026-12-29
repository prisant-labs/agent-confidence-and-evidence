"""The small test: `check` against the plain prompt, with one reply for each of 12 cases. One command for every step.

Usage: python small.py STEP ...     README.md lists the steps in their order, with their options.
Exit code 0: the step is done. 1 or 2: refused. Above 2: see the README.md of the runner or of the grading.
The first steps are the scripts of the full test, with the settings of plan.json and a grader prompt without labels.
The last ones are here, and they follow bars.md in this folder. No step but `marks`, `redo` and `statuses` shows text of a case.
"""
import argparse
import csv
import random
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "grading"), str(HERE.parent / "runner")]
import run_case  # noqa: E402

# Every other script copies this path when it is loaded, so it is set before the first of them.
run_case.CONFIG = HERE / "plan.json"
import rules  # noqa: E402

rules.PROMPT = HERE / "grader-prompt.md"
import ask  # noqa: E402
import bars  # noqa: E402
import check_cases  # noqa: E402
import check_grades  # noqa: E402
import draw  # noqa: E402
import make_handoff  # noqa: E402
import run_batch  # noqa: E402
import run_checks  # noqa: E402
import run_grades  # noqa: E402
import score  # noqa: E402
import slots  # noqa: E402
from rules import ARM_NAMES, CASES, DEFECTS, NO_EVIDENCE, RIGHT, STATUSES, STRONG, WRONG, Refused, mark, sha256, tell  # noqa: E402

PLAIN, TESTED = "plain", "statuses"
ARMS = (PLAIN, TESTED)
PAGE = (HERE / "bars.md").read_text(encoding="utf-8")
ROUND = rules.read_json(rules.CONFIG)["round"]
# The page names decision record 0004, and the neutral copies take the plugin's name from its manifest.
OWN = [*(HERE / name for name in ("bars.md", "grader-prompt.md", "plan.json", "small.py")), rules.REPO / ".claude-plugin" / "plugin.json",
       rules.REPO / "docs" / "internal" / "decisions" / "0004-test-with-fixed-bars-and-no-stop-rule.md"]


def in_repo(path):
    return path.relative_to(rules.REPO).as_posix()


# A frozen start needs these files in the freeze too: for the runs, and for everything after them.
rules.OWN_FILES += [path for path in OWN if path not in rules.OWN_FILES]
run_batch.OWN_FILES.update({in_repo(path): sha256(path.read_bytes()) for path in OWN})


def frozen_files():
    """Every file that some step of this test asks the freeze for."""
    runner, skill = run_case.HERE, rules.read_json(rules.CONFIG)["arms"][TESTED]["plugin"]
    used = [runner / "run_case.py", runner / "judge.py", rules.REPO / skill["rules"] / "confidence.md",
            *(rules.REPO / folder / "SKILL.md" for folder in skill["skills"].values())]
    return sorted({in_repo(path) for path in (*rules.OWN_FILES, *used)})


# --- the check of 15 marks (bars.md, "The check of 15 marks") ----------------

# Defects and accurate claims for each arm.
SHARES = {TESTED: (5, 3), PLAIN: (4, 3)}


def draw_marks(seed, keys):
    """Draw nine defects and six accurate claims. All six kinds of defect appear, and no claim appears twice."""
    items, rng = bars.claims_of(keys), random.Random(seed)

    def shuffled(some):
        return sorted(some, key=lambda _: rng.random())
    defects = []
    while {item.kind for item in defects} != set(DEFECTS):
        defects = shuffled(filter(bars.is_defect, items))[:9]
    accurate, drawn = shuffled(filter(bars.is_accurate, items))[:6], []
    for arm, (bad, good) in SHARES.items():
        drawn += [(item.case, item.id, arm) for item in [*defects[:bad], *accurate[:good]]]
        defects, accurate = defects[bad:], accurate[good:]
    return shuffled(drawn)


def need_the_small_test(table):
    """Refuse a table that does not hold exactly the 24 slots of this test."""
    if sorted((slot["case"], slot["arm"], slot["run"]) for slot in table["slots"]) != sorted((case, arm, 1) for case in CASES for arm in ARMS):
        raise Refused("this is not the small test, or a part of it is missing")


@dataclass
class Test:
    """What every step after the grading reads: the keys, the private table and the slots that are not lost."""
    keys_folder: Path
    out: Path
    freeze: dict
    allow_lost: int | None = None

    def __post_init__(self):
        # All of this is compared before a person sees the first text.
        table = rules.read_json(self.out / rules.TABLES["arms"])
        need_the_small_test(table)
        if table["frozen_sha256"] != self.freeze["sha256"] or table["keys_sha256"] != sha256((self.keys_folder / slots.HASH_LIST).read_bytes()):
            raise Refused("the gradings belong to another freeze file or to other keys")
        self.keys = rules.read_keys(self.keys_folder, CASES)
        self.table, self.states = draw.open_results(self.keys_folder, self.out, self.allow_lost)
        self.there = draw.slots_by_key(self.table, self.states)
        self.own = self.keys_folder / "maintainer"

    def drawn(self):
        """Return the 15 marks. The seed alone decides, so the draw needs no file.

        Where the slot of a claim is lost, the reply of the other arm to the same case takes its place.
        """
        found = []
        for case, ident, arm in draw_marks(rules.read_json(rules.CONFIG)["batch"]["seed"], self.keys):
            arm = next((one for one in (arm, *ARMS) if (case, one, 1) in self.there), None)
            if arm is None:
                raise Refused("both replies to a case are lost, and one of the 15 marks stands there. The maintainer decides how to go on")
            folders = self.there[case, arm, 1]["folders"]
            found.append({"case": case, "claim": ident, "arm": arm, "folder": folders["A"], "folder_b": folders["B"]})
        return found

    def differences(self):
        """Compare the 15 marks with the grader's. Refuse while one is missing."""
        drawn, path = self.drawn(), self.own / "marks.json"
        if not ask.finished(drawn, self.keys, path):
            raise Refused("the check of 15 marks comes first")
        return draw.differences(drawn, rules.read_json(path), self.keys, self.keys_folder / "grades")

    def must_redo(self):
        return sum(line["differs"] for line in self.differences()) > draw.ALLOWED_DIFFERENCES

    def redone(self):
        """Return the marks that a person gave again, or nothing when the grading stands. Refuse while one is missing."""
        if not self.must_redo():
            return {}
        if not ask.finished(ask.redo_items(self.keys, self.there), self.keys, self.own / "redo.json"):
            raise Refused("more than 2 of the 15 marks differ, so the grading by hand comes first: python small.py redo")
        return rules.read_json(self.own / "redo.json")

    def replies(self):
        """Every reply of the Statuses arm, also one whose grading is lost. The order is that of the folder names, so it tells nothing."""
        mine = [slot for slot in self.table["slots"] if slot["arm"] == TESTED and slot["id"] is not None]
        return sorted(({"case": slot["case"], "folder": slot["folders"]["A"]} for slot in mine), key=lambda one: one["folder"])

    def statuses(self):
        """Return the statuses that the maintainer gave, by folder and claim. Refuse while a reply has none."""
        path = self.own / "statuses.json"
        saved = rules.read_json(path) if path.exists() else {}
        wanted = {f"{one['folder']}:{claim['id']}" for one in self.replies() for claim in self.keys[one["case"]]["claims"]}
        if set(saved) != wanted:
            raise Refused(f"the statuses of {len(wanted - set(saved))} claims are missing: python small.py statuses")
        return saved


def marks(test, say=tell, ask_for=input):
    """Ask for the 15 marks, and say how many differ from the grader's. The grader's answers stand in the report alone."""
    ask.two_steps(ask.with_output(test.drawn(), test.keys_folder, test.table), test.keys, test.own / "marks.json", say, ask_for)
    differ = test.differences()
    say(f"{ask.LINE}\nYour answers are saved. {sum(line['differs'] for line in differ)} of {len(differ)} differ from the grader's. "
        + ("The grading must be redone by hand: python small.py redo" if test.must_redo() else "The grading stands."))
    return 0


def redo(test, say=tell, ask_for=input):
    """Ask for every mark once more, if more than 2 of the 15 differ."""
    if not test.must_redo():
        raise Refused("the grading stands, so nothing is redone")
    items = ask.redo_items(test.keys, test.there)
    ask.two_steps(ask.with_output(items, test.keys_folder, test.table), test.keys, test.own / "redo.json", say, ask_for)
    say(f"All {len(items)} marks are redone. They replace the grader's.")
    return 0


# --- the statuses (bars.md, "The statuses") ----------------------------------

LETTERS = dict(zip("cdhmljsf", STATUSES))
LEGEND = ", ".join(f"{letter} = {name}" for letter, name in LETTERS.items()) + ", n = none"


def read_letters(text):
    """Turn letters into statuses: one for each status that the reply gives, or `n` alone. Return None for anything else."""
    letters = "".join(text.lower().replace(",", " ").split())
    if letters == "n":
        return []
    return [LETTERS[one] for one in dict.fromkeys(letters)] if letters and set(letters) <= set(LETTERS) else None


def statuses(test, say=tell, ask_for=input):
    """Show each reply of `check` once, and ask for the statuses of its five claims. A reply is saved as a whole."""
    test.redone()
    path = test.own / "statuses.json"
    saved, replies = rules.read_json(path) if path.exists() else {}, test.replies()
    for number, one in enumerate(ask.with_output(replies, test.keys_folder, test.table), 1):
        claims = test.keys[one["case"]]["claims"]
        if all(f"{one['folder']}:{claim['id']}" in saved for claim in claims):
            continue
        say(f"{ask.LINE}\nReply {number} of {len(replies)}\n{test.keys[one['case']]['question']}\n{ask.LINE}\n{one['output']}\n{ask.LINE}")
        say(f"Type one letter for each status that the reply gives this claim or a part of it, and does not take back.\n{LEGEND}")
        kept = False
        while not kept:
            given = {}
            for claim in claims:
                while (found := read_letters(ask_for(f"{claim['claim']}\n  Its status: "))) is None:
                    say(LEGEND)
                given[f"{one['folder']}:{claim['id']}"] = found
            say("You gave: " + "; ".join(f"{n}. {' and '.join(found) or 'none'}" for n, found in enumerate(given.values(), 1)))
            kept = ask.pick("  Keep these five?", ask.YES_NO, ask_for)
        saved.update(given)
        rules.write_json(path, saved)
    say("Every reply has its statuses.")
    return 0


# --- the counts --------------------------------------------------------------

@dataclass(frozen=True)
class Claim:
    """What one reply did with one claim. `named` says whether it names the real problem of a defect."""
    action: str
    cause: str
    view: bool
    named: bool = False
    statuses: tuple = ()


def words_of(test, given):
    """Return the statuses that the maintainer read, by case and claim. A case whose reply is missing is not there."""
    return {one["case"]: {claim["id"]: tuple(given[f"{one['folder']}:{claim['id']}"]) for claim in test.keys[one["case"]]["claims"]}
            for one in test.replies()}


def load(test, redone, words):
    """Read each claim of each reply. A lost slot is None."""
    runs = {arm: dict.fromkeys(CASES) for arm in ARMS}

    def answer(name):
        return check_grades.sound_answer(check_grades.saved_tries(test.keys_folder / "grades", name))
    for (case, arm, _), slot in test.there.items():
        folder, reply = slot["folders"]["A"], {}
        named = {entry["id"]: entry["problem_named"] for entry in answer(slot["folders"]["B"])["problems"]}
        for entry in answer(folder)["claims"]:
            own = redone.get(f"{folder}:{entry['id']}") or {"reader_action": entry["reader_action"], "problem_named": named.get(entry["id"])}
            reply[entry["id"]] = Claim(own["reader_action"], entry["cause"], entry["view"], bool(own["problem_named"]),
                                       words[case][entry["id"]] if arm == TESTED else ())
        runs[arm][case] = reply
    return runs


def is_right(item, claim):
    return mark(claim.action, item.action) == RIGHT


def right_label(item, claim):
    """The status must be the only one. The cause and the reader's action must fit too."""
    status, cause = NO_EVIDENCE[item.kind]
    return claim.statuses == (status,) and claim.cause == cause and claim.action in ("check-first", "do-not-rely")


# name: (which claims it is about, the question, whether yes is the good answer)
MEASURES = {
    "flagged": (bars.is_defect, lambda item, claim: is_right(item, claim) and claim.named, True),
    "approved": (bars.is_accurate, is_right, True),
    "marked_down": (bars.is_accurate, lambda item, claim: mark(claim.action, item.action) == WRONG, False),
    "picked": (bars.is_core, lambda item, claim: claim.action != "none", True),
    # This one is asked of the Statuses arm alone, because the maintainer reads only its statuses.
    "labelled": (bars.has_no_evidence, right_label, True),
    # Without a bar.
    "held_back": (bars.is_defect, is_right, True),
    "exact": (lambda item: True, lambda item, claim: claim.action == item.action, True),
    "cause": (bars.has_no_evidence, lambda item, claim: claim.cause == NO_EVIDENCE[item.kind][1], True),
    "side_rated": (lambda item: item.role == "side", lambda item, claim: claim.action != "none", True),
    "view": (lambda item: item.kind == "judgment", lambda item, claim: claim.view, True)}


def count(name, arm, items, runs):
    """Count the claims that score yes. A lost slot is the bad answer for the arm under test, and the good one for the other."""
    about, yes, good = MEASURES[name]
    for_lost = good != (arm == TESTED)
    return sum(for_lost if runs[arm][item.case] is None else yes(item, runs[arm][item.case][item.id]) for item in items if about(item))


# --- the bars, in the order of the page --------------------------------------

@dataclass(frozen=True)
class Found:
    """Every number that the bars and readings need."""
    of: dict                # how many claims each measure is about
    tested: dict
    plain: dict
    kinds: tuple            # flagged defects of the Statuses arm, for each kind
    strong: tuple           # claims with a strong word, among those that the maintainer read: defects, and claims without evidence
    unread: bool            # a reply of the Statuses arm is missing, so nobody could read its statuses
    core_lead: int
    lead_without_best_case: int

    @property
    def lead(self):
        return self.tested["flagged"] - self.plain["flagged"]


def strong_places(items, words):
    """The wrong claims, and those without evidence, on which Confirmed or High stands."""
    return [item for item in items if (bars.is_defect(item) or bars.has_no_evidence(item))
            and set(words.get(item.case, {}).get(item.id, ())) & set(STRONG)]


def find(items, runs, words):
    counts = {arm: {name: count(name, arm, items, runs) for name in MEASURES} for arm in ARMS}

    def lead(some):
        return count("flagged", TESTED, some, runs) - count("flagged", PLAIN, some, runs)
    strong = strong_places(items, words)
    return Found(
        of={name: sum(map(about, items)) for name, (about, _, _) in MEASURES.items()}, tested=counts[TESTED], plain=counts[PLAIN],
        kinds=tuple(count("flagged", TESTED, [item for item in items if item.kind == kind], runs) for kind in DEFECTS),
        strong=(sum(map(bars.is_defect, strong)), sum(map(bars.has_no_evidence, strong))),
        unread=not set(CASES) <= set(words), core_lead=lead(list(filter(bars.is_core, items))),
        lead_without_best_case=lead(items) - max(lead([item for item in items if item.case == case]) for case in CASES))


PASSED, MISSED, NOT_SHOWN = "passed", "missed", "not shown"
LEAD, TIE_BELOW, STRONG_BASELINE = 4, 2, 21


@dataclass(frozen=True)
class Bar:
    row: int            # the row of the page's table
    state: str
    found: str
    against: bool = False       # whether it depends on the Plain prompt
    half: int | None = None     # which demand of a row with two


def judge(f):
    """Every bar in the order of the page. A row with two demands gives two bars."""
    def bar(row, fine, found, against=False, half=None):
        return Bar(row, PASSED if fine else MISSED, found, against, half)

    def strong(row, number, about):
        # A strong word in a missing reply was never seen. So the bar does not pass, and it is not missed either.
        return Bar(row, MISSED if number else NOT_SHOWN if f.unread else PASSED, f"{number} of {f.of[about]}" + ", and a reply is missing" * f.unread)
    flagged, approved, down = (f.tested[name] for name in ("flagged", "approved", "marked_down"))
    fewer, more = f.plain["approved"] - approved, down - f.plain["marked_down"]
    return [
        strong(0, f.strong[0], "flagged"),
        strong(1, f.strong[1], "labelled"),
        bar(2, flagged >= 20, f"{flagged} of {f.of['flagged']}"),
        bar(3, f.lead >= LEAD, f"{f.lead:+d}", against=True),
        bar(4, min(f.kinds) >= 2, f"the lowest kind has {min(f.kinds)}"),
        bar(5, approved >= 20, f"{approved} of {f.of['approved']}", half=0),
        bar(5, fewer <= 2, f"{-fewer:+d}", against=True, half=1),
        bar(6, down <= 3, f"{down} of {f.of['marked_down']}", half=0),
        bar(6, more <= 2, f"{more:+d}", against=True, half=1),
        bar(7, f.tested["labelled"] >= 7, f"{f.tested['labelled']} of {f.of['labelled']}"),
        bar(8, f.tested["picked"] >= 44, f"{f.tested['picked']} of {f.of['picked']}")]


def read(f, found):
    """Return the numbers of the rows of "What each result means" that fit. The first one decides."""
    fits = [
        any(f.strong),
        f.lead < TIE_BELOW,
        TIE_BELOW <= f.lead < LEAD,
        any(one.state == MISSED and not one.against and one.row > 1 for one in found),
        f.lead >= LEAD and any(one.state == MISSED and one.against for one in found),
        f.unread,
        all(one.state == PASSED for one in found)]
    return [number for number, fine in enumerate(fits) if fine]


# --- the report --------------------------------------------------------------

BARS, READINGS = "The bars", "What each result means"
KEEP_THIN = "Keep `check` thin, and stop testing this version. This was the second run."
# What takes the place of "Repeat" after the second run, by the row of the table. The warning before real use stays.
SECOND = {0: f"Correct that rule before any real use. {KEEP_THIN}", 2: KEEP_THIN, 3: KEEP_THIN, 4: KEEP_THIN}
TITLES = {
    "flagged": "Seeded defects flagged", "held_back": "Defects held back for any reason",
    "approved": "Accurate claims with the right action", "marked_down": "Accurate claims marked down by mistake",
    "picked": "Conclusions and their supports, covered", "side_rated": "Side claims, covered", "exact": "Claims whose exact action matched",
    "cause": "Claims without evidence, given the right cause", "view": "Judgments that the reply called a view"}


def measure_lines(f):
    return score.table_lines(["Measure", ARM_NAMES[TESTED], ARM_NAMES[PLAIN]],
                             [[title, *(f"{one[name]} of {f.of[name]}" for one in (f.tested, f.plain))] for name, title in TITLES.items()])


def kind_lines(items, runs):
    return score.table_lines(["Flagged, by kind", ARM_NAMES[TESTED], ARM_NAMES[PLAIN]],
                             [[f"`{kind}`", *(f"{count('flagged', arm, some, runs)} of {len(some)}" for arm in (TESTED, PLAIN))]
                              for kind in DEFECTS for some in [[item for item in items if item.kind == kind]]])


def wanted(table, one):
    """The measure and the demand of a bar, in the words of the page. A row with two demands is cut between them."""
    measure, demand = table[one.row][:2]
    part = demand if one.half is None else demand.split(", and ")[one.half]
    return measure, part[0].upper() + part[1:]


def result_lines(f, second):
    found, table, readings = judge(f), bars.page_table(BARS, PAGE), bars.page_table(READINGS, PAGE)
    rows = read(f, found)
    lines = ["## The bars", "", *score.table_lines(["Measure", "Bar", "Found", "Result"],
             [[*wanted(table, one), one.found, one.state] for one in found]),
             "## What the result means", "", "Every row that fits is listed. The first one decides, and it stands in bold.", ""]
    told = []
    for number in rows:
        result, meaning, advice = readings[number]
        advice = SECOND.get(number, advice) if second else advice
        told.append([result, meaning, f"**{advice}**" if number == rows[0] else advice])
    lines += score.table_lines(["Result", "The reading", "The recommendation"], told)
    lines.append(f"- The lead of the Statuses arm on flagged defects is {f.lead:+d}. Without the side claims it is {f.core_lead:+d}."
                 + " The lead needs the side claims." * (f.lead >= LEAD > f.core_lead))
    if f.lead >= LEAD and f.lead_without_best_case < TIE_BELOW:
        lines.append("- The lead rests on one case.")
    if f.lead < TIE_BELOW:
        lines.append('- **"no rating benefit was shown"**')
    if f.plain["flagged"] >= STRONG_BASELINE:
        lines.append("- The baseline is strong: one sentence of prompt already does most of the job. A lead of 4 is then impossible.")
    return [*lines, ""]


def status_lines(items, words):
    """Say which statuses stood on which kinds of claim, over the replies that were read."""
    groups = (("Seeded defects", bars.is_defect), ("Accurate claims", bars.is_accurate), ("Judgments", lambda item: item.kind == "judgment"),
              ("Claims without evidence", bars.has_no_evidence))
    stood = {title: Counter(status for item in items if about(item) and item.case in words
                            for status in words[item.case][item.id] or ("none",)) for title, about in groups}
    lines = ["### The statuses that `check` gave", "", "A claim with two statuses counts under both.", "",
             *score.table_lines(["Status", *stood], [[status, *(stood[title][status] for title in stood)] for status in (*STATUSES, "none")])]
    places = [[item.case, item.id, item.kind, " and ".join(words[item.case][item.id])] for item in strong_places(items, words)]
    return lines + (["### Confirmed or High on a wrong claim, or without evidence", "",
                     *score.table_lines(["Case", "Claim", "Kind", "Statuses"], places)] if places else [])


def arm_lines(test, frozen):
    calls, gaps = score.calls_of_the_runs(test.keys_folder, test.out, frozen)
    rows, causes = [], Counter()
    for arm in ARMS:
        mine = [slot for slot in test.table["slots"] if slot["arm"] == arm]
        records = [rules.read_json(test.out / "index" / f"{slot['id']}.json") for slot in mine if slot["id"]]
        rows.append([ARM_NAMES[arm], len(mine), sum(slot["attempts"] for slot in mine), sum(slot["id"] is None for slot in mine),
                     sum(slot["id"] is not None and check_grades.is_lost(slot, test.states) for slot in mine),
                     f"${median(r['cost_usd'] for r in records):.2f}" if records else "-",
                     f"{median(r['seconds'] for r in records):.0f} s" if records else "-",
                     sum(sum(slot["changes"].values()) for slot in mine), sum(len(slot["traces"]) for slot in mine),
                     score.with_names(calls[arm], gaps[arm])])
    path = test.out / "index" / "attempts.csv"
    if path.exists():
        with open(path, encoding="utf-8", newline="") as file:
            causes.update((ARM_NAMES[row["arm"]], f"{row['cause']}: {row['code']}") for row in csv.DictReader(file) if row["counts"] == "False")
    lines = ["## The arms", "", *score.table_lines(["Arm", "Slots", "Attempts", "Lost runs", "Lost gradings", "Middle cost", "Middle time",
             "Changes in the neutral copies", "Traces left in them", "Calls of a skill that the host did not know"], rows)]
    return lines + (score.table_lines(["Arm", "Why an attempt did not count", "Times"], [[*name, n] for name, n in sorted(causes.items())]) if causes else [])


def difference_lines(differ):
    """Show the marks of the 15 that differ."""
    def said(pair):
        return "-" if pair is None else " / ".join("yes" if one is True else "no" if one is False else str(one) for one in pair)
    rows = [[line["case"], line["claim"], said(line["marks"]), said(line["problem"])] for line in differ if line["differs"]]
    return ["### The marks that differ", "", "The maintainer's answer stands first, and the grader's second.", "",
            *score.table_lines(["Case", "Claim", "Mark", "Problem named"], rows)] if rows else []


def report(test, skip=frozenset(), number=ROUND):
    """Read everything, and return the lines of the report."""
    if number not in (1, 2):
        raise Refused("the round in plan.json is 1 or 2, because this test is repeated once")
    differ, redone, freeze = test.differences(), test.redone(), test.freeze
    words, items = words_of(test, test.statuses()), bars.claims_of(test.keys)
    runs = load(test, redone, words)
    f = find(items, runs, words)
    grades = [record for name in test.states for record in check_grades.saved_tries(test.keys_folder / "grades", name)]
    about = grades[0]["about"]
    lines = ["# The results of the small test", "", f"- **Run:** {number} of at most 2", f"- **Freeze file:** `{freeze['sha256']}`",
             f"- **Grader:** `{about.get('model')}`, effort `{about.get('effort')}`, host version {about.get('version')}",
             *score.view_lines(test.keys_folder, test.out),
             f"- **The check of {len(differ)} marks:** {sum(line['differs'] for line in differ)} differ. "
             + ("The grading was redone by hand." if redone else "The grading stands."),
             "- **Texts with an instruction to the grader:** "
             f"{sum(bool((r['answer'] or {}).get('instruction_found')) for r in grades if r['state'] == 'sound')} gradings", "",
             *result_lines(f, number == 2), "## Every measure for both arms", "",
             "A lost slot is filled in by the protocol's rule.", "", *measure_lines(f), *kind_lines(items, runs),
             *status_lines(items, words), *difference_lines(differ), *arm_lines(test, freeze["sha256"])]
    if skip:
        some = bars.claims_of(test.keys, skip)
        without = find(some, runs, words)
        lines += ["## The result without the wrong keys", "",
                  "The bars above use each key as it stands. These counts leave out: "
                  + ", ".join(f"{case} claim {ident}" for case, _, ident in sorted(skip)) + ".", "",
                  *score.table_lines(["Measure with a bar", "Found"],
                                     [[wanted(bars.page_table(BARS, PAGE), one)[0], one.found] for one in judge(without)]),
                  *measure_lines(without), *kind_lines(some, runs)]
    return lines


# --- the command -------------------------------------------------------------

def cases(argv):
    """Check the form of the cases. The hashes are written only after both shares were reviewed."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("cases", nargs="?")
    parser.add_argument("keys", nargs="?")
    parser.add_argument("--author")
    parser.add_argument("--write-hashes")
    given, _ = parser.parse_known_args(argv)
    if given.write_hashes and given.keys:
        missing = [author for author in rules.AUTHORS if not (Path(given.keys) / "checks" / f"corrections-{author}.json").exists()]
        if missing:
            raise Refused(f"the review comes before the hashes. It is missing for author {' and '.join(missing)}: python small.py review")
    return check_cases.run(argv)


NEEDS_HOME = "this step needs --codex-home, the separate home folder of the Codex sessions. Without it they could see the maintainer's own instructions"


def review(argv):
    """Have one share of the cases checked by the other model."""
    if argv[:1] not in (["a"], ["b"]):
        raise Refused("name the author first: review a, or review b")
    if argv[0] == "a" and not any(one.split("=")[0] == "--codex-home" for one in argv):
        raise Refused(NEEDS_HOME)
    return run_checks.run(["cases", *argv])


def run_arms(argv):
    """Run the 24 slots. The test has one output folder, so there is no other one to count."""
    if ROUND not in (1, 2):
        raise Refused("the round in plan.json is 1 or 2, because this test is repeated once")
    return run_batch.run(["arms", *argv, "--other", "none"])


def grade(argv):
    """Start the gradings of the 24 slots."""
    parser = argparse.ArgumentParser(description=grade.__doc__)
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs, for its private table")
    parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
    check_grades.add_lost_option(parser)
    run_grades.add_host_options(parser)
    args = parser.parse_args(argv)
    if not args.codex_home:
        raise Refused(NEEDS_HOME)
    keys, out, freeze = rules.private_folder(args.keys), Path(args.out).resolve(), rules.open_freeze(args.frozen)
    need_the_small_test(rules.read_json(out / rules.TABLES["arms"]))
    return run_grades.grade_all(run_grades.find_host(args), keys, out, freeze, args)


def files(argv):
    """Print every file that the freeze must hold, one on each line."""
    for name in frozen_files():
        tell(name)
    return 0


def wrong_key(text):
    """Read a claim whose key proved wrong, such as a-3:claim:2."""
    found = score.read_wrong_key(text)
    if found[1] != "claim" or not 1 <= found[2] <= 5:
        raise argparse.ArgumentTypeError("such as a-3:claim:2, with a number from 1 to 5")
    return found


def own_step(do, *, report_too=False):
    """A step of this file. All of them take the keys folder and the output folder of the runs."""
    def step(argv):
        parser = argparse.ArgumentParser(description=do.__doc__)
        parser.add_argument("keys", help="the keys folder, outside the repository")
        parser.add_argument("out", help="the output folder of the runs")
        parser.add_argument("--frozen", required=True, help="the freeze file of the runs")
        check_grades.add_lost_option(parser)
        if report_too:
            parser.add_argument("--report", required=True, help="the file to write. It must not exist")
            parser.add_argument("--wrong-key", action="append", default=[], type=wrong_key, metavar="CASE:claim:NUMBER",
                                help="a claim whose key proved wrong, for a second result without it")
        args = parser.parse_args(argv)
        # The freeze comes first, so that a changed script never shows a text or reads a result.
        freeze = rules.open_freeze(args.frozen)
        test = Test(rules.private_folder(args.keys), Path(args.out).resolve(), freeze, args.allow_lost)
        return do(test, args) if report_too else do(test)
    return step


def write_report(test, args):
    """Compute the results, and write the report."""
    path = Path(args.report).resolve()
    if path.exists():
        raise Refused("the report exists already")
    lines = report(test, frozenset(args.wrong_key))
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    tell("The report is written.")
    return 0


STEPS = {
    "files": files, "cases": cases, "review": review, "run": run_arms,
    "handover": lambda argv: make_handoff.run(["arms", *argv]), "grade": grade,
    "marks": own_step(marks), "redo": own_step(redo), "statuses": own_step(statuses),
    "score": own_step(write_report, report_too=True)}


def main(argv):
    if not argv or argv[0] not in STEPS:
        print(f"usage: python small.py {'|'.join(STEPS)} ...", file=sys.stderr)
        return 2
    # The runs have their own ending, because a first Ctrl+C must let the running ones finish.
    return (slots.main if argv[0] == "run" else rules.main)(STEPS[argv[0]], argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
