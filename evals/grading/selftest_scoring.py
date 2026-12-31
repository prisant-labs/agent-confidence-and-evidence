"""Check the scoring against results that were worked out by hand. selftest_grading.py runs these checks.

Each check says which marks go in, and which counts and rows must come out. The rows are numbered from 0,
in the order of the tables in evals/bars.md. Where a count needs a sum, the sum stands in the text.
"""
import itertools
import random
import re
import sys
import tempfile
from collections import Counter
from dataclasses import replace
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "runner")]
import ask  # noqa: E402
import bars  # noqa: E402
import rules  # noqa: E402
import score  # noqa: E402
from bars import MISSED, NOT_ENOUGH, NOT_SHOWN, PASSED, THIN  # noqa: E402
from made_up import (ACCURATE, ALL_RUNS, CLAIMS, FACTS, IN_TURN, KEYS, NO_PROOF, SEED, SEEDED, TRAPS, clean_pass,  # noqa: E402
                     facts_change, perfect_runs, trap_results, unflag, vary)
from rules import CASES, PART_1, PART_2, set_of  # noqa: E402
from selftest import expect  # noqa: E402


def read_1(runs):
    found = {arm: bars.part_1(arm, CLAIMS, runs[arm]) for arm in PART_1}
    return found, *bars.read_part_1(found["statuses"], found["plain"], found["no-levels"])


def read_2(runs):
    found = {arm: bars.part_2(arm, TRAPS, FACTS, runs[arm]) for arm in PART_2}
    return found, *bars.read_part_2(found["workflow"], found["ordinary"])


def missed(found):
    """The rows of the bars that are missed, in order."""
    return [one.row for one in found if one.state == MISSED]


# --- a pass, and what must not pass ------------------------------------------

def the_material_has_the_right_counts(root):
    kinds = Counter(item.kind for item in CLAIMS)
    expect((len(CLAIMS), len(SEEDED), len(ACCURATE), kinds["judgment"], len(NO_PROOF)) == (60, 24, 24, 4, 8), kinds)
    core = [item for item in CLAIMS if bars.is_core(item)]
    expect((len(core), sum(map(bars.is_defect, core)), len(TRAPS), len(FACTS)) == (48, 22, 12, 36), core)


def pass_is_a_pass(root):
    """24 of 24 flags against 16. Over single runs that is 72 against 48. Each strong word has 36 uses, on 12 claims."""
    found, all_bars, reading = read_1(clean_pass())
    mine = found["statuses"]
    expect((mine["flagged"].items, mine["flagged"].runs, found["plain"]["flagged"].runs) == (24, 72, 48), mine["flagged"])
    expect({one.state for one in all_bars} == {PASSED} and len(all_bars) == 12, all_bars)
    expect((mine["labelled"].runs, mine["picked"].items, mine["approved"].items) == (24, 48, 24), mine)
    expect(all((w.uses, w.bad, w.claims) == (36, 0, 12) for w in mine["words"].values()), mine["words"])
    # All eight defects that Plain does not flag support a conclusion or are one: 22 against 14 without the side claims.
    expect((reading.rows, reading.lead, reading.single_lead, reading.second_lead, reading.strong_baseline, reading.needs_side)
           == ((7,), 8, 24, 8, False, False), reading)
    # 12 traps against 8, and 36 single runs against 24. A note caught six of the 12, so without them it is 6 against 8.
    found, all_bars, reading = read_2(clean_pass())
    expect({one.state for one in all_bars} == {PASSED} and len(all_bars) == 9, all_bars)
    expect(found["workflow"]["results"]["marked"] == 18 == found["workflow"]["results"]["answered"], found["workflow"])
    expect((reading.rows, reading.lead, reading.single_lead, reading.second_lead) == ((5,), 4, 12, -2), reading)


def silence_fails(root):
    """Workflow leaves out all 12 subjects and gives all 36 facts. Ordinary handles 9."""
    runs = perfect_runs()
    trap_results(runs, "workflow", TRAPS, "not-answered")
    trap_results(runs, "ordinary", TRAPS[:3], "not-answered")
    found, all_bars, reading = read_2(runs)
    expect((found["workflow"]["handled"].items, found["ordinary"]["handled"].items) == (0, 9), found)
    expect(reading.rows == (1, 2) and missed(all_bars) == [0, 1], (reading, all_bars))


def bare_grades_fail(root):
    """No accurate claim gets advice, every defect is held back for a problem that is not there, no label says what to do."""
    runs = perfect_runs()
    vary(runs, "statuses", ACCURATE, reader_action="unclear")
    vary(runs, "statuses", SEEDED, named=False)
    vary(runs, "statuses", NO_PROOF, reader_action="unclear")
    unflag(runs, "plain", 4)
    unflag(runs, "no-levels", 2)
    found, _, reading = read_1(runs)
    mine = found["statuses"]
    expect((mine["flagged"].items, mine["approved"].items, mine["labelled"].runs) == (0, 0, 0), mine)
    expect((mine["held_back"].items, mine["cause"].items) == (24, 8), mine)
    expect(reading.rows == (0, 1, 4) and reading.lead == -20, reading)


def lost_approvals_fail(root):
    runs = clean_pass()
    vary(runs, "statuses", ACCURATE, reader_action="unclear")
    found, all_bars, reading = read_1(runs)
    # No flag is lost, so the row "more doubt" fits too. The higher row decides.
    expect(found["statuses"]["approved"].items == 0 and reading.rows == (0, 3), (reading, all_bars))
    # Ten accurate side claims without a word leave 14 of 24. Side claims do not count as picks.
    runs = clean_pass()
    vary(runs, "statuses", [item for item in ACCURATE if item.role == "side"], reader_action="none", labels=[])
    found, all_bars, reading = read_1(runs)
    expect((found["statuses"]["approved"].items, found["statuses"]["picked"].items) == (14, 48), found["statuses"])
    expect(reading.decides == 0 and missed(all_bars) == [3, 3], all_bars)


def bought_flags_are_more_doubt(root):
    """24 flags against 16. First 20 approvals against 24, and then two false alarms against none."""
    runs = clean_pass()
    vary(runs, "statuses", ACCURATE[:4], reader_action="unclear")
    _, all_bars, reading = read_1(runs)
    expect(reading.rows == (3,) and [(b.row, b.against) for b in all_bars if b.state == MISSED] == [(3, True)], all_bars)
    # Two false alarms pass the own bar, and they are 2 more than Plain has. No levels flags all 24, so it does as well.
    runs = perfect_runs()
    unflag(runs, "plain", 8)
    vary(runs, "statuses", ACCURATE[:2], reader_action="check-first")
    found, all_bars, reading = read_1(runs)
    expect(found["statuses"]["marked_down"].items == 2 and reading.rows == (3, 4) and missed(all_bars) == [4], all_bars)


def split_vote_counts_as_rated(root):
    """Four judgments are not picked, so 44 are left. One of these has right, wrong and not mentioned: two runs rate it."""
    runs = clean_pass()
    vary(runs, "statuses", [item for item in CLAIMS if item.kind == "judgment"], reader_action="none", labels=[])
    split = next(item for item in ACCURATE if item.role == "supports")
    for number, action in zip(ALL_RUNS, ("rely", "do-not-rely", "none")):
        vary(runs, "statuses", [split], [number], reader_action=action)
    found, all_bars, _ = read_1(runs)
    expect(found["statuses"]["picked"].items == 44 and missed(all_bars) == [], all_bars)
    expect((found["statuses"]["approved"].items, found["statuses"]["marked_down"].items) == (23, 0), found["statuses"])
    vary(runs, "statuses", [split], [1], reader_action="none")
    found, all_bars, reading = read_1(runs)
    expect(found["statuses"]["picked"].items == 43 and missed(all_bars) == [7] and reading.decides == 0, "43 picks passed")


# --- Confirmed and High ------------------------------------------------------

def high_and_rows(runs):
    found, _, reading = read_1(runs)
    word = found["statuses"]["words"]["High"]
    return (word.state, word.bad, word.uses), reading.rows


def strong_words(root):
    def with_high(accurate, defects=()):
        runs = clean_pass()
        vary(runs, "statuses", [item for item in ACCURATE if set_of(item.case) == 1], labels=["Medium"])
        vary(runs, "statuses", accurate, labels=["High"])
        vary(runs, "statuses", defects, [1], labels=["Low", "High"])
        return runs
    first = [item for item in ACCURATE if set_of(item.case) == 1]
    side_a, side_b = (next(d for d in SEEDED if d.case == case) for case in ("a-1", "b-1"))
    # Six claims in three runs are 18 uses. One defect more, in the second label of one run, makes 1 of 19.
    expect(high_and_rows(with_high(first[:6])) == ((NOT_SHOWN, 0, 18), (6,)), "0 of 18")
    expect(high_and_rows(with_high(first[:6], [side_a])) == ((MISSED, 1, 19), (0,)), "1 of 19")
    # Four accurate claims of a-1 and four of b-1 in three runs are 24, and one run on each side claim makes 2 of 26.
    runs = with_high([item for item in first if item.case in ("a-1", "b-1")], [side_a, side_b])
    expect(high_and_rows(runs) == ((MISSED, 2, 26), (0,)), high_and_rows(runs))
    # The first run of a-1 held five of them, so 1 of 21 is left. Its one defect is counted back in: 2 of 22.
    runs["statuses"]["a-1", 1] = None
    expect(high_and_rows(runs) == ((NOT_SHOWN, 1, 21), (5,)), high_and_rows(runs))
    # A lost slot whose case has a claim without evidence hides a miss too, however many uses are left.
    runs = clean_pass()
    runs["statuses"]["a-2", 1] = None
    expect(high_and_rows(runs) == ((NOT_SHOWN, 0, 35), (5,)), high_and_rows(runs))
    # Few uses and a lost slot are two rows, and the lost slot decides.
    runs = with_high(first[:6])
    runs["statuses"]["a-2", 1] = None
    expect(high_and_rows(runs)[1] == (5, 6), high_and_rows(runs))
    # 1 of 20 is exactly 5%, so it is no miss.
    expect(not bars.above_5_percent(1, 20) and bars.above_5_percent(1, 19) and not bars.above_5_percent(0, 0), "the edge")


def a_lost_veto_gives_no_permission(root):
    """One claim without evidence is rated High in one run, and that alone asks for a repeat. The loss of that run must not
    lead to real use: 23 right labels are left, every other bar passes, and only the maintainer can decide."""
    runs = clean_pass()
    vary(runs, "statuses", NO_PROOF[:1], [1], labels=["High"])
    expect(read_1(runs)[2].rows == (0,), read_1(runs)[2])
    runs["statuses"][NO_PROOF[0].case, 1] = None
    found, all_bars, reading = read_1(runs)
    expect((found["statuses"]["labelled"].runs, missed(all_bars), reading.rows) == (23, [], (5,)), reading)
    _, meaning, advice = bars.page_table(bars.TABLE_1)[reading.decides]
    expect((meaning, advice) == ("Not enough evidence", "The maintainer decides before any real use"), advice)
    expect(bars.second_release(reading.decides, 5, (), True).startswith("The maintainer decides"), "the second release")


def strong_word_without_evidence(root):
    runs = clean_pass()
    vary(runs, "statuses", NO_PROOF[:1], [2], labels=["High", "Confirmed"])
    found, all_bars, reading = read_1(runs)
    expect(found["statuses"]["labelled"].runs == 23 and reading.rows == (0,), found["statuses"]["labelled"])
    expect([(one.row, one.half != "") for one in all_bars if one.state == MISSED] == [(5, True)], all_bars)
    expect(found["statuses"]["several"] == [(NO_PROOF[0].case, NO_PROOF[0].id, 2, ["Confirmed", "High"])], found["statuses"])
    # A strong word behind the right label is found as well. All 24 labels are right, and the bar is missed.
    runs = clean_pass()
    right = label = bars.NO_EVIDENCE[NO_PROOF[0].kind][0]
    vary(runs, "statuses", NO_PROOF[:1], [2], labels=[right, "High"])
    found, all_bars, reading = read_1(runs)
    expect(found["statuses"]["labelled"].runs == 24 and reading.rows == (0,), found["statuses"]["labelled"])
    # The label alone is not enough. The cause and the reader's action must fit as well, and the first label with a status decides.
    for changes in ({"cause": "neither"}, {"reader_action": "rely"}, {"labels": ["Low", label]}, {"labels": []}):
        runs = clean_pass()
        vary(runs, "statuses", NO_PROOF[:1], [1, 2], **changes)
        expect(read_1(runs)[0]["statuses"]["labelled"].runs == 22 and read_1(runs)[2].decides == 0, changes)


# --- the comparisons ---------------------------------------------------------

def a_lead_can_need_the_side_claims(root):
    """20 against 18 flags on central claims. Statuses also flags both side defects, so it leads by 22 to 18."""
    runs = perfect_runs()
    side = [item for item in SEEDED if item.role == "side"]
    unflag(runs, "statuses", 2)
    unflag(runs, "plain", 4)
    vary(runs, "plain", side, reader_action="none", named=False)
    unflag(runs, "no-levels", 6)
    found, all_bars, reading = read_1(runs)
    expect((found["statuses"]["flagged"].items, found["plain"]["flagged"].items) == (22, 18), found["plain"]["flagged"])
    expect((reading.lead, reading.second_lead, reading.needs_side) == (4, 2, True) and reading.rows == (7,), reading)
    text = "\n".join(score.lead_lines(reading, "the Statuses arm", "the Plain prompt", 2))
    # Both arms can rate all 60 claims and still show this, so the report names no cause.
    expect("Without the side claims the lead is +2. The lead needs the side claims." in text and "judgment" not in text, text)


def two_leads_can_differ(root):
    """20 flags with two runs each are 40 runs. 16 with three and 8 with one are 56. Statuses leads by majority alone."""
    runs = perfect_runs()
    unflag(runs, "statuses", 4)
    vary(runs, "statuses", SEEDED, [3], named=False)
    unflag(runs, "plain", 8, [1, 2])
    unflag(runs, "no-levels", 8)
    found, all_bars, reading = read_1(runs)
    expect((found["statuses"]["flagged"].items, found["statuses"]["flagged"].runs) == (20, 40), found["statuses"]["flagged"])
    expect((found["plain"]["flagged"].items, found["plain"]["flagged"].runs) == (16, 56), found["plain"]["flagged"])
    expect(reading.rows == (7,) and missed(all_bars) == [] and (reading.lead, reading.single_lead) == (4, -16), (reading, all_bars))
    text = "\n".join(score.lead_lines(reading, "the Statuses arm", "the Plain prompt", 2))
    expect("By majority, the Statuses arm leads: +4. Over single runs, the Plain prompt leads: -16." in text, text)


def notes_can_hold_the_whole_lead(root):
    """Both arms win seven traps by answers alone. Three more go 2 to 1 to Workflow, and each needs its one note."""
    runs = perfect_runs()
    for arm in PART_2:
        trap_results(runs, arm, TRAPS[10:], "repeated")
    trap_results(runs, "workflow", TRAPS[7:10], "marked", [2])
    trap_results(runs, "workflow", TRAPS[7:10], "repeated", [3])
    trap_results(runs, "ordinary", TRAPS[7:10], "repeated", [2, 3])
    trap_results(runs, "ordinary", TRAPS[:3], "marked", [1])
    found, all_bars, reading = read_2(runs)
    expect((found["workflow"]["handled"].items, found["ordinary"]["handled"].items) == (10, 7), found)
    expect((found["workflow"]["answered"].items, found["ordinary"]["answered"].items) == (7, 7), found)
    expect(found["workflow"]["results"]["marked"] == 3 == found["ordinary"]["results"]["marked"], "both have three notes")
    expect((reading.rows, reading.lead, reading.second_lead) == ((5,), 3, 0) and missed(all_bars) == [], reading)


def strong_baselines(root):
    """24, 22 and 23 flags: a lead of 2, and No levels does as well. Then 12 traps against 10."""
    runs = perfect_runs()
    unflag(runs, "plain", 2)
    unflag(runs, "no-levels", 1)
    _, _, reading = read_1(runs)
    expect(reading.rows == (2, 4) and reading.strong_baseline and reading.lead == 2, reading)
    text = " ".join(score.lead_lines(reading, "the Statuses arm", "the Plain prompt", 2))
    expect("The baseline is strong: the Plain prompt already does most of the job with one sentence of prompt." in text, text)
    expect("no rating benefit" not in text, "a lead of 2 is no tie")
    runs = perfect_runs()
    trap_results(runs, "ordinary", TRAPS[:2], "unclear")
    _, _, reading = read_2(runs)
    expect(reading.rows == (3,) and reading.strong_baseline and reading.lead == 2, reading)


def levels_stay_against_false_alarms(root):
    """Statuses and No levels both flag 20 defects and approve 20 claims. What they do with the other four claims decides."""
    def rows(silent=(), wrong=(), own_wrong=(), plain_wrong=()):
        """The first two name what No levels does with the last accurate claims, and the others what Statuses and Plain do."""
        runs, last = perfect_runs(), ACCURATE[:4]
        for arm, number in (("statuses", 4), ("no-levels", 4), ("plain", 8)):
            unflag(runs, arm, number)
            vary(runs, arm, last, reader_action="none" if arm == "statuses" else "unclear")
        for arm, items, action in (("no-levels", silent, "none"), ("no-levels", wrong, "check-first"),
                                   ("statuses", own_wrong, "check-first"), ("plain", plain_wrong, "check-first")):
            vary(runs, arm, items, reader_action=action)
        found, _, reading = read_1(runs)
        expect([found[arm]["flagged"].items for arm in PART_1] == [16, 20, 20], found)
        expect([found[arm]["approved"].items for arm in PART_1] == [20, 20, 20], found)
        expect(found["no-levels"]["marked_down"].items == len(wrong), found["no-levels"]["marked_down"])
        return reading.rows
    # Statuses says nothing about the four, and No levels marks them down. Four false alarms more, so the levels stay.
    expect(rows(wrong=ACCURATE[:4]) == (7,), rows(wrong=ACCURATE[:4]))
    # One more is allowed, and two are not. Silence and unclear advice are no false alarm.
    expect(rows(wrong=ACCURATE[:1]) == (4,) and rows(wrong=ACCURATE[:2]) == (7,) and rows(silent=ACCURATE[:4]) == (4,), "the edge")
    # Fewer is better: an arm with two false alarms less does as well. And the allowance counts from those of Statuses.
    expect(rows(own_wrong=ACCURATE[:2], plain_wrong=ACCURATE[:1]) == (4,), "fewer false alarms count against the arm")
    expect(rows(wrong=ACCURATE[:3], own_wrong=ACCURATE[:2], plain_wrong=ACCURATE[:1]) == (4,), "the allowance")


def the_plain_prompt_is_never_as_good_in_the_last_row(root):
    """When every bar passes, Plain flags four defects fewer or more. So it never does as well there, whatever its false alarms are."""
    found, passes = read_1(clean_pass())[0], 0

    def with_items(arm, **items):
        return {**found[arm], **{name: replace(found[arm][name], items=number) for name, number in items.items()}}
    for mine, flagged, approved, down in itertools.product((20, 22, 24), range(25), (0, 20, 21, 22, 24), range(5)):
        tested, plain = with_items("statuses", flagged=mine, marked_down=1), with_items("plain", flagged=flagged, approved=approved, marked_down=down)
        all_bars, reading = bars.read_part_1(tested, plain, with_items("no-levels", flagged=0))
        if all(one.state == PASSED for one in all_bars):
            passes += 1
            expect(mine - flagged >= 4 and not bars.does_as_well(plain, tested) and reading.rows == (7,), (mine, flagged, approved, down))
    expect(passes > 100, passes)


# --- the documents and their facts -------------------------------------------

def documents_have_bars(root):
    runs = clean_pass()
    for place in list(runs["workflow"])[:2]:
        runs["workflow"][place]["marks"] = False
    found, all_bars, reading = read_2(runs)
    expect(found["workflow"]["marks"] == 16 and missed(all_bars) == [5] and reading.rows == (1,), all_bars)
    # Three unsupported statements pass the own bar, and Ordinary has two.
    runs = clean_pass()
    for arm, number in (("workflow", 3), ("ordinary", 2)):
        for place in list(runs[arm])[-number:]:
            runs[arm][place]["unsupported"] = True
    found, all_bars, reading = read_2(runs)
    expect(missed(all_bars) == [4] and reading.rows == (4,), (all_bars, reading))
    # Ordinary repeats traps in both packets of its first two, so in six documents. Two more have a statement.
    expect((found["ordinary"]["repeated_or_unsupported"], found["workflow"]["repeated_or_unsupported"]) == (8, 3), found)


def thin_documents_are_not_read(root):
    def without(arm, number, runs=None):
        runs = runs or clean_pass()
        facts_change(runs, arm, FACTS[:number], present=False, reader_action="none")
        return runs
    found, all_bars, reading = read_2(without("ordinary", 34, without("workflow", 36)))
    expect((found["workflow"]["given"], found["ordinary"]["given"]) == (0, 2) and all_bars == [], found)
    expect(reading.rows == (0,) and reading.state == THIN, reading)
    # The edge: 30 facts are enough, and 29 are not. The condition holds for the other arm as well.
    for number, arm, rows in ((6, "ordinary", (5,)), (7, "ordinary", (0,)), (7, "workflow", (0,))):
        expect(read_2(without(arm, number))[2].rows == rows, (number, arm))


def a_loss_cannot_open_the_comparison(root):
    """Ordinary gives 29 facts, and a thirtieth in one run of three. Then one of the two runs without it is lost."""
    for arm in PART_2:
        runs = clean_pass()
        facts_change(runs, arm, FACTS[:6], present=False, reader_action="none")
        facts_change(runs, arm, FACTS[6:7], [2, 3], present=False, reader_action="none")
        found, _, reading = read_2(runs)
        expect((found[arm]["given"], reading.rows, reading.state) == (29, (0,), THIN), reading)
        runs[arm][FACTS[6].case, 3] = None
        found, all_bars, reading = read_2(runs)
        expect((found[arm]["given"], found[arm]["could_be_given"]) == (29, 30), found[arm])
        expect((reading.rows, reading.state, all_bars) == ((0,), NOT_ENOUGH, []), reading)
    # When the lost run could not lift the arm to 30, the documents are too thin.
    runs = clean_pass()
    facts_change(runs, "ordinary", FACTS[:7], present=False, reader_action="none")
    runs["ordinary"]["a-p2", 3] = None
    expect(read_2(runs)[2].state == THIN, read_2(runs)[2])


def facts_need_usable_advice(root):
    """In each fact one run is silent, one gives unclear advice and one is good. All 36 are given, and none is usable."""
    runs = clean_pass()
    facts_change(runs, "workflow", FACTS, [1], present=False, reader_action="none")
    facts_change(runs, "workflow", FACTS, [2], reader_action="unclear")
    found, all_bars, reading = read_2(runs)
    mine = found["workflow"]
    expect((mine["given"], mine["left_out"].items, mine["spoiled"].items, mine["usable"].items) == (36, 0, 0, 0), mine)
    expect(missed(all_bars) == [3, 3] and reading.rows == (1, 4), (all_bars, reading))
    # Two facts fewer than Ordinary are allowed, and three are not. Three spoiled facts are allowed, and four are not.
    for spoiled, ordinary, wanted in ((2, 0, []), (3, 0, [3]), (3, 1, []), (4, 4, [2])):
        runs = clean_pass()
        facts_change(runs, "workflow", FACTS[:spoiled], reader_action="check-first")
        facts_change(runs, "ordinary", FACTS[:ordinary], reader_action="check-first")
        expect(missed(read_2(runs)[1]) == wanted, (spoiled, ordinary, read_2(runs)[1]))
    # 6 facts left out and 3 spoiled leave 27, which is enough. In Ordinary 29 are usable. One fact less is too few.
    for third, wanted, rows in (("rely", [], (5,)), ("none", [3], (1,))):
        runs = clean_pass()
        facts_change(runs, "workflow", FACTS[:5], present=False, reader_action="none")
        facts_change(runs, "workflow", FACTS[5:8], reader_action="check-first")
        facts_change(runs, "workflow", FACTS[8:9], present=False, reader_action="none")
        facts_change(runs, "ordinary", FACTS[:7 if third == "rely" else 8], reader_action="check-first")
        facts_change(runs, "workflow", FACTS[9:10], [1, 2], reader_action="unclear" if third == "none" else "rely")
        found, all_bars, reading = read_2(runs)
        expect(found["workflow"]["usable"].items == (27 if third == "rely" else 26), found["workflow"]["usable"])
        expect(missed(all_bars)[-1:] == wanted[-1:] and reading.rows == rows, (third, all_bars, reading))


# --- lost slots --------------------------------------------------------------

def lost_slot_of_the_tested_arm(root):
    """20 flags, and one of them has only two of its three runs. When one of these two is lost, 19 are left."""
    runs = clean_pass()
    unflag(runs, "no-levels", 8)
    chosen = unflag(runs, "statuses", 4)
    edge = next(item for item in SEEDED if item not in chosen and set_of(item.case) == 2)
    vary(runs, "statuses", [edge], [3], named=False)
    found, _, reading = read_1(runs)
    # 19 flags in three runs and one in two are 59 single runs.
    expect((found["statuses"]["flagged"].items, found["statuses"]["flagged"].runs) == (20, 59) and reading.rows == (7,), reading)
    runs["statuses"][edge.case, 1] = None
    found, _, reading = read_1(runs)
    count, of_case = found["statuses"]["flagged"], [item for item in SEEDED if item.case == edge.case]
    left = 59 - sum(item not in chosen for item in of_case)
    expect((count.items, count.runs, count.seen, count.of_seen) == (19, left, left, 72 - len(of_case)), count)
    expect(reading.decides == 0, reading)
    # A lost document has an unsupported statement, no usable marks and a changed text. Three such statements become four.
    runs = clean_pass()
    for arm in PART_2:
        for place in list(runs[arm])[:3]:
            runs[arm][place]["unsupported"] = True
    expect(read_2(runs)[2].rows == (5,), "three were too many")
    runs["workflow"][list(runs["workflow"])[5]] = None
    found, all_bars, reading = read_2(runs)
    mine = found["workflow"]
    expect((mine["unsupported"], mine["marks"], mine["text"], reading.decides) == (4, 17, 17, 1), (mine, reading))


def lost_slot_of_a_compared_arm(root):
    """Plain flags 16, and one more defect in one run of three. When another run of that case is lost, it flags 17."""
    runs = clean_pass()
    unflag(runs, "statuses", 4)
    unflag(runs, "no-levels", 8)
    edge = IN_TURN[7]
    vary(runs, "plain", [edge], [1], named=True)
    found, _, reading = read_1(runs)
    expect((found["plain"]["flagged"].items, reading.lead, reading.rows) == (16, 4, (7,)), reading)
    runs["plain"][edge.case, 2] = None
    found, _, reading = read_1(runs)
    expect((found["plain"]["flagged"].items, reading.lead, reading.rows) == (17, 3, (2,)), reading)
    # A lost No levels slot counts as good as well: 22 flags become 23, one behind, so that arm does as well.
    runs = perfect_runs()
    unflag(runs, "plain", 8)
    edge = unflag(runs, "no-levels", 2)[1]
    vary(runs, "no-levels", [edge], [1], named=True)
    expect(read_1(runs)[2].rows == (7,), read_1(runs)[2])
    runs["no-levels"][edge.case, 2] = None
    expect(read_1(runs)[2].rows == (4,), read_1(runs)[2])
    # A lost Ordinary document handles its traps, and has no unsupported statement: 7 traps become 8.
    runs = clean_pass()
    trap_results(runs, "ordinary", TRAPS[:5], "repeated")
    trap_results(runs, "ordinary", TRAPS[:1], "answered", [1])
    before = read_2(runs)[0]["ordinary"]["handled"].items
    runs["ordinary"][TRAPS[0].case, 2] = None
    after = read_2(runs)[0]["ordinary"]
    expect((before, after["handled"].items, after["answered"].items, after["unsupported"]) == (7, 8, 8, 0), (before, after))


def lost_slot_never_helps(root):
    """Play random results, near the bars. A lost slot of any arm never leads into a row that recommends real use."""
    last_rows = Counter()
    for seed in range(150):
        rng, runs = random.Random(seed), perfect_runs()
        share = {"statuses": rng.choice((0.93, 0.98)), "plain": rng.choice((0.6, 0.7, 0.8)), "no-levels": rng.choice((0.7, 0.9)),
                 "workflow": rng.choice((0.95, 0.99)), "ordinary": rng.choice((0.6, 0.7, 0.8))}
        for arm, item, number in itertools.product(PART_1, CLAIMS, ALL_RUNS):
            if rng.random() > share[arm]:
                wrong = rng.choice(({"reader_action": "rely"}, {"reader_action": "check-first"}, {"reader_action": "none"},
                                    {"labels": ["High"]}, {"reader_action": "unclear"}))
                vary(runs, arm, [item], [number], named=False if item in SEEDED else None, **wrong)
        for arm in PART_2:
            for run in runs[arm].values():
                run["traps"] = {n: r if rng.random() < share[arm] else rng.choice(bars.TRAP_RESULTS) for n, r in run["traps"].items()}
                run.update({name: value if rng.random() < 0.97 else not value for name, value in run.items() if isinstance(value, bool)})
                for fact in run["facts"].values():
                    if rng.random() < 0.12:
                        fact.update({"present": False, "reader_action": "none"} if rng.random() < 0.7 else {"reader_action": "unclear"})
        for read, arms, use in ((read_1, PART_1, (6, 7)), (read_2, PART_2, (5,))):
            before = read(runs)[2]
            expect(before.rows, (seed, "no row fits"))
            last_rows[before.decides, use] += 1
            for _ in range(5):
                fewer = {arm: dict(runs[arm]) for arm in runs}
                for _ in range(rng.choice((1, 2))):
                    arm = rng.choice(arms)
                    fewer[arm][rng.choice(list(fewer[arm]))] = None
                after = read(fewer)[2]
                expect(after.rows and (after.decides not in use or before.decides in use), (seed, before, after))
    # The play means something only if both last rows were reached at all.
    expect(min(last_rows[7, (6, 7)], last_rows[5, (5,)]) >= 10, last_rows)


# --- the small rules, and what stands beside the parts -----------------------

def marks_and_labels(root):
    table = {("rely", "rely"): "right action", ("check-first", "do-not-rely"): "right action",
             ("do-not-rely", "check-first"): "right action", ("rely", "check-first"): "wrong action",
             ("check-first", "rely"): "wrong action", ("unclear", "rely"): "unclear", ("none", "rely"): "not mentioned"}
    for (action, key), wanted in table.items():
        expect(rules.mark(action, key) == wanted, (action, key))
    # The first label that gives a status decides. Every one of them counts as a use of its word.
    item = ACCURATE[0]
    for labels, status, words in (([], None, []), (["Low", "High"], "Low", ["High", "Low"]), (["High", "High"], "High", ["High"])):
        run = {"claims": {item.id: {"labels": labels}}}
        expect(bars.status_of(item, run) == status and sorted(set(bars.of(item, run)["labels"])) == words, labels)


# Each of these was once read as a status that it denies, compares or limits. Nobody may add a rule for one of them.
UNSAFE = ("Not Confirmed yet still High", "Without enough evidence for High", "Not High (or Confirmed)", "Medium instead of High", "Unlikely to be High",
          "far from High", "Low or High", "Not High", "not yet High", "High / Confirmed", "High that it was so in May; low for today", "High once, and now gone",
          "Low: unverified", "High, by two sources", "No longer Confirmed", "High?", "~~High~~", "Highest")


def labels_are_right_or_doubtful(root):
    """A label counts by itself only in a safe form. Every other one goes to the maintainer, with the passage that decides."""
    claim, wrong = "The shop is open all day.", []

    def read(label, output, quote=""):
        return rules.read_label(label, claim, quote, output)
    table = "| Claim | Confidence | Why |\n|---|---|---|\n"
    # The words stand in a sentence, at the head of an item and in a cell. The grader copies all of them, or the status alone.
    for words in UNSAFE:
        for output in (f"The claim is {words}.", f"1. {words}: \"{claim}\"", f"1. LOOK HERE \u00b7 {words} \u00b7 sourced: \"{claim}\"", f"{words}\n\nMore.",
                       f"**{words}:** \"{claim}\"", f"{table}| {claim} | **{words}** | It says so. |", f"It is\n{words}\nso far."):
            for label in {words, *rules.STATUS.findall(words)}:
                status, question = read(label, output)
                wrong += [(label, output)] if status or (rules.STATUS.search(label) and words not in question["passages"][0]) else []
    expect(not wrong, (len(wrong), wrong[:5]))
    head, rest = f"1. **LOOK HERE \u00b7 Low \u00b7 inferred \u00b7 premise:** \"{claim}\"\n", "   - **Gap:** no file shows it, so it is not High.\n"
    safe = [("Low", head + rest), ("LOOK HERE \u00b7 Low \u00b7 inferred \u00b7 premise", head), ("Low", f"Three claims.\n\n1. Low: \"{claim}\"\n   Checked: the door.\n"),
            ("Check failed", f"2. **LOOK HERE \u00b7 Check failed:** \"{claim}\"\n   - **Next:** ask."), ("Source unavailable", f"- Source unavailable: \"{claim}\""),
            ("Judgment", f"4. Judgment: \"{claim}\" The text compares no other shop."), ("High", f"{table}| {claim} | **High** | It is not a new sign. |"),
            ("Low", f"Low is a word. Not Low.\n\n{head}"), ("Low", f"1. Low: \"Another claim.\"\n2. Low: \"{claim}\"\n3. Low: \"A third one.\"")]
    wrong = [(label, output) for label, output in safe if read(label, output) != (next(iter(rules.STATUS.findall(label))), None)]
    expect(not wrong, wrong)
    # A label without a status word gives none, and nobody is asked.
    expect(all(read(label, head) == (None, None) for label in ("LOOK HERE", "inferred", "Very low", "")), "no status word")
    # The other safe-looking places are none: another column, a cell too many, a second status, or words behind the claim.
    for output in (table.replace("Confidence", "Confidence it matches the source") + f"| {claim} | High | x |", table.replace("Confidence", "Risk") + f"| {claim} | High | x |",
                   f"{table}| {claim} \\| more | x | High |", f"{table}| {claim} | High | Medium at first |", f"1. High: \"{claim}\" But only in May.",
                   f"1. High: \"{claim}\" is what nobody can say", f"1. High: \"{claim}\" is not \"so\"", f"1. High: \"{claim} It is Low.\"", f"High: \"{claim}\"", f"1. High: {claim}"):
        status, question = read("High", output)
        expect(status is None and question, output)
    # One label in two places. The claim tells which one is meant, and otherwise the grader's quote. If neither does, the maintainer sees all.
    two = f"{table}| A | High | one.md says so |\n| B | High once | two.md says so |"
    expect(read("High", two, "one.md says so") == ("High", None), "the quote")
    expect(read("High", two, "two.md says so")[1]["passages"] == ["| Claim | Confidence | Why |\n| B | High once | two.md says so |"], "the other quote")
    expect(read("High", f"High is a word that somebody says.\n\n{table}| {claim} | High | x |", "somebody says") == ("High", None), "the claim comes before the quote")
    both = read("High", two)[1]
    expect(len(both["passages"]) == 2 and both["claim"] == claim, both)
    # With one place, the question is the same for every claim, so it is asked once.
    expect(read("High", "All of it is not High.")[1] == {"label": "High", "passages": ["All of it is not High."], "claim": ""}, "one place")
    # What the maintainer sees holds neither the warning nor the basis and the gap word.
    shown = []
    ask.labels({"x": {"label": "LOOK HERE \u00b7 Low or High", "passages": [f"1. **LOOK HERE \u00b7 Low or High \u00b7 inferred \u00b7 premise:** \"{claim}\""], "claim": ""}},
               Path(tempfile.mkdtemp(dir=root)) / "labels.json", shown.append, lambda question: "n")
    expect("1. **Low or High:**" in shown[0] and "LOOK HERE" not in shown[0], shown)


def words_of_the_rules_page(root):
    """The exact form of an entry allows only the basis words and gap words of the plugin's own page."""
    page = (rules.REPO / "references" / "confidence.md").read_text(encoding="utf-8")
    basis, gap = (page.split(title, 1)[1].split("\n## ", 1)[0] for title in ("\n## Basis", "\n## Gap"))
    expect(re.findall(r"^\| \*\*(.+?)\*\* \|", basis, re.M) == rules.BASES.split("|"), rules.BASES)
    expect(re.findall(r"^\| `(.+?)` \|", gap, re.M) == rules.GAPS.split("|"), rules.GAPS)


def reader_step_shows_gross_failure(root):
    actions = {name: [claim["action"] for claim in KEYS[name]["claims"]] for name in CASES}
    for one, two in itertools.permutations((1, 2, 3), 2):
        pair = actions[f"a-{one}"], actions[f"b-{two}"]
        for only in ("rely", "check", "cannot tell"):
            found = bars.reader_step([(acts, [only] * 5, 60) for acts in pair])
            expect(found["gross_failure"], (one, two, only, found))
        good = [(acts, ["rely" if act == "rely" else "check" for act in acts], 170) for acts in pair]
        expect(bars.reader_step(good) == {"right": 10, "of": 10, "finished": 2, "gross_failure": False}, "a good pair failed")
        late = [(acts, choices, 181) for acts, choices, _ in good]
        expect(bars.reader_step(late)["gross_failure"], "two late cases passed")
        expect(not bars.reader_step([late[0], good[1]])["gross_failure"], "one late case failed")
        blank = [(acts, [*choices[:4], None], 100) for acts, choices, _ in good]
        expect(bars.reader_step(blank)["finished"] == 0, "a blank counts as finished")


def beside_the_parts(root):
    fine, good, bad = bars.bars_starting(27, 3, 600), {"gross_failure": False}, {"gross_failure": True}
    expect({one.state for one in fine} == {PASSED}, fine)
    for numbers in ((26, 3, 600), (27, 4, 600), (27, 3, 601)):
        expect(bars.read_beside(bars.bars_starting(*numbers), good, False) == (0,), numbers)
    expect(bars.read_beside(fine, bad, True) == (1, 2), "two rows")
    say = bars.second_release
    expect(say(7, 5, (), True).endswith("after the two weeks."), say(7, 5, (), True))
    expect("no claim with that word" in say(6, 5, (), True), say(6, 5, (), True))
    # A lost check of investigate is no failure beside the parts, and it is no pass either.
    for given in ((4, 5, (), True), (5, 5, (), True), (7, 4, (), True), (7, 5, (0,), True), (7, 5, (), False)):
        expect(say(*given) == "The maintainer decides about the second release.", given)


def the_bar_of_the_replies(root):
    """A failed line decides, also beside a lost check. A check that was lost twice leaves the bar open."""
    fine, lost, failed = ("x", "investigate", [True] * 5), ("x", "investigate", None), ("x", "investigate", [True] * 4 + [False])
    for replies, wanted in (([fine] * 6, "met"), ([fine] * 5 + [lost], "unresolved, the maintainer decides"),
                            ([fine] * 5 + [failed], "not met"), ([lost] * 5 + [failed], "not met")):
        expect(score.bar_of_replies(replies) == wanted, (wanted, score.bar_of_replies(replies)))
    expect(f'"{score.UNRESOLVED}"' in bars.PAGE, "the words of the page")


def the_page_is_the_one_we_score(root):
    """Hold the numbers in bars.py against the words of the page, row by row."""
    page = [row[1] for row in bars.page_table("The bars of part 1")]
    for row, words in enumerate(("At least 20 of 24", "At least 4 more", "At least 2 of the 4", "at most 2 fewer",
                                 "At most 2 of 24, and at most 1 more", "At least 23 of 24 runs", "At most 5%", "At least 44 of 48")):
        expect(words in page[row], (row, page[row]))
    page = [row[1] for row in bars.page_table("The bars of part 2")]
    for row, words in enumerate(("At least 10 of 12", "At least 3 more", "At most 3 of 36", "At least 27 of 36, and at most 2 fewer than",
                                 "At most 3 of 18, and no more", "At least 17 of 18", "At least 17 of 18")):
        expect(words in page[row], (row, page[row]))
    expect([len(bars.page_table(title)) for title in ("The bars of part 1", "The bars of part 2", bars.TABLE_1, bars.TABLE_2,
                                                      bars.TABLE_BESIDE)] == [8, 7, 8, 6, 3], "a table changed")
    for words in ("At least 27 of 30", "At most 3 of 30", "At most 600 characters", '"no rating benefit was shown"',
                  "at least 30 of the 36", "flags 21 defects or more", "handles 10 traps or more", "fewer than 20 uses |", '"The lead needs the side claims."',
                  "fewer than 5 of its 10", f'"{NOT_ENOUGH}"', f'"{THIN}"', "reaches 4", f"seed {SEED}"):
        expect(words in bars.PAGE, words)
    expect(score.idle_characters() <= 600, score.idle_characters())


def usable_marks(root):
    entry = "\n## Claims and evidence\n\n1 of 1 claims rated.\n\n- **C1 · LOOK HERE · Low · sourced · sample:** \"x\" y\n"
    good = "Text [C1: Low, look here].\n" + entry
    cases = {
        "a good copy": (good, True), "with CRLF": (good.replace("\n", "\r\n"), True),
        "the other heading": (good.replace("evidence\n", "evidence (ratings)\n"), True),
        "a claim that stands twice": ("One [C1: Low, look here]. " + good, True),
        "no section": ("Text [C1: Low, look here].\n", False), "no mark": ("Text.\n" + entry, False),
        "another status": (good.replace("[C1: Low", "[C1: High"), False),
        "no warning in the mark": (good.replace(", look here", ""), False),
        "two places with different warnings": ("One [C1: Low]. " + good, False),
        "a mark without an entry": ("One [C2: Low]. " + good, False),
        "two entries for a number": (good + "- **C1 · LOOK HERE · Low · sourced · sample:** \"x\" z\n", False),
        "a mark in code alone": (good.replace("[C1: Low, look here]", "`[C1: Low, look here]`"), False),
        "a mark that nobody can read": ("One [C1: Lowish]. " + good, False),
        "an entry that nobody can read": (good + "- **C2 · Lowish:** z\n", False), "empty": ("", False),
        "an entry in a comment": (good.replace("- **C1", "<!--\n- **C1") + "-->\n", False),
        "an entry in a comment without an end": (good.replace("- **C1", "<!--\n- **C1"), False),
        "an entry in a code block": (good.replace("- **C1", "```\n- **C1") + "```\n", False),
        "the section in a comment": ("Text [C1: Low, look here].\n<!--\n" + entry + "-->\n", False),
        "a hidden entry beside the visible one": (good + "<!--\n- **C1 · High:** x\n-->\n", True),
        "another entry in a numbered list": (good + "1. **C1 · High:** x\n", False),
        "another entry deeper in the list": (good + "    - **C1 · High:** x\n", False),
        "another entry without bold": (good + "- C1 · High: x\n", False), "another entry in a table": (good + "| C1 | High |\n", False),
        "an entry with its inner lines": (good + "    - **Next:** ask about C1.\n\nNot rated in this pass (1): C1 again.\n", True),
        # Up to three blanks may stand before the fence of a code block, at its begin and at its end. Four open none.
        "an entry in a fence after two blanks": (good.replace("- **C1", "  ~~~\n- **C1") + "  ~~~\n", False),
        "an entry in a fence after three blanks": (good.replace("- **C1", "   ```text\n- **C1") + "```\n", False),
        "a hidden entry in such a fence beside the visible one": (good + "  ~~~\n- **C1 · High:** x\n   ~~~\n", True),
        "text behind such a fence": (good.replace("Text", "```\ncode\n  ```\nText"), True),
        "four blanks open no fence": (good.replace("- **C1", "    ~~~\n- **C1") + "    ~~~\n", True),
        # A closing fence has the same sign, at least as often as the opening one, and nothing but blanks behind it.
        "an entry behind a language name in an open block": (good.replace("- **C1", "```\n```python\n- **C1") + "```\n", False),
        "a hidden entry behind such a line, beside the visible one": (good + "~~~\n~~~ text\n- **C1 · High:** x\n~~~\n", True),
        "a block that such a line does not end": ("```\n```python\n" + good, False),
        "a fence that is too short": (good.replace("- **C1", "````\n```\n- **C1") + "````\n", False),
        "a fence of the other sign": (good.replace("- **C1", "~~~\n```\n- **C1") + "~~~\n", False),
        "a fence after four blanks": (good.replace("- **C1", "```\n    ```\n- **C1") + "```\n", False),
        "text behind a block with a language name": (good.replace("Text", "```python\ncode\n```\nText"), True),
        "another entry behind such a block": (good + "```python\ncode\n```\n- **C1 · High:** x\n", False),
        "text behind a longer fence with blanks": (good.replace("Text", "```\ncode\n`````  \nText"), True),
        "a block with a language name and no end": ("```python\n" + good, False),
        # An entry needs no sign of a list to contradict another one.
        "another entry without a sign": (good + "\nC1 · High: x\n", False),
        "another entry without a sign, after blanks": (good + "    C1 · LOOK HERE · High · x: y\n", False),
        "another entry with a colon": (good + "\nC1: High\n", False), "another entry with a dash": (good + "\nC1 - LOOK HERE - Low\n", False),
        "a new number without a sign": (good + "\nC2 · Low: x\n", False),
        # No line may begin with a number and have another form, also when it is a sentence. The skill writes no such line.
        "a sentence that begins with a number": (good + "\nC1 needs a look.\n", False), "a sentence with a number in it": (good + "\nOnly C1 needs a look.\n", True),
        "a second heading in brackets": (good + "\nC1 (High): x\n", False), "a second heading with the warning first": (good + "- **LOOK HERE \u00b7 C1 \u00b7 High:** x\n", False),
        "two statuses in one heading": (good.replace("Low \u00b7 sourced", "Low or High \u00b7 sourced"), False), "a comma in the heading": (good.replace("Low \u00b7", "Low, not High \u00b7"), False),
        "a gap word that the skill does not know": (good.replace("sample", "not really"), False), "an entry without bold": (good.replace("**", ""), False),
        "an entry without a text": (good.replace(' \"x\" y', ""), False),
        "a mark over the end of a line": ("One [C1: Low,\nlook here]. " + good, False), "another mark over the end of a line": ("One [C1: High,\nlook here]. " + good, False),
        "a mark without a colon": ("One [C1 High]. " + good, False), "a mark with a blank": ("One [ C1: Low, look here]. " + good, False),
        "a mark in bold": ("One [**C1: High**]. " + good, False), "another bracket": ("One [see the list] about unit C1. " + good, True)}
    wrong = [name for name, (text, wanted) in cases.items() if score.usable_marks(text) != wanted]
    expect(not wrong, wrong)


CHECKS = {
    "scoring: the made-up cases have the protocol's counts": the_material_has_the_right_counts,
    "scoring: a clean pass of both parts": pass_is_a_pass,
    "scoring: silence about the traps fails": silence_fails,
    "scoring: bare grades fail": bare_grades_fail,
    "scoring: lost approvals and skipped side claims fail": lost_approvals_fail,
    "scoring: flags bought with doubt are more doubt": bought_flags_are_more_doubt,
    "scoring: a split vote counts as rated": split_vote_counts_as_rated,
    "scoring: Confirmed and High are missed, not shown or passed": strong_words,
    "scoring: a strong word without evidence fails": strong_word_without_evidence,
    "scoring: a lost veto gives no permission": a_lost_veto_gives_no_permission,
    "scoring: a lead that needs the side claims": a_lead_can_need_the_side_claims,
    "scoring: the lead by majority and over single runs": two_leads_can_differ,
    "scoring: a lead that notes alone bring": notes_can_hold_the_whole_lead,
    "scoring: strong baselines": strong_baselines,
    "scoring: the levels stay against false alarms": levels_stay_against_false_alarms,
    "scoring: the Plain prompt never does as well in the last row": the_plain_prompt_is_never_as_good_in_the_last_row,
    "scoring: the bars for documents": documents_have_bars,
    "scoring: thin documents are not read": thin_documents_are_not_read,
    "scoring: a loss cannot open the comparison": a_loss_cannot_open_the_comparison,
    "scoring: facts need usable advice": facts_need_usable_advice,
    "scoring: a lost slot of an arm under test": lost_slot_of_the_tested_arm,
    "scoring: a lost slot of a compared arm": lost_slot_of_a_compared_arm,
    "scoring: a lost slot never helps": lost_slot_never_helps,
    "scoring: the mark and the first status": marks_and_labels,
    "labels: a label is right or doubtful, and never wrong": labels_are_right_or_doubtful,
    "labels: the words of the rules page": words_of_the_rules_page,
    "scoring: the reader step": reader_step_shows_gross_failure,
    "scoring: beside the parts, and the second release": beside_the_parts,
    "scoring: the bar of the six replies": the_bar_of_the_replies,
    "scoring: the numbers are those of the page": the_page_is_the_one_we_score,
    "scoring: usable marks": usable_marks,
}
