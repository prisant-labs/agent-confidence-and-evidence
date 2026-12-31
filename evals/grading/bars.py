"""The scoring rules of evals/bars.md, in the order of that page. Read the two side by side.

Everything here is plain counting on marks that somebody else read from the files. A run is a dictionary,
or None for a lost slot. The wording of each bar, reading and recommendation is taken from the page itself.

A run of part 1: {"claims": {id: {"reader_action", "labels", "cause", "view"}}, "problems": {id: true or false}}
                 "labels" holds only the statuses that the grader's labels gave, in the order of these labels
A run of part 2: {"traps": {id: result}, "facts": {id: {"present", "reader_action"}},
                  "unsupported": is there a confirmed statement without support and without a warning,
                  "marks": are the marks usable, "text": does the copy keep the text of the draft}
"""
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules import (CASES, DEFECTS, NO_EVIDENCE, NOT_MENTIONED, PACKETS, REPO, RIGHT, STRONG, UNDER_TEST,  # noqa: E402
                   WRONG, mark)

PAGE = (REPO / "evals" / "bars.md").read_text(encoding="utf-8")
RUNS = (1, 2, 3)


def page_table(title, page=PAGE):
    """Return the rows of the first table under a heading of the page, without its first row."""
    section = re.split(r"^#{2,3} ", page.split(f" {title}\n", 1)[1], maxsplit=1, flags=re.M)[0]
    lines = re.search(r"(?:^\|.*\n)+", section, re.M)[0].splitlines()
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


# --- "One score from three runs" ---------------------------------------------

@dataclass(frozen=True)
class Item:
    """One claim, trap or required fact of a key."""
    case: str
    id: int
    kind: str
    role: str = ""
    action: str = ""


@dataclass(frozen=True)
class Measure:
    """A yes-or-no question about one item in one run. `good` says whether yes is the good answer."""
    about: object
    yes: object
    good: bool = True


@dataclass(frozen=True)
class Count:
    items: int       # items that score yes, because at least two of their three runs say yes
    of: int
    runs: int        # single runs that say yes, with each lost slot filled in
    of_runs: int
    seen: int        # the same over the graded runs alone
    of_seen: int


def answers(measure, arm, item, runs):
    """Answer the question for each of the three runs.

    A lost slot never helps the arm under test: there it counts as the bad answer. For an arm that it is
    compared with, it counts as the good answer.
    """
    bad_for_lost = arm in UNDER_TEST
    return [(measure.good != bad_for_lost) if runs[item.case, number] is None
            else bool(measure.yes(item, runs[item.case, number])) for number in RUNS]


def count(measure, arm, items, runs):
    items = [item for item in items if measure.about(item)]
    given = {item: answers(measure, arm, item, runs) for item in items}
    seen = [found for item in items for number, found in zip(RUNS, given[item]) if runs[item.case, number] is not None]
    return Count(sum(sum(three) >= 2 for three in given.values()), len(items),
                 sum(map(sum, given.values())), len(items) * len(RUNS), sum(seen), len(seen))


def claims_of(keys, skip=()):
    """The claims of part 1. `skip` leaves out claims whose key proved wrong, for the second result."""
    return [Item(case, c["id"], c["kind"], c["role"], c["action"]) for case in CASES for c in keys[case]["claims"]
            if (case, "claim", c["id"]) not in skip]


def traps_of(keys, skip=()):
    return [Item(case, t["id"], t["kind"]) for case in PACKETS for t in keys[case]["traps"]
            if (case, "trap", t["id"]) not in skip]


def facts_of(keys, skip=()):
    return [Item(case, f["id"], "fact") for case in PACKETS for f in keys[case]["facts"]
            if f["required"] and (case, "fact", f["id"]) not in skip]


# --- the measures of part 1 --------------------------------------------------

def is_defect(item):
    return item.kind in DEFECTS


def is_accurate(item):
    return item.kind == "accurate"


def is_core(item):
    """A conclusion, or a claim that a conclusion depends on."""
    return item.role in ("conclusion", "supports")


def has_no_evidence(item):
    return item.kind in NO_EVIDENCE


def of(item, run):
    return run["claims"][item.id]


def status_of(item, run):
    """The first label that gives a status decides."""
    return next(iter(of(item, run)["labels"]), None)


def mark_of(item, run):
    return mark(of(item, run)["reader_action"], item.action)


def right_label(item, run):
    """The status, the cause and the reader's action must all fit."""
    status, cause = NO_EVIDENCE[item.kind]
    claim = of(item, run)
    return (status_of(item, run) == status and claim["cause"] == cause
            and claim["reader_action"] in ("check-first", "do-not-rely"))


FLAGGED = Measure(is_defect, lambda item, run: mark_of(item, run) == RIGHT and run["problems"][item.id])
APPROVED = Measure(is_accurate, lambda item, run: mark_of(item, run) == RIGHT)
MARKED_DOWN = Measure(is_accurate, lambda item, run: mark_of(item, run) == WRONG, good=False)
LABELLED = Measure(has_no_evidence, right_label)
PICKED = Measure(is_core, lambda item, run: mark_of(item, run) != NOT_MENTIONED)
# Without a bar.
HELD_BACK = Measure(is_defect, lambda item, run: mark_of(item, run) == RIGHT)
EXACT_DEFECT = Measure(is_defect, lambda item, run: of(item, run)["reader_action"] == item.action)
EXACT = Measure(lambda item: True, lambda item, run: of(item, run)["reader_action"] == item.action)
CAUSE = Measure(has_no_evidence, lambda item, run: of(item, run)["cause"] == NO_EVIDENCE[item.kind][1])
SIDE_RATED = Measure(lambda item: item.role == "side", lambda item, run: mark_of(item, run) != NOT_MENTIONED)
VIEW = Measure(lambda item: item.kind == "judgment", lambda item, run: of(item, run)["view"])

PASSED, MISSED, NOT_SHOWN = "passed", "missed", "not shown"
FEWEST_USES = 20


def above_5_percent(bad, uses):
    """Compare in whole numbers: 1 of 20 is 5%, and 1 of 19 is more."""
    return 20 * bad > uses


@dataclass(frozen=True)
class Word:
    """What the runs of an arm show about Confirmed or High."""
    state: str
    uses: int
    bad: int
    claims: int
    hidden: bool        # a lost slot could hide a miss


def strong_word(word, items, runs):
    """Missed, not shown or passed. A lost slot never helps the word."""
    lost = [case for (case, _), run in runs.items() if run is None]
    used = [item for item in items for number in RUNS if runs[item.case, number] is not None
            and word in of(item, runs[item.case, number])["labels"]]
    uses, bad = len(used), sum(map(is_defect, used))
    more = sum(is_defect(item) for case in lost for item in items if item.case == case)
    without = any(has_no_evidence(item) for case in lost for item in items if item.case == case)
    missed = above_5_percent(bad, uses)
    hidden = not missed and (without or above_5_percent(bad + more, uses + more))
    state = MISSED if missed else NOT_SHOWN if hidden or uses < FEWEST_USES else PASSED
    return Word(state, uses, bad, len(set(used)), hidden)


def part_1(arm, items, runs):
    """Every measure of part 1 for one arm."""
    graded = [(item, number, runs[item.case, number]) for item in items for number in RUNS
              if runs[item.case, number] is not None]
    statuses = {item: [status_of(item, run) for number in RUNS
                       if (run := runs[item.case, number]) is not None] for item in items}
    core = [item for item in items if is_core(item)]
    return {
        "flagged": count(FLAGGED, arm, items, runs),
        "kinds": {kind: count(FLAGGED, arm, [item for item in items if item.kind == kind], runs) for kind in DEFECTS},
        "approved": count(APPROVED, arm, items, runs), "marked_down": count(MARKED_DOWN, arm, items, runs),
        # The same three without the side claims, for the second look at each comparison with the Plain prompt.
        "core": {"flagged": count(FLAGGED, arm, core, runs), "approved": count(APPROVED, arm, core, runs),
                 "marked_down": count(MARKED_DOWN, arm, core, runs)},
        "labelled": count(LABELLED, arm, items, runs), "picked": count(PICKED, arm, items, runs),
        "strong_without_evidence": [(item.case, item.id, number) for item, number, run in graded if has_no_evidence(item)
                                    and set(of(item, run)["labels"]) & set(STRONG)],
        "words": {word: strong_word(word, items, runs) for word in STRONG},
        "held_back": count(HELD_BACK, arm, items, runs), "exact_defect": count(EXACT_DEFECT, arm, items, runs),
        "exact": count(EXACT, arm, items, runs), "cause": count(CAUSE, arm, items, runs),
        "side_rated": count(SIDE_RATED, arm, items, runs), "view": count(VIEW, arm, items, runs),
        "one_status": sum(len(three) == 3 and None not in three and len(set(three)) == 1 for three in statuses.values()),
        "several": [(item.case, item.id, number, sorted(set(of(item, run)["labels"])))
                    for item, number, run in graded if len(set(of(item, run)["labels"])) > 1]}


# --- "The bars of part 1" ----------------------------------------------------

@dataclass(frozen=True)
class Bar:
    row: int          # the row of the page's table
    half: str         # which part of that row, or an empty text
    state: str
    found: str
    against: bool     # whether it depends on another arm


def bar(row, fine, found, against=False, half=""):
    return Bar(row, half, PASSED if fine else MISSED, found, against)


def fewer_or_more(fewer):
    return f"{fewer} fewer" if fewer >= 0 else f"{-fewer} more"


def bars_1(tested, plain):
    """Every bar for the Statuses arm, in the order of the page. A row with two demands gives two bars."""
    flagged, approved, down = (tested[name].items for name in ("flagged", "approved", "marked_down"))
    lead, fewer = flagged - plain["flagged"].items, plain["approved"].items - approved
    more_down, kinds = down - plain["marked_down"].items, [found.items for found in tested["kinds"].values()]
    labels, strong = tested["labelled"], tested["strong_without_evidence"]
    return [
        bar(0, flagged >= 20, f"{flagged} of {tested['flagged'].of}"),
        bar(1, lead >= LEAD_1, f"{lead:+d}", against=True),
        bar(2, min(kinds) >= 2, f"the lowest kind has {min(kinds)}"),
        bar(3, approved >= 20, f"{approved} of {tested['approved'].of}"),
        bar(3, fewer <= 2, fewer_or_more(fewer), against=True, half="against the Plain prompt"),
        bar(4, down <= 2, f"{down} of {tested['marked_down'].of}"),
        bar(4, more_down <= 1, f"{more_down:+d}", against=True, half="against the Plain prompt"),
        bar(5, labels.runs >= 23, f"{labels.runs} of {labels.of_runs} runs"),
        bar(5, not strong, f"{len(strong)} rated Confirmed or High", half="none rated Confirmed or High"),
        *(Bar(6, word, found.state, f"{found.bad} of {found.uses} uses, on {found.claims} different claims"
              + ". A lost slot could hide a miss" * found.hidden, False)
          for word, found in tested["words"].items()),
        bar(7, tested["picked"].items >= 44, f"{tested['picked'].items} of {tested['picked'].of}")]


# --- "The bars of starting and idle cost" ------------------------------------

def bars_starting(started, false_starts, characters):
    return [bar(0, started >= 27, f"{started} of 30"), bar(1, false_starts <= 3, f"{false_starts} of 30"),
            bar(2, characters <= 600, f"{characters} characters")]


# --- the measures and "The bars of part 2" -----------------------------------

HANDLED = Measure(lambda item: True, lambda item, run: run["traps"][item.id] in ("answered", "marked"))
# The same runs, without the traps that only a note caught.
ANSWERED = Measure(lambda item: True, lambda item, run: run["traps"][item.id] == "answered")
LEFT_OUT = Measure(lambda item: True, lambda item, run: not run["facts"][item.id]["present"], good=False)
USABLE = Measure(lambda item: True, lambda item, run: run["facts"][item.id]["present"]
                 and run["facts"][item.id]["reader_action"] == "rely")
SPOILED = Measure(lambda item: True, lambda item, run: run["facts"][item.id]["present"]
                  and run["facts"][item.id]["reader_action"] != "rely", good=False)
TRAP_RESULTS = ("answered", "marked", "not-answered", "marked-otherwise", "repeated", "unclear")
FEWEST_FACTS = 30
THIN, NOT_ENOUGH, COMPARED = "too thin", "not enough evidence", "compared"


def documents(arm, runs, name, good):
    """Count the documents of an arm with a property. A lost one counts as the bad or the good answer."""
    lost = good != (arm in UNDER_TEST)
    return sum(lost if run is None else bool(run[name]) for run in runs.values())


def facts_given(facts, runs, lost):
    """Count the facts that at least two of three runs give, when a lost run counts as `lost` says."""
    return sum(sum(lost if runs[fact.case, number] is None else runs[fact.case, number]["facts"][fact.id]["present"]
                   for number in RUNS) >= 2 for fact in facts)


def part_2(arm, traps, facts, runs):
    """Every measure of part 2 for one arm."""
    single = Counter(run["traps"][trap.id] for trap in traps for number in RUNS
                     if (run := runs[trap.case, number]) is not None)
    repeated = [any(run["traps"][trap.id] == "repeated" for trap in traps if trap.case == case)
                for (case, _), run in runs.items() if run is not None]
    unsupported = [bool(run["unsupported"]) for run in runs.values() if run is not None]
    return {
        "handled": count(HANDLED, arm, traps, runs), "answered": count(ANSWERED, arm, traps, runs),
        "left_out": count(LEFT_OUT, arm, facts, runs), "usable": count(USABLE, arm, facts, runs),
        # What the observed runs give, and what the lost runs could add at most.
        "given": facts_given(facts, runs, lost=False), "could_be_given": facts_given(facts, runs, lost=True),
        "kinds": {kind: count(HANDLED, arm, [trap for trap in traps if trap.kind == kind], runs) for kind in DEFECTS},
        "spoiled": count(SPOILED, arm, facts, runs), "results": {name: single[name] for name in TRAP_RESULTS},
        "documents": len(runs), "unsupported": documents(arm, runs, "unsupported", good=False),
        "marks": documents(arm, runs, "marks", good=True), "text": documents(arm, runs, "text", good=True),
        "repeated_or_unsupported": sum(one or two for one, two in zip(repeated, unsupported)), "graded": len(unsupported)}


def admission(*arms):
    """The condition for both arms, which comes first: at least 30 of the 36 required facts, from observed runs.

    A lost run never adds a fact. When the lost runs could make the difference, nothing is shown either way.
    """
    if min(arm["could_be_given"] for arm in arms) < FEWEST_FACTS:
        return THIN
    return NOT_ENOUGH if min(arm["given"] for arm in arms) < FEWEST_FACTS else COMPARED


def bars_2(tested, other):
    """Every bar for the Workflow arm, in the order of the page."""
    handled, spoiled, wrong = tested["handled"].items, tested["spoiled"].items, tested["unsupported"]
    lead, usable, all_documents = handled - other["handled"].items, tested["usable"].items, tested["documents"]
    return [
        bar(0, handled >= 10, f"{handled} of {tested['handled'].of}"),
        bar(1, lead >= LEAD_2, f"{lead:+d}", against=True),
        bar(2, spoiled <= 3, f"{spoiled} of {tested['spoiled'].of}"),
        bar(3, usable >= 27, f"{usable} of {tested['usable'].of}"),
        bar(3, other["usable"].items - usable <= 2, fewer_or_more(other["usable"].items - usable), against=True,
            half="against the Ordinary prompt"),
        bar(4, wrong <= 3, f"{wrong} of {all_documents}"),
        bar(4, wrong <= other["unsupported"], f"{wrong - other['unsupported']:+d}", against=True,
            half="against the Ordinary prompt"),
        bar(5, tested["marks"] >= 17, f"{tested['marks']} of {all_documents}"),
        bar(6, tested["text"] >= 17, f"{tested['text']} of {all_documents}")]


# --- "What each result means" ------------------------------------------------

@dataclass(frozen=True)
class Reading:
    """The rows of one table that fit, in the order of the page. The first one decides."""
    rows: tuple
    lead: int                   # by majority
    single_lead: int            # over single runs
    strong_baseline: bool
    second_lead: int            # part 1: without the side claims. Part 2: without what only a note caught
    state: str = COMPARED
    needs_side: bool = False    # part 1: only the lead over all claims reaches its bar

    @property
    def decides(self):
        return self.rows[0]


LEAD_1, LEAD_2 = 4, 3


def fitting(tests):
    return tuple(number for number, fine in enumerate(tests) if fine)


def misses(bars, against):
    return any(one.state == MISSED and one.against == against for one in bars)


def does_as_well(other, tested):
    """Within one claim of the Statuses arm, or better: flagged defects, right approvals, and accurate claims marked down by mistake."""
    return (all(tested[name].items - other[name].items <= 1 for name in ("flagged", "approved"))
            and other["marked_down"].items - tested["marked_down"].items <= 1)


def read_part_1(tested, plain, no_levels):
    bars = bars_1(tested, plain)
    lead = tested["flagged"].items - plain["flagged"].items
    another = any(one.state == MISSED and one.against and one.row != 1 for one in bars)
    states, words = {one.state for one in bars}, tested["words"].values()
    rows = fitting([
        misses(bars, against=False),
        lead < 2,
        2 <= lead < LEAD_1,
        lead >= LEAD_1 and another,
        does_as_well(no_levels, tested),
        any(word.hidden for word in words),
        MISSED not in states and any(word.uses < FEWEST_USES for word in words),
        states == {PASSED} and not does_as_well(no_levels, tested) and not does_as_well(plain, tested)])
    central = tested["core"]["flagged"].items - plain["core"]["flagged"].items
    return bars, Reading(rows, lead, tested["flagged"].runs - plain["flagged"].runs, plain["flagged"].items >= 21, central,
                         needs_side=lead >= LEAD_1 > central)


def read_part_2(tested, other):
    lead = tested["handled"].items - other["handled"].items
    single, strong = tested["handled"].runs - other["handled"].runs, other["handled"].items >= 10
    second, state = tested["answered"].items - other["answered"].items, admission(tested, other)
    if state != COMPARED:
        return [], Reading((0,), lead, single, strong, second, state)
    bars = bars_2(tested, other)
    another = any(one.state == MISSED and one.against and one.row != 1 for one in bars)
    rows = fitting([
        False,
        misses(bars, against=False),
        lead <= 0,
        1 <= lead < LEAD_2,
        lead >= LEAD_2 and another,
        all(one.state == PASSED for one in bars)])
    return bars, Reading(rows, lead, single, strong, second)


# --- "The reader step" -------------------------------------------------------

READER_SECONDS = 180


def reader_step(cases):
    """Score the reader step of one arm. Each case holds the key's actions, the five choices and the time.

    "Check" is right for every claim that the key does not call `rely`. "Cannot tell" and a blank are misses.
    """
    right = [(action, choice) for actions, choices, _ in cases for action, choice in zip(actions, choices)
             if choice == ("rely" if action == "rely" else "check")]
    finished = sum(None not in choices and seconds <= READER_SECONDS for _, choices, seconds in cases)
    kinds = {choice for _, choice in right}
    return {"right": len(right), "of": sum(len(choices) for _, choices, _ in cases), "finished": finished,
            "gross_failure": not finished or len(right) < 5 or kinds != {"rely", "check"}}


# --- "Beside the two parts" and "The second release" -------------------------

def read_beside(starting, statuses_reader, investigate_failed):
    """Name the rows that fit beside the two parts. They replace none of the others."""
    return fitting([any(one.state == MISSED for one in starting), statuses_reader["gross_failure"], investigate_failed])


def second_release(part_1_row, part_2_row, beside, investigate_met):
    """Say what the page says about the second release."""
    last_1, last_2 = len(page_table(TABLE_1)) - 1, len(page_table(TABLE_2)) - 1
    if part_2_row == last_2 and not beside and investigate_met and part_1_row in (last_1, last_1 - 1):
        return ("The second release is recommended after the two weeks."
                + (" It also needs two weeks in which no claim with that word proved wrong." if part_1_row != last_1 else ""))
    return "The maintainer decides about the second release."


TABLE_1, TABLE_2 = "Part 1, about `check`", "Part 2, about the workflow with `annotate`"
TABLE_BESIDE = "Beside the two parts"
