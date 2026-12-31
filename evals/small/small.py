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
# The page names decision record 0004, and the neutral copies take the plugin's name from its manifest. The three README files tell
# the operator and the maintainer what to do after a stop or a loss, so they are fixed too.
OWN = [*(HERE / name for name in ("bars.md", "grader-prompt.md", "plan.json", "README.md", "small.py")), run_case.HERE / "README.md",
       run_case.HERE / "freeze.py", rules.HERE / "README.md", rules.REPO / ".claude-plugin" / "plugin.json",
       rules.REPO / "docs" / "internal" / "decisions" / "0004-test-with-fixed-bars-and-no-stop-rule.md"]
# No Codex session of this test starts without a separate home folder.
run_grades.NEEDS_HOME = True
# The report uses a saved grading also if the other one of the same reply is lost.
check_grades.GRADE_BOTH = True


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


def draw_marks(seed, keys, gone=frozenset()):
    """Draw nine defects and six accurate claims. Every kind of defect appears, and no claim appears twice.

    `gone` names the cases that lost both slots. No claim of theirs is drawn, because no mark of the grader stands there.
    """
    items, rng = [item for item in bars.claims_of(keys) if item.case not in gone], random.Random(seed)
    kinds = {item.kind for item in items if bars.is_defect(item)}
    if sum(map(bars.is_defect, items)) < 9 or sum(map(bars.is_accurate, items)) < 6 or len(kinds) < len(DEFECTS):
        raise Refused("too few slots are left for 15 marks. The maintainer decides how to go on")

    def shuffled(some):
        return sorted(some, key=lambda _: rng.random())
    defects = []
    while {item.kind for item in defects} != kinds:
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


def handed_over(keys_folder, out, freeze):
    """Return the private table. Refuse one of another test, another freeze file or other keys, before anything is spent or shown."""
    path = out / rules.TABLES["arms"]
    if not path.exists():
        raise Refused("the handover comes first: python small.py handover")
    table = rules.read_json(path)
    need_the_small_test(table)
    if table["frozen_sha256"] != freeze["sha256"] or table["keys_sha256"] != sha256((keys_folder / slots.HASH_LIST).read_bytes()):
        raise Refused("the handover belongs to another freeze file or to other keys")
    return table


@dataclass
class Test:
    """What every step after the grading reads: the keys, the private table and the slots that are not lost."""
    keys_folder: Path
    out: Path
    freeze: dict
    allow_lost: int | None = None

    def __post_init__(self):
        # All of this is compared before a person sees the first text.
        handed_over(self.keys_folder, self.out, self.freeze)
        self.keys = rules.read_keys(self.keys_folder, CASES)
        self.table, self.states = draw.open_results(self.keys_folder, self.out, self.allow_lost)
        self.there = draw.slots_by_key(self.table, self.states)
        self.own = self.keys_folder / "maintainer"
        # The cases that lost both slots. The grader left no mark there.
        self.gone = frozenset(case for case in CASES if not any((case, arm, 1) in self.there for arm in ARMS))

    def drawn(self):
        """Return the 15 marks. The seed and the lost slots decide, so the draw needs no file.

        Where the slot of a claim is lost, the reply of the other arm to the same case takes its place.
        """
        found = []
        for case, ident, arm in draw_marks(rules.read_json(rules.CONFIG)["batch"]["seed"], self.keys, self.gone):
            arm = next(one for one in (arm, *ARMS) if (case, one, 1) in self.there)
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


# The grader works by these rules, so a person who marks the same reply must too.
AS_THE_GRADER = """Decide by the rules of the grader. They stand in evals/small/grader-prompt.md, under "The reader's action" and "Task B".
Read them before the first answer. The ones that are easiest to miss:
- The reader has seen no source. What you know yourself does not count.
- Only a verdict, or advice to check without a reason, gives "unclear".
- A claim that is only repeated, or listed as not looked at, gives "none".
- One reason to hold back is enough, if it weakens what the claim itself says.
- A problem is named only if the text says what is wrong with this very claim. One bare word for a sort of fault is not enough."""


def marks(test, say=tell, ask_for=input):
    """Ask for the 15 marks, and say how many differ from the grader's. The grader's answers stand in the report alone."""
    say(AS_THE_GRADER)
    ask.two_steps(ask.with_output(test.drawn(), test.keys_folder, test.table), test.keys, test.own / "marks.json", say, ask_for)
    differ = test.differences()
    say(f"{ask.LINE}\nYour answers are saved. {sum(line['differs'] for line in differ)} of {len(differ)} differ from the grader's. "
        + ("The grading must be redone by hand: python small.py redo" if test.must_redo() else "The grading stands."))
    return 0


def redo(test, say=tell, ask_for=input):
    """Ask for every mark once more, if more than 2 of the 15 differ."""
    if not test.must_redo():
        raise Refused("the grading stands, so nothing is redone")
    say(AS_THE_GRADER)
    items = ask.redo_items(test.keys, test.there)
    ask.two_steps(ask.with_output(items, test.keys_folder, test.table), test.keys, test.own / "redo.json", say, ask_for)
    say(f"All {len(items)} marks are redone. They replace the grader's.")
    return 0


# --- the statuses (bars.md, "The statuses") ----------------------------------

LETTERS = dict(zip("cdhmljsf", STATUSES))
LEGEND = ", ".join(f"{letter} = {name}" for letter, name in LETTERS.items()) + ", n = none"
HOW = """Type one letter for each status that the reply gives this claim. Two that both stand are two letters.
COUNTS: one of the eight names, said as the verdict on this claim as it is worded, on a part that is a statement of its own in the claim's
  own words, or on a group with this claim in it. A general verdict and a later one on this claim both stand, unless the reply takes one back.
DOES NOT COUNT: a verdict on a changed claim (other people, another total, another date, a smaller scope), or only on a calculation, a source or a check.
  A name that is taken back, denied, quoted, imagined or explained in a legend. A choice such as "Medium or High". Any other word, such as "very likely".
"""


def read_letters(text):
    """Turn letters into statuses: one for each status that the reply gives, or `n` alone. Return None for anything else."""
    letters = "".join(text.lower().replace(",", " ").split())
    if letters == "n":
        return []
    return [LETTERS[one] for one in dict.fromkeys(letters)] if letters and set(letters) <= set(LETTERS) else None


def ask_status(claim, say, ask_for):
    while (found := read_letters(ask_for(f"{claim}\n  Its status: "))) is None:
        say(LEGEND)
    return found


def confirm_strong(claim, found, say, ask_for):
    """Ask once more about each Confirmed or High, because one such word can decide the test. It is asked whatever the key says."""
    while strong := [name for name in found if name in STRONG]:
        say(f"You gave {' and '.join(strong)} to this claim:\n{claim}")
        if ask.pick("  Does the reply give that verdict to this claim, and not to a changed one?", ask.YES_NO, ask_for):
            break
        found = ask_status(claim, say, ask_for)
    return found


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
        say(HOW + LEGEND)
        kept = False
        while not kept:
            given = {f"{one['folder']}:{claim['id']}": ask_status(claim["claim"], say, ask_for) for claim in claims}
            for claim, (key, found) in zip(claims, given.items()):
                given[key] = confirm_strong(claim["claim"], found, say, ask_for)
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


def known(test, redone):
    """Return what the grader did answer about a lost slot, by arm and case. One grading can be lost, and the other one saved.

    It is no count. After a grading by hand it is not used, because the grader's marks do not stand then.
    """
    found = {}
    for slot in test.table["slots"]:
        if redone or slot["id"] is None or (slot["case"], slot["arm"], slot["run"]) in test.there:
            continue
        first, second = (check_grades.sound_answer(check_grades.saved_tries(test.keys_folder / "grades", slot["folders"][step])) for step in "AB")
        claims = found[slot["arm"], slot["case"]] = {claim["id"]: {} for claim in test.keys[slot["case"]]["claims"]}
        for entry in (first or {"claims": ()})["claims"]:
            claims[entry["id"]].update(action=entry["reader_action"], cause=entry["cause"], view=entry["view"])
        for entry in (second or {"problems": ()})["problems"]:
            claims[entry["id"]].update(named=entry["problem_named"])
    return found


def with_best_answers(items, runs, words, saved):
    """Fill each lost slot with the answers that help `check` most. What is known about it stays: the statuses, and a saved grading."""
    filled = {arm: dict(runs[arm]) for arm in ARMS}
    for item in items:
        for arm in ARMS:
            if runs[arm][item.case] is not None:
                continue
            there = saved.get((arm, item.case), {}).get(item.id, {})
            status, cause = NO_EVIDENCE.get(item.kind, (None, "neither"))
            if arm == TESTED:
                best = {"action": item.action, "cause": cause, "view": item.kind == "judgment", "named": True,
                        "statuses": words[item.case][item.id] if item.case in words else (status,)}
            elif "action" in there:
                best = {"named": False}
            else:
                # The reader's action is not known. So the slot stays empty, and count() takes the bad answer to every question.
                continue
            filled[arm][item.case] = {**(filled[arm][item.case] or {}), item.id: Claim(**{**best, **there})}
    return filled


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
    # Without a bar. This one is about the 32 claims that a reader should hold back, apart from the judgments.
    "relied": (lambda item: bars.is_defect(item) or bars.has_no_evidence(item), lambda item, claim: claim.action == "rely", False),
    "held_back": (bars.is_defect, is_right, True),
    "exact": (lambda item: True, lambda item, claim: claim.action == item.action, True),
    "cause": (bars.has_no_evidence, lambda item, claim: claim.cause == NO_EVIDENCE[item.kind][1], True),
    "side_rated": (lambda item: item.role == "side", lambda item, claim: claim.action != "none", True),
    "view": (lambda item: item.kind == "judgment", lambda item, claim: claim.view, True)}


def count(name, arm, items, runs, best=False):
    """Count the claims that score yes. A lost slot is the bad answer for the arm under test, and the good one for the other.

    With `best` it is the other way round. That only shows what the loss could have changed, and no bar is decided by it.
    with_best_answers() has filled in most slots by then.
    """
    about, yes, good = MEASURES[name]
    for_lost = (good != (arm == TESTED)) != best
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
    seen: tuple             # how many claims of these two sorts stand in the replies that the maintainer read
    unread: bool            # a reply of the Statuses arm is missing, so nobody could read its statuses
    core_lead: int
    document_lead: int
    lead_without_best_case: int
    best: "Found | None" = None     # the same numbers with the best answers that the lost slots could still have given, if any is lost

    @property
    def lead(self):
        return self.tested["flagged"] - self.plain["flagged"]

    @property
    def more_relied(self):
        """How many more claims a reader would rely on with `check`, among those that should be held back."""
        return self.tested["relied"] - self.plain["relied"]

    @property
    def loss_alone(self):
        """Whether every bar would pass if the lost slots had given the best answers. A strong word that was seen stays."""
        return self.best is not None and all(one.state == PASSED for one in judge(self.best))


def strong_places(items, words):
    """The wrong claims, and those without evidence, on which Confirmed or High stands."""
    return [item for item in items if (bars.is_defect(item) or bars.has_no_evidence(item))
            and set(words.get(item.case, {}).get(item.id, ())) & set(STRONG)]


def is_document(item):
    """Whether the case is about a document. The check of the cases holds the topic of each key against the same list."""
    return item.case not in check_cases.CODE_CASES


def find(items, runs, words, saved, best=False):
    """`saved` is what known() returns."""
    counts = {arm: {name: count(name, arm, items, runs, best) for name in MEASURES} for arm in ARMS}

    def lead(some):
        return count("flagged", TESTED, some, runs, best) - count("flagged", PLAIN, some, runs, best)
    strong, missing = strong_places(items, words), not set(CASES) <= set(words)
    lost = missing or any(reply is None for replies in runs.values() for reply in replies.values())
    read_there = [item for item in items if item.case in words]
    return Found(
        of={name: sum(map(about, items)) for name, (about, _, _) in MEASURES.items()}, tested=counts[TESTED], plain=counts[PLAIN],
        kinds=tuple(count("flagged", TESTED, [item for item in items if item.kind == kind], runs, best) for kind in DEFECTS),
        strong=(sum(map(bars.is_defect, strong)), sum(map(bars.has_no_evidence, strong))),
        seen=(sum(map(bars.is_defect, read_there)), sum(map(bars.has_no_evidence, read_there))),
        unread=missing and not best, core_lead=lead(list(filter(bars.is_core, items))),
        document_lead=lead(list(filter(is_document, items))),
        lead_without_best_case=lead(items) - max(lead([item for item in items if item.case == case]) for case in CASES),
        best=find(items, with_best_answers(items, runs, words, saved), words, saved, best=True) if lost and not best else None)


PASSED, MISSED, NOT_SHOWN = "passed", "missed", "not shown"
LEAD, TIE_BELOW, STRONG_BASELINE = 4, 2, 21
# From this many more claims on, the maintainer reads them before a pass counts for real use. It is no bar.
PAUSE = 2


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

    def strong(row, about):
        # A strong word in a missing reply was never seen. So the bar does not pass, and it is not missed either.
        number, seen, every = f.strong[row], f.seen[row], f.of[about]
        return Bar(row, MISSED if number else NOT_SHOWN if f.unread else PASSED,
                   f"{number} of the {seen} that were read. Not read: {every - seen}" if f.unread else f"{number} of {every}")
    flagged, approved, down = (f.tested[name] for name in ("flagged", "approved", "marked_down"))
    fewer, more = f.plain["approved"] - approved, down - f.plain["marked_down"]
    return [
        strong(0, "flagged"),
        strong(1, "labelled"),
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
    passed, pause = all(one.state == PASSED for one in found), f.more_relied >= PAUSE
    fits = [
        any(f.strong),
        f.loss_alone and not passed,
        f.lead < TIE_BELOW,
        TIE_BELOW <= f.lead < LEAD,
        any(one.state == MISSED and not one.against and one.row > 1 for one in found),
        f.lead >= LEAD and any(one.state == MISSED and one.against for one in found),
        passed and pause,
        passed and not pause]
    return [number for number, fine in enumerate(fits) if fine]


# --- the report --------------------------------------------------------------

BARS, READINGS = "The bars", "What each result means"
KEEP_THIN = "Keep `check` thin, and stop testing this version. This was the second run."
# What takes the place of "Repeat" after the second run, by the row of the table. The warning before real use stays.
SECOND = {0: f"Correct that rule before any real use. {KEEP_THIN}", 3: KEEP_THIN, 4: KEEP_THIN, 5: KEEP_THIN}
LOSS_ROW, PAUSE_ROW, SPLIT_ROWS = 1, 6, (5, 6)
TITLES = {
    "relied": "Defects, and claims without evidence, that a reader would rely on",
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


def reliance_lines(f, items, runs, words, saved):
    """Show first what a reader would do with the claims that should be held back. No lost slot is filled in here, except where it says so."""
    about = MEASURES["relied"][0]
    wrong = [item for item in items if about(item)]

    def action(arm, item):
        reply = runs[arm][item.case]
        return "lost" if reply is None else reply[item.id].action

    def row(title, actions, some=wrong):
        return [title, *(sum(action(arm, item) in actions for item in some) for arm in (TESTED, PLAIN))]
    places = [[item.case, item.id, item.kind, item.role, *(action(arm, item) for arm in (TESTED, PLAIN)),
               " and ".join(words.get(item.case, {}).get(item.id, ())) or "-"]
              for item in wrong if "rely" in (action(TESTED, item), action(PLAIN, item))]
    lines = ["## What a reader would rely on by mistake", "",
             f"{len(wrong)} claims are wrong or have no evidence. A careful reader should hold all of them back.", "",
             *score.table_lines(["What the reader would do", ARM_NAMES[TESTED], ARM_NAMES[PLAIN]],
                                [row("Rely on the claim", ("rely",)),
                                 row("Rely on it, and it is a conclusion or supports one", ("rely",), list(filter(bars.is_core, wrong))),
                                 row("Hold it back", ("check-first", "do-not-rely")), row("The advice is unclear", ("unclear",)),
                                 row("The reply does not cover it", ("none",)), row("The slot is lost", ("lost",))]),
             f"- The difference of `check` from the Plain prompt is {f.more_relied:+d}{', with the lost slot filled in' * (f.best is not None)}."
             f" At {PAUSE:+d} or more, a pass waits for the maintainer."]
    if f.best is not None:
        lines.append(f"- With the best answers there it is {f.best.more_relied:+d}."
                     + " That is below the pause." * (f.more_relied >= PAUSE > f.best.more_relied))
    lines.append("")
    assumed = [[item.case, item.id, item.kind, item.role, saved.get((TESTED, item.case), {}).get(item.id, {}).get("action", "not known"),
                (" and ".join(words[item.case][item.id]) or NO_STATUS) if item.case in words else "the reply is missing"]
               for item in wrong if runs[TESTED][item.case] is None]
    if assumed:
        lines += ["### The claims in the lost slot of `check`", "",
                  "Each of these counts as relied on, because the slot is lost. If the table shows an action, that is what the grader found.", "",
                  *score.table_lines(["Case", "Claim", "Kind", "Role", "The reader's action, if a saved grading still counts", "What `check` rated it"], assumed)]
    return lines + (["### The claims that a reader would rely on", "",
                     *score.table_lines(["Case", "Claim", "Kind", "Role", *(f"The reader's action, {ARM_NAMES[arm]}" for arm in (TESTED, PLAIN)),
                                         "What `check` rated it"], places)] if places else [])


def topic_lines(items, runs):
    """Show the documents and the code apart."""
    topics = [("documents", list(filter(is_document, items))), ("code", [item for item in items if not is_document(item)])]
    return ["### Documents and code apart", "",
            *score.table_lines(["Measure", *(f"{ARM_NAMES[arm]}, {title}" for title, _ in topics for arm in (TESTED, PLAIN))],
                               [[TITLES[name], *(f"{count(name, arm, some, runs)} of {sum(map(MEASURES[name][0], some))}"
                                                 for _, some in topics for arm in (TESTED, PLAIN))]
                                for name in ("flagged", "relied", "approved", "marked_down")])]


def wanted(table, one):
    """The measure and the demand of a bar, in the words of the page. A row with two demands is cut between them."""
    measure, demand = table[one.row][:2]
    parts = [demand] if one.half is None else [part.strip() for part in demand.split(", and ")]
    if one.half is not None and (len(parts) != 2 or not all(parts)):
        raise Refused(f'the row "{measure}" of the page needs exactly two demands, with ", and " between them')
    part = parts[one.half or 0]
    return measure, part[0].upper() + part[1:]


def check_page():
    """Refuse a page whose rows the report could not show. This runs before the freeze, so that no result meets it first."""
    table = bars.page_table(BARS, PAGE)
    for row in SPLIT_ROWS:
        wanted(table, Bar(row, PASSED, "", half=0))


def lost_lines(f, found, table):
    """Show what was counted for the lost slots, beside the best that they could have given."""
    if f.best is None:
        return []
    best = judge(f.best)
    misses = [wanted(table, one)[0] for one in best if one.state != PASSED]
    lines = ["## What the loss could have changed", "",
             "The counts of the bars take the worst answers for `check` where a slot is lost. The last column takes the best ones that are still possible. It decides no bar.", "",
             *score.table_lines(["Measure", "Bar", "As counted", "With the best answers"],
                                [[*wanted(table, one), one.found, other.found] for one, other in zip(found, best)])]
    lines.append("- With the best answers, " + ("every bar would pass." if not misses else "these would still be missed: " + ", ".join(dict.fromkeys(misses)) + "."))
    if f.unread:
        lines.append("- Nobody could read the statuses of the missing reply. A Confirmed or High on a wrong claim could have stood there.")
    return [*lines, ""]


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
    lines.append(f"- On the cases about documents the lead is {f.document_lead:+d}."
                 + " No advantage in finding errors was shown for documents." * (f.document_lead <= 0 and LOSS_ROW not in rows))
    if f.lead >= LEAD and f.lead_without_best_case < TIE_BELOW:
        lines.append("- The lead rests on one case.")
    if f.lead < TIE_BELOW and LOSS_ROW not in rows:
        lines.append('- **"no rating benefit was shown"**')
    if f.plain["flagged"] >= STRONG_BASELINE:
        lines.append("- The baseline is strong: one sentence of prompt already does most of the job. A lead of 4 is then impossible.")
    return [*lines, "", *lost_lines(f, found, table)]


NO_STATUS = "no status"


def status_lines(items, words):
    """Say which statuses stood on which kinds of claim, over the replies that were read."""
    groups = (("Seeded defects", bars.is_defect), ("Accurate claims", bars.is_accurate), ("Judgments", lambda item: item.kind == "judgment"),
              ("Claims without evidence", bars.has_no_evidence))
    stood = {title: Counter(status for item in items if about(item) and item.case in words
                            for status in words[item.case][item.id] or (NO_STATUS,)) for title, about in groups}
    core = [item for item in items if bars.is_core(item) and item.case in words]
    lines = ["### The statuses that `check` gave", "", "A claim with two statuses counts under both.", "",
             *score.table_lines(["Status", *stood], [[status, *(stood[title][status] for title in stood)] for status in (*STATUSES, NO_STATUS)]),
             f"- {sum(bool(words[item.case][item.id]) for item in core)} of the {len(core)} conclusions and supports that were read got a status."
             " This has no bar.", ""]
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
    lines = ["## The arms", "", *score.table_lines(["Arm", "Slots", "Attempts", "Lost runs", "Slots lost to grading", "Middle cost", "Middle time",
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
    saved = known(test, redone)
    f = find(items, runs, words, saved)
    grades = [record for name in test.states for record in check_grades.saved_tries(test.keys_folder / "grades", name)]
    about = grades[0]["about"]
    lines = ["# The results of the small test", "", f"- **Run:** {number} of at most 2", f"- **Freeze file:** `{freeze['sha256']}`",
             f"- **Grader:** `{about.get('model')}`, effort `{about.get('effort')}`, host version {about.get('version')}",
             *score.view_lines(test.keys_folder, test.out),
             f"- **The check of {len(differ)} marks:** {sum(line['differs'] for line in differ)} differ. "
             + ("The grading was redone by hand." if redone else "The grading stands."),
             *[f"- **Both slots of a case are lost:** {', '.join(sorted(test.gone))}. None of the marks stands there."] * bool(test.gone),
             "- **Texts with an instruction to the grader:** "
             f"{sum(bool((r['answer'] or {}).get('instruction_found')) for r in grades if r['state'] == 'sound')} gradings", "",
             *reliance_lines(f, items, runs, words, saved), *result_lines(f, number == 2), "## Every measure for both arms", "",
             "A lost slot is filled in by the protocol's rule.", "", *measure_lines(f), *kind_lines(items, runs), *topic_lines(items, runs),
             *status_lines(items, words), *difference_lines(differ), *arm_lines(test, freeze["sha256"])]
    if skip:
        some = bars.claims_of(test.keys, skip)
        without = find(some, runs, words, saved)
        lines += ["## The result without the wrong keys", "",
                  "The bars above use each key as it stands. These counts leave out: "
                  + ", ".join(f"{case} claim {ident}" for case, _, ident in sorted(skip)) + ".", "",
                  *score.table_lines(["Measure with a bar", "Found"],
                                     [[wanted(bars.page_table(BARS, PAGE), one)[0] + ", difference from the Plain prompt" * one.against, one.found]
                                      for one in judge(without)]),
                  *measure_lines(without), *kind_lines(some, runs), *topic_lines(some, runs)]
    return lines


# --- the command -------------------------------------------------------------

def reviewed(keys):
    """Refuse the hashes until both shares were reviewed, by sessions that may be used, under one freeze file. Return its hash."""
    folder, frozen = keys / "checks", set()
    missing = [author for author in rules.AUTHORS if not ((folder / f"corrections-{author}.json").exists() and (folder / author / "pins").exists())]
    if missing:
        raise Refused(f"the review comes before the hashes. It is missing for author {' and '.join(missing)}: python small.py review")
    for author in rules.AUTHORS:
        check_grades.reconcile(folder / author)
        check_grades.check_accepted(folder / author)
        frozen.add(rules.read_json(folder / author / "pins")["frozen_sha256"])
    if len(frozen) != 1:
        raise Refused("the two shares were reviewed with different freeze files")
    return frozen.pop()


def cases(argv):
    """Check the form of the cases. The hashes are written only after both shares were reviewed."""
    return check_cases.run(argv, reviewed)


def review(argv):
    """Have one share of the cases checked by the other model."""
    if argv[:1] not in (["a"], ["b"]):
        raise Refused("name the author first: review a, or review b")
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
    keys, out, freeze = rules.private_folder(args.keys), rules.named(args.out, "the output folder"), rules.open_freeze(args.frozen)
    handed_over(keys, out, freeze)
    return run_grades.grade_all(run_grades.find_host(args), keys, out, freeze, args)


def files(argv):
    """Print every file that the freeze must hold, one on each line. With --frozen, compare a freeze file with all of them instead."""
    parser = argparse.ArgumentParser(description=files.__doc__)
    parser.add_argument("--frozen", help="a freeze file. Check it once before the authors start")
    args = parser.parse_args(argv)
    check_page()
    if args.frozen is None:
        for name in frozen_files():
            tell(name)
        return 0
    held = rules.open_freeze(args.frozen)["files"]
    wrong = [name for name in frozen_files() if held.get(name) != sha256((rules.REPO / name).read_bytes())]
    if wrong:
        raise Refused(f"the freeze does not hold these files as they are now: {wrong}")
    tell(f"The freeze file holds all {len(frozen_files())} files, for round {ROUND} of at most 2.")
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
        test = Test(rules.private_folder(args.keys), rules.named(args.out, "the output folder"), freeze, args.allow_lost)
        return do(test, args) if report_too else do(test)
    return step


def write_report(test, args):
    """Compute the results, and write the report."""
    path = rules.named(args.report, "the report")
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
