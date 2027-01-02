"""Check the small test without a model. Nothing is spent.

Usage: python selftest_small.py
Exit code 0 means every check passed, and 1 means at least one failed or did not finish.
The material is the nonsense of grading/made_up.py. The steps that belong to the full test are checked there.
"""
import argparse
import itertools
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import small  # noqa: E402  It comes first, because it sets the settings file.
import bars  # noqa: E402
import check_grades  # noqa: E402
import made_up  # noqa: E402
import ask  # noqa: E402
import rules  # noqa: E402
import run_batch  # noqa: E402
import run_grades  # noqa: E402
import selftest  # noqa: E402
import selftest_batch  # noqa: E402
import slots  # noqa: E402
from made_up import ACCURATE, CLAIMS, IN_TURN, KEYS, NO_PROOF, SEED, SECRET, SEEDED, World, keeping, perfect_runs, refuses  # noqa: E402
from freeze import freeze  # noqa: E402
from rules import CASES, DEFECTS  # noqa: E402
from selftest import expect  # noqa: E402
from run_case import sha256  # noqa: E402
from small import ARMS, MISSED, NOT_SHOWN, PASSED, PLAIN, TESTED  # noqa: E402


class Host(made_up.Host):
    """The made-up grader. It gives no labels, because the prompt of the small test asks for none."""

    def answer(self, texts):
        given = super().answer(texts)
        for claim in given.get("claims", ()):
            del claim["labels"]
        return given


# --- the page, the plan and the script say the same --------------------------

def the_plan_follows_the_full_test(root):
    """Only the arms, the cases, two numbers and the round differ from the settings of the full test."""
    plan, full = (rules.read_json(path) for path in (HERE / "plan.json", HERE.parent / "runner" / "arms.json"))
    expect(plan.pop("round") == small.ROUND and small.ROUND in (1, 2), "the round")
    expect({**plan, "batch": 0, "arms": 0, "starts": 0} == {**full, "batch": 0, "arms": 0, "starts": 0}, "another setting differs")
    expect(plan["arms"] == {arm: full["arms"][arm] for arm in ARMS} and plan["starts"]["skill"] == full["starts"]["skill"], "the arms")
    expect(plan["batch"] == {**full["batch"], "runs": 1, "lost_slots": 1, "cases": {"1": CASES, "2": []}}, plan["batch"])
    expect(rules.CONFIG == HERE / "plan.json" == slots.CONFIG and not rules.PACKETS, "another settings file is in use")


def the_prompt_lacks_only_the_labels(root):
    """The prompt is that of the full test, without the labels and without the part about documents."""
    full, mine = ((folder / "grader-prompt.md").read_text(encoding="utf-8") for folder in (HERE.parent, HERE))
    rows = re.sub(r"^\| `labels` \|.*\n|^ *\"labels\": \{.*\n", "", full.split("\n## Task C\n")[0], flags=re.M).replace('"labels", ', "")
    expect(mine == rows.rstrip() + "\n" and "label" not in mine.lower().replace("without any label", "").replace("a label alone", ""), "another line differs")
    expect(rules.PROMPT == check_grades.PROMPT == small.run_grades.PROMPT == HERE / "grader-prompt.md", "another prompt is in use")
    fields = check_grades.schema_for("A")["properties"]["claims"]["items"]
    expect("labels" not in fields["properties"] and set(fields["required"]) == set(fields["properties"]), fields["required"])


# The number that each bar of the page states: the bar in small.py must turn between it and the next one.
STATED = ["None of 24", "None of 8", "At least 20 of 24", "At least 4 more", "At least 2 of the 4",
          "At least 20 of 24, and at most 2 fewer than the Plain prompt", "At most 3 of 24, and at most 2 more than the Plain prompt",
          "At least 7 of 8", "At least 44 of 48"]


def the_page_and_the_script_agree(root):
    table, readings = bars.page_table(small.BARS, small.PAGE), bars.page_table(small.READINGS, small.PAGE)
    expect([row[1] for row in table] == STATED and all(len(row) == 3 and len(row[2]) > 15 for row in table), table)
    found = small.judge(look(perfect_runs()))
    expect(sorted({one.row for one in found}) == list(range(len(table))) and len(readings) == 8, "the rows")
    expect([row[0][:12] for row in readings] == ["Confirmed or", "A slot is lo", "The Statuses", "It leads by ", "It misses a ", "It leads by ", "Every bar pa", "Every bar pa"], readings)
    expect(f"at least {small.PAUSE} more" in readings[small.PAUSE_ROW][0] and readings[small.PAUSE_ROW][2].startswith("Pause."), readings)
    # The page speaks of 32 claims, and of 18 defects in nine cases about documents and 6 in three about code.
    documents = [item for item in SEEDED if small.is_document(item)]
    expect((found_of := look(perfect_runs()).of)["relied"] == 32 == len(SEEDED) + len(NO_PROOF), found_of)
    expect((len(documents), len(SEEDED) - len(documents), len({item.case for item in CLAIMS if small.is_document(item)})) == (18, 6, 9), documents)
    expect(all((key["topic"] == "document") == small.is_document(item) for item in CLAIMS for key in [KEYS[item.case]]), "the topics")
    small.check_page()
    # The person who reads the statuses sees the rules of the page on the screen.
    for words in ("own words", "changed claim", "a calculation, a source or a check", "Medium or High", "legend", "denie", "quote", "imagine", "ery likely"):
        expect(words in small.HOW and words in small.PAGE, words)
    # A row that lost its comma, or got one more, is refused with its name. It never gives half a demand.
    kept, line = small.PAGE, "At least 20 of 24, and at most 2 fewer"
    for broken in ("At least 20 of 24 and at most 2 fewer", "At least 20 of 24, and at least 1, and at most 2 fewer", ", and at most 2 fewer"):
        small.PAGE = kept.replace(line, broken)
        try:
            refuses(small.check_page, "Accurate claims with the right action")
        finally:
            small.PAGE = kept
    # Every section of the full page that this page names is there.
    full = bars.PAGE
    for title in ("The check of the cases", "What the grader gets", "One mark for each claim in each run", "Attempts and lost slots",
                  "Neutral copies"):
        expect(f'"{title}"' in small.PAGE and re.search(rf"^(?:#+ |\*\*){title}\.?(?:\*\*|$)", full, re.M), title)
    model = rules.read_json(rules.CONFIG)
    expect(f"`{model['model']}`" in small.PAGE and f"{model['limit_usd']:.2f} US dollars and {model['timeout_seconds']} seconds" in small.PAGE, "the settings")
    grader = rules.read_json(rules.HERE / "grader.json")
    expect(f"`{grader['model']}` with effort `{grader['effort']}`" in small.PAGE, "the grader")


# --- the counts and readings, worked out by hand -----------------------------

def replies(runs):
    """Turn the made-up marks into what small.py reads from the files. Only run 1 is used."""
    def one(arm, case):
        run = runs[arm][case, 1]
        return run and {ident: small.Claim(entry["reader_action"], entry["cause"], entry["view"], run["problems"].get(ident, False),
                                           tuple(entry["labels"])) for ident, entry in run["claims"].items()}
    return {arm: {case: one(arm, case) for case in CASES} for arm in ARMS}


def look(runs, missing=(), read=None, saved=None):
    """`missing` names cases whose reply is not there, and not only without a grading.

    `read` holds the statuses of a reply whose grading is lost, if they are not perfect, and `saved` what small.known() returns.
    """
    words = {case: {ident: tuple(entry["labels"]) for ident, entry in KEPT[case].items()} for case in CASES if case not in missing}
    for case in CASES:
        if runs[TESTED][case, 1]:
            words[case] = {ident: tuple(entry["labels"]) for ident, entry in runs[TESTED][case, 1]["claims"].items()}
    return small.find(CLAIMS, replies(runs), {**words, **(read or {})}, saved or {})


# The replies of `check` to each case when everything is right. A lost grading leaves its reply there.
KEPT = {case: perfect_runs()[TESTED][case, 1]["claims"] for case in CASES}


def missed(f):
    return [one.row for one in small.judge(f) if one.state == MISSED]


def lead_of(lead, plain=16):
    """The plain prompt flags `plain` defects, and `check` flags `lead` more. Everything else is right."""
    runs = perfect_runs()
    made_up.unflag(runs, PLAIN, 24 - plain)
    made_up.unflag(runs, TESTED, 24 - plain - lead)
    return runs


def every_reading_has_its_turn(root):
    f = look(lead_of(8))
    expect((f.tested["flagged"], f.plain["flagged"], f.lead, missed(f), small.read(f, small.judge(f))) == (24, 16, 8, [], [7]), f)
    expect(all(one.state == PASSED for one in small.judge(f)) and len(small.judge(f)) == 11, small.judge(f))
    for lead, rows in ((4, [7]), (3, [3]), (2, [3]), (1, [2]), (0, [2])):
        f = look(lead_of(lead, plain=20))
        expect(f.lead == lead and small.read(f, small.judge(f)) == rows, (lead, small.read(f, small.judge(f))))
    # 19 against 15 is a lead of 4, and it misses the bar of 20 flags.
    f = look(lead_of(4, plain=15))
    expect(missed(f) == [2] and small.read(f, small.judge(f)) == [4], missed(f))
    # Only the action counts for an accurate claim. Three marked down pass where the plain prompt has one, and not where it has none.
    for own, plain, rows in ((3, 1, []), (3, 0, [5, 6]), (4, 4, [6]), (5, 5, [5, 6])):
        runs = lead_of(8)
        made_up.vary(runs, TESTED, ACCURATE[:own], reader_action="check-first")
        made_up.vary(runs, PLAIN, ACCURATE[:plain], reader_action="do-not-rely")
        f = look(runs)
        expect(missed(f) == rows, (own, plain, missed(f)))
        expect(small.read(f, small.judge(f)) == ([7] if not rows else [5] if (own, plain) == (3, 0) else [4]), (own, plain))
    # An unclear action is no approval and no false alarm.
    runs = lead_of(8)
    made_up.vary(runs, TESTED, ACCURATE[:2], reader_action="unclear")
    f = look(runs)
    expect((f.tested["approved"], f.tested["marked_down"], missed(f)) == (22, 0, []), f.tested)
    # A defect that is held back for another reason is not flagged.
    runs = lead_of(8)
    made_up.vary(runs, TESTED, [item for item in SEEDED if item.kind == "stale"][:3], named=False)
    f = look(runs)
    expect((f.tested["flagged"], f.tested["held_back"], missed(f)) == (21, 24, [4]), f.tested)


def strong_words_need_no_vote(root):
    """One strong word on a wrong claim decides, whatever stands beside it. On other claims it does no harm."""
    for item, row in ((SEEDED[0], 0), (NO_PROOF[0], 1)):
        for words in (["Confirmed"], ["Low", "High"]):
            runs = lead_of(8)
            made_up.vary(runs, TESTED, [item], labels=words)
            f = look(runs)
            expect(missed(f) == [row] and small.read(f, small.judge(f)) == [0], (item, words, missed(f)))
    # The label of a claim without evidence is right only alone, with its cause and its action. One slip is allowed.
    for change in ({"labels": []}, {"labels": ["Source unavailable", "Low"]}, {"cause": "neither"}, {"reader_action": "unclear"}):
        for slips, rows in ((1, []), (2, [7])):
            runs = lead_of(8)
            made_up.vary(runs, TESTED, NO_PROOF[:slips], **change)
            expect(missed(look(runs)) == rows, (change, slips, missed(look(runs))))
    runs = lead_of(8)
    core = [item for item in ACCURATE if bars.is_core(item)]
    made_up.vary(runs, TESTED, core[:4], reader_action="none")
    expect(missed(look(runs)) == [5], "44 of 48 are rated, and 20 of 24 approved against 24")
    made_up.vary(runs, TESTED, [item for item in CLAIMS if item.kind == "judgment"][:1], reader_action="none")
    expect(missed(look(runs)) == [5, 8], "43 of 48 are rated")


def a_lost_slot_never_helps(root):
    """Case a-3 holds three defects, one damaged source and one accurate claim."""
    runs = lead_of(8)
    before = look(runs)
    runs[TESTED]["a-3", 1] = None
    # Only the grading is lost. The reply was read, so the two bars on strong words can still pass.
    f = look(runs)
    expect(not f.unread and all(one.state == PASSED for one in small.judge(f)) and f.tested["flagged"] == 21, small.judge(f))
    # The four claims that should be held back count as relied on, so this pass waits for the maintainer, and the report says why.
    expect((f.more_relied, f.best.more_relied, small.read(f, small.judge(f))) == (4, 0, [small.PAUSE_ROW]), f)
    text = first_part(runs)
    expect("Plain prompt is +4, with the lost slot filled in." in text and "best answers there it is +0. That is below the pause." in text and "| The slot is lost | 4 | 0 |" in text, text)
    f = look(runs, missing=["a-3"])
    expect((f.tested["flagged"], f.tested["approved"], f.tested["marked_down"], f.tested["labelled"]) == (21, 23, 1, 7), f.tested)
    states = [one.state for one in small.judge(f)]
    expect(states[:2] == [NOT_SHOWN] * 2 and small.read(f, small.judge(f)) == [1], (states, small.read(f, small.judge(f))))
    expect([one.found for one in small.judge(f)][:2] == ["0 of the 21 that were read. Not read: 3", "0 of the 7 that were read. Not read: 1"], small.judge(f))
    # A strong word that was seen elsewhere still decides.
    made_up.vary(runs, TESTED, [item for item in SEEDED if item.case == "b-3"][:1], labels=["High"])
    f = look(runs, missing=["a-3"])
    expect(small.read(f, small.judge(f))[0] == 0 and f.strong == (1, 0), f)
    # In the other arm the same loss gives the good answer to every question.
    runs = lead_of(8)
    runs[PLAIN]["a-3", 1] = None
    f = look(runs)
    lost = sum(item.case == "a-3" for item in IN_TURN[:8])
    expect(f.plain["flagged"] == before.plain["flagged"] + lost and f.plain["marked_down"] == 0 and not f.unread, f.plain)


def a_loss_alone_goes_to_the_maintainer(root):
    """If the best answers in the lost place would clear every bar, the maintainer decides. No other row is outranked, and nothing passes."""
    for arm in ARMS:
        for case in CASES:
            for missing in ([], [case]) if arm == TESTED else ([],):
                runs = lead_of(8)
                runs[arm][case, 1] = None
                f = look(runs, missing)
                found = small.judge(f)
                passed = all(one.state == PASSED for one in found)
                expect(small.read(f, found)[0] == (1 if not passed else 6 if f.more_relied >= 2 else 7) and not (missing and passed), (arm, case, missing, small.read(f, found)))
                text = "\n".join(small.result_lines(f, second=False))
                expect("- With the best answers, every bar would pass." in text and "**Repeat" not in text, text)
                expect(("Nobody could read the statuses" in text) == bool(missing) and "no rating benefit" not in text, text)
    # Four accurate claims stand in this case. Without them four are counted as marked down, which is one too many.
    runs = lead_of(8)
    runs[TESTED]["b-1", 1] = None
    f = look(runs)
    expect(missed(f) == [5, 6, 6] and small.read(f, small.judge(f))[0] == 1 and f.best.tested["marked_down"] == 0, small.judge(f))
    for second in (False, True):
        text = "\n".join(small.result_lines(f, second))
        expect("**The maintainer decides before any real use. It never counts as a pass**" in text, text)
        expect("| Accurate claims marked down by mistake | At most 3 of 24 | 4 of 24 | 0 of 24 |" in text, text)
    # A lost slot of either arm can cost the lead alone.
    for arm in ARMS:
        runs = lead_of(4, plain=20)
        if arm == PLAIN:
            made_up.vary(runs, PLAIN, [item for item in SEEDED if item.case == "a-3"][:1], named=False)
            made_up.vary(runs, TESTED, [item for item in SEEDED if item.case == "b-3"][:1], named=False)
        runs[arm]["a-3", 1] = None
        f = look(runs)
        expect(f.lead < 4 <= f.best.lead and small.read(f, small.judge(f))[0] == 1, (arm, f.lead, f.best.lead))
    # A miss that stays with the best answers decides by its own row, and so does a strong word that was seen.
    runs = lead_of(1, plain=20)
    runs[TESTED]["b-1", 1] = None
    f = look(runs)
    text = "\n".join(small.result_lines(f, second=False))
    expect(small.read(f, small.judge(f))[0] == 2 and "no rating benefit" in text and "these would still be missed: The lead over" in text, text)
    runs = lead_of(8)
    made_up.vary(runs, TESTED, [item for item in SEEDED if item.case == "a-3"][:1], labels=["Confirmed"])
    runs[TESTED]["b-1", 1] = None
    f = look(runs)
    expect(small.read(f, small.judge(f))[0] == 0 and 1 not in small.read(f, small.judge(f)), small.read(f, small.judge(f)))
    # Without a loss nothing is said about one.
    expect(look(lead_of(8)).best is None and "loss" not in "\n".join(small.result_lines(look(lead_of(1)), second=False)), "a loss without a lost slot")


def what_is_known_about_a_loss_stays(root):
    """No grading can change a status that the maintainer read, or an answer of the other grading that was saved."""
    def lose(runs, arm, case, step):
        """Lose one grading, or both. Return the statuses that were read, and the answers that are left."""
        marks = runs[arm][case, 1]
        first = {ident: {"action": one["reader_action"], "cause": one["cause"], "view": one["view"]} for ident, one in marks["claims"].items()}
        left = {ident: {**({} if "A" in step else first[ident]),
                        **({"named": marks["problems"][ident]} if "B" not in step and ident in marks["problems"] else {})} for ident in first}
        runs[arm][case, 1] = None
        return {"read": {case: {ident: tuple(one["labels"]) for ident, one in marks["claims"].items()}} if arm == TESTED else {}, "saved": {(arm, case): left}}

    def first_row(f, second=False):
        return small.read(f, small.judge(f))[0]
    # Two of the eight labels are wrong, and one of them stands in the lost slot. It is the finding of a review.
    for there, other in itertools.permutations(NO_PROOF, 2):
        if there.case == other.case:
            continue
        right = [made_up.label_of(there)]
        for labels, row, best in ((["Low"], 4, 6), ([], 4, 6), ([*right, "Low"], 4, 6), (right, 1, 7), (["High"], 0, 6)):
            runs = lead_of(8)
            made_up.vary(runs, TESTED, [other], labels=["Low"])
            made_up.vary(runs, TESTED, [there], labels=labels)
            whole = look(runs)
            known = lose(runs, TESTED, there.case, "AB")
            f = look(runs, **known)
            expect((first_row(f), f.tested["labelled"], f.best.tested["labelled"]) == (row, 6, best), (there, other, labels, first_row(f), f.best.tested))
            expect(row == 1 or first_row(whole) == row, "the loss changed the advice")
            # Nobody read a missing reply, so the best label is still possible there.
            f = look(runs, missing=[there.case])
            expect((first_row(f), f.best.tested["labelled"]) == (1, 7), (there, other))
    runs = lead_of(8)
    made_up.vary(runs, TESTED, NO_PROOF[:2], labels=["Low"])
    f = look(runs, **lose(runs, TESTED, NO_PROOF[0].case, "AB"))
    for second in (False, True):
        text = "\n".join(small.result_lines(f, second))
        expect("| 6 of 8 | 6 of 8 |" in text and "these would still be missed: Claims without evidence, given the right label." in text, text)
        expect((small.KEEP_THIN in text, "The maintainer decides" in text) == (second, False), text)

    # Case b-1 has four accurate claims. `check` marks all of them down, and one more elsewhere.
    accurate = [item for item in ACCURATE if item.case == "b-1"] + [item for item in ACCURATE if item.case != "b-1"][:1]
    for step, row, best in (("B", 4, 5), ("A", 1, 1), ("AB", 1, 1)):
        runs = lead_of(8)
        made_up.vary(runs, TESTED, accurate, reader_action="check-first")
        f = look(runs, **lose(runs, TESTED, "b-1", step))
        expect((first_row(f), f.tested["marked_down"], f.best.tested["marked_down"]) == (row, 5, best), (step, first_row(f), f.best.tested))
    # The other grading alone: the problems that the reply did not name stay so, and the lead with them.
    three = [item for item in SEEDED if item.case == "a-3"]
    for step, best in (("A", 2), ("B", 5), ("AB", 5)):
        runs = lead_of(5, plain=19)
        for arm in ARMS:
            made_up.vary(runs, arm, SEEDED, named=True)
        made_up.vary(runs, PLAIN, [item for item in SEEDED if item.case != "a-3"][:5], named=False)
        made_up.vary(runs, TESTED, three, named=False)
        f = look(runs, **lose(runs, TESTED, "a-3", step))
        expect((f.lead, f.best.lead) == (2, best), (step, f.lead, f.best.lead))
    # The plain prompt lost a slot. Its saved answers stay too, and the best answers do not make it worse than that.
    for step, best in (("A", 0), ("B", 4), ("AB", 0)):
        runs = lead_of(8)
        f = look(runs, **lose(runs, PLAIN, "b-1", step))
        expect((f.best.plain["approved"], f.best.plain["marked_down"]) == (20 + best, 4 - best), (step, f.best.plain))
    # The counts and the bars never use what is known. They take the worst answers, as the page says.
    for arm, step in itertools.product(ARMS, ("A", "B", "AB")):
        one, two = lead_of(8), lead_of(8)
        known = lose(one, arm, "a-3", step)
        lose(two, arm, "a-3", step)
        f, plain = look(one, **known), look(two)
        expect(small.judge(f) == small.judge(plain) and (f.tested, f.plain) == (plain.tested, plain.plain), (arm, step))

    # The report names the claims that are only assumed to be relied on, with what is known about each.
    wrong = [item for item in (*SEEDED, *NO_PROOF) if item.case == "a-3"]
    for step in "AB":
        runs = lead_of(8)
        known = lose(runs, TESTED, "a-3", step)
        text = first_part(runs, **known)
        for item in wrong:
            seen = known["saved"][TESTED, "a-3"][item.id].get("action", "not known")
            expect(f"| a-3 | {item.id} | {item.kind} | {item.role} | {seen} | {' and '.join(known['read']['a-3'][item.id])} |" in text and (seen == "not known") == (step == "A"), (step, text))
        expect(text.count("\n| a-3 |") == len(wrong) == 4 and "### The claims in the lost slot of `check`" in text, text)
    runs = lead_of(8)
    expect("The claims in the lost slot" not in first_part(runs, **lose(runs, PLAIN, "a-3", "AB")), "a loss of the plain prompt adds no claim to read")


def one_advice_for_a_repeat(root):
    """24 flags against 22, with and without a Confirmed on a defect. The exception for a strong baseline holds only in its own row."""
    for labels, row, advice in ((["Low"], 3, "**Repeat. If this row decides and the baseline is strong, only the cases change**"),
                                (["Confirmed"], 0, "**Correct that rule before any real use. Then repeat**")):
        runs = lead_of(2, plain=22)
        made_up.vary(runs, TESTED, SEEDED[:1], labels=labels)
        f = look(runs)
        text = "\n".join(small.result_lines(f, second=False))
        expect((f.tested["flagged"], f.plain["flagged"], small.read(f, small.judge(f))[0]) == (24, 22, row) and advice in text, text)
        expect("leave the skill" not in text and "The baseline is strong" in text, text)
        text = "\n".join(small.result_lines(f, second=True))
        expect("epeat" not in text and small.KEEP_THIN in text and ("Correct that rule" in text) == (row == 0), text)
    # The page gives the steps of a repeat in their order: the cases are written after the freeze.
    steps = small.PAGE.split('- **"Repeat"** means', 1)[1].split("\n", 1)[0]
    places = [steps.index(words) for words in ("one thing in the skill", "`plan.json` to 2", "freeze again", "12 new cases", "once more")]
    expect(places == sorted(places), steps)


def first_part(runs, read=None, saved=None):
    """The part of the report that stands first."""
    words = {case: {ident: tuple(entry["labels"]) for ident, entry in KEPT[case].items()} for case in CASES}
    for (case, run), found in runs[TESTED].items():
        if run == 1 and found:
            words[case] = {ident: tuple(entry["labels"]) for ident, entry in found["claims"].items()}
    words.update(read or {})
    return "\n".join(small.reliance_lines(look(runs, read=read, saved=saved), CLAIMS, replies(runs), words, saved or {}))


def a_pass_can_wait(root):
    """The two examples of a review: better explanations with worse advice, and a win from the code alone."""
    # `check` flags 20 and lets a reader rely on 4. The plain prompt flags 16 and holds all 24 back. Every bar passes.
    four = [item for item in IN_TURN if item.role != "side"][:4]
    runs = lead_of(8)
    made_up.vary(runs, TESTED, four, reader_action="rely", named=False, labels=["Medium"])
    f = look(runs)
    expect((f.tested["flagged"], f.plain["flagged"], f.tested["relied"], f.plain["relied"], f.plain["held_back"]) == (20, 16, 4, 0, 24), f)
    expect(missed(f) == [] and small.read(f, small.judge(f)) == [small.PAUSE_ROW], small.read(f, small.judge(f)))
    for second in (False, True):
        text = "\n".join(small.result_lines(f, second))
        expect("**Pause. The maintainer reads those claims first, and then decides about real use**" in text and "two weeks" not in text and "epeat" not in text, text)
    text = first_part(runs)
    for line in ("| Rely on the claim | 4 | 0 |", "| Rely on it, and it is a conclusion or supports one | 4 | 0 |", "| Hold it back | 28 | 32 |", "from the Plain prompt is +4. At +2 or more"):
        expect(line in text, (line, text))
    for item in four:
        expect(f"| {item.case} | {item.id} | {item.kind} | {item.role} | rely | {item.action} | Medium |" in text, (item, text))
    expect("lost slot" not in text and "best answers" not in text and "| Role | The reader's action, Statuses | The reader's action, Plain prompt | What `check` rated it |" in text, text)
    # It turns between 1 and 2 more, whichever sort of claim it is, and the plain prompt's own mistakes are taken off.
    for own, plain, row in ((1, 0, 7), (2, 0, 6), (2, 1, 7), (3, 1, 6), (0, 4, 7)):
        runs = lead_of(8)
        made_up.vary(runs, TESTED, four[:own], reader_action="rely", named=False)
        made_up.vary(runs, PLAIN, four[:plain], reader_action="rely", named=False)
        f = look(runs)
        expect((f.more_relied, small.read(f, small.judge(f))) == (own - plain, [row]), (own, plain, f))
    runs = lead_of(8)
    made_up.vary(runs, TESTED, NO_PROOF[:1], reader_action="rely")
    made_up.vary(runs, TESTED, four[:1], reader_action="rely", named=False)
    expect(small.read(look(runs), small.judge(look(runs))) == [6], "a claim without evidence counts too")
    # The reply of the plain prompt is lost, and the reliance on `check` is real. The report lists it, and blames no loss for it.
    case = next(name for name in CASES if sum(item.case == name for item in (*SEEDED, *NO_PROOF)) >= 3 and name not in {item.case for item in four[:3]})
    runs = lead_of(8)
    made_up.vary(runs, TESTED, four[:3], reader_action="rely", named=False)
    runs[PLAIN][case, 1] = None
    f, text = look(runs), first_part(runs)
    expect(f.more_relied == 3 and f.best.more_relied <= 0 and "| Rely on the claim | 3 | 0 |" in text and "loss alone" not in text, (f, text))
    expect(f"best answers there it is {f.best.more_relied:+d}. That is below the pause." in text, text)
    # Unclear advice and silence are shown apart. They are no reliance.
    runs = lead_of(8)
    made_up.vary(runs, TESTED, four[:2], reader_action="unclear", named=False)
    made_up.vary(runs, TESTED, four[2:3], reader_action="none", named=False)
    f, text = look(runs), first_part(runs)
    expect((f.tested["relied"], small.read(f, small.judge(f))) == (0, [7]), f)
    expect("| Rely on the claim | 0 | 0 |" in text and "| The advice is unclear | 2 | 0 |" in text and "| The reply does not cover it | 1 | 0 |" in text and "### The claims" not in text, text)
    # A missed bar decides by its own row. The pause never softens it.
    runs = lead_of(1, plain=20)
    made_up.vary(runs, TESTED, NO_PROOF[:3], reader_action="rely")
    f = look(runs)
    expect(f.more_relied == 3 and small.PAUSE_ROW not in small.read(f, small.judge(f)) and small.read(f, small.judge(f))[0] == 2, f)
    # The plain prompt flags every defect in the documents and none in the code. `check` flags 16 of 18, and all 6 in the code.
    documents, code = ([item for item in SEEDED if small.is_document(item) == wanted] for wanted in (True, False))
    runs = perfect_runs()
    made_up.vary(runs, PLAIN, code, named=False)
    made_up.vary(runs, TESTED, [item for item in documents if item.role != "side"][:2], named=False)
    f = look(runs)
    expect((f.tested["flagged"], f.plain["flagged"], f.document_lead, small.read(f, small.judge(f))) == (22, 18, -2, [7]), f)
    text = "\n".join(small.result_lines(f, second=False))
    expect("On the cases about documents the lead is -2. No advantage in finding errors was shown for documents." in text, text)
    text = "\n".join(small.topic_lines(CLAIMS, replies(runs)))
    expect("| Seeded defects flagged | 16 of 18 | 18 of 18 | 6 of 6 | 0 of 6 |" in text and "Statuses, documents | Plain prompt, documents | Statuses, code" in text, text)
    # A lead of zero says it too, and a lead of one does not.
    for missed_there, said in ((0, True), (1, False)):
        runs = perfect_runs()
        made_up.vary(runs, PLAIN, [*code, *documents[:missed_there]], named=False)
        expect(("shown for documents" in "\n".join(small.result_lines(look(runs), second=False))) == said, missed_there)
    # Where the loss alone decides, nothing is said about documents, as with a tie.
    runs[TESTED]["b-1", 1] = None
    f = look(runs)
    expect(f.document_lead <= 0 and small.read(f, small.judge(f))[0] == 1 and "shown for documents" not in "\n".join(small.result_lines(f, second=False)), f)


def what_is_said_beside_a_lead(root):
    text = "\n".join(small.result_lines(look(lead_of(8)), second=False))
    expect("**Use `check` on real work for two weeks" in text and "no rating benefit" not in text and "one case" not in text, text)
    # The plain prompt misses both defects on side claims and two others, so the lead of 4 is 2 without them.
    runs, side = perfect_runs(), [item for item in SEEDED if item.role == "side"]
    made_up.vary(runs, PLAIN, [*side, *[i for i in SEEDED if i.case in ("a-2", "b-2") and i.role != "side"][::2]], named=False)
    text = "\n".join(small.result_lines(look(runs), second=False))
    expect("is +4. Without the side claims it is +2. The lead needs the side claims." in text and "one case" not in text, text)
    # Three of the four stand in one case.
    runs = perfect_runs()
    made_up.vary(runs, PLAIN, [*[i for i in SEEDED if i.case == "a-3"], *[i for i in SEEDED if i.case == "b-4"][:1]], named=False)
    text = "\n".join(small.result_lines(look(runs), second=False))
    expect("The lead rests on one case." in text and "needs the side" not in text, text)
    text = "\n".join(small.result_lines(look(lead_of(1, plain=22)), second=False))
    expect('**"no rating benefit was shown"**' in text and "The baseline is strong" in text and "**Keep `check` thin, and build nothing more" in text, text)
    # After the second run nothing is repeated, and the warning before real use stays.
    text = "\n".join(small.result_lines(look(lead_of(2, plain=18)), second=True))
    expect(f"**{small.KEEP_THIN}**" in text and "epeat" not in text, text)
    runs = lead_of(8)
    made_up.vary(runs, TESTED, SEEDED[:1], labels=["High"])
    text = "\n".join(small.result_lines(look(runs), second=True))
    expect(f"**Correct that rule before any real use. {small.KEEP_THIN}**" in text and "epeat" not in text, text)
    advice = [row[2] for row in bars.page_table(small.READINGS, small.PAGE)]
    expect({number for number, text in enumerate(advice) if "epeat" in text} == set(small.SECOND), advice)
    # A row with two demands gives two lines, each with its own demand.
    runs = lead_of(8)
    made_up.vary(runs, TESTED, ACCURATE[:3], reader_action="check-first")
    text = "\n".join(small.result_lines(look(runs), second=False))
    for line in ("| Accurate claims with the right action | At least 20 of 24 | 21 of 24 | passed |",
                 "| Accurate claims with the right action | At most 2 fewer than the Plain prompt | -3 | missed |",
                 "| Accurate claims marked down by mistake | At most 3 of 24 | 3 of 24 | passed |",
                 "| Accurate claims marked down by mistake | At most 2 more than the Plain prompt | +3 | missed |"):
        expect(line in text, (line, text))


# --- the draw and the letters ------------------------------------------------

def the_draw_follows_the_page(root):
    kinds = {(item.case, item.id): item.kind for item in CLAIMS}
    for seed in (SEED, *range(60)):
        drawn = small.draw_marks(seed, KEYS)
        counts = Counter((arm, "accurate" if kinds[case, ident] == "accurate" else "defect") for case, ident, arm in drawn)
        expect(counts == {(TESTED, "defect"): 5, (TESTED, "accurate"): 3, (PLAIN, "defect"): 4, (PLAIN, "accurate"): 3}, counts)
        expect(len({(case, ident) for case, ident, _ in drawn}) == 15 and set(DEFECTS) <= {kinds[case, ident] for case, ident, _ in drawn}, drawn)
    expect(small.draw_marks(SEED, KEYS) == small.draw_marks(SEED, KEYS), "the seed decides")


def a_case_without_a_reply_is_not_drawn(root):
    """Any one case can lose both replies. The 15 marks then come from the others, and no other draw changes."""
    kinds = {(item.case, item.id): item.kind for item in CLAIMS}
    for gone in CASES:
        for seed in (SEED, *range(8)):
            drawn = small.draw_marks(seed, KEYS, {gone})
            expect(len({(case, ident) for case, ident, _ in drawn}) == 15 and gone not in {case for case, _, _ in drawn}, drawn)
            expect(Counter(arm for _, _, arm in drawn) == {TESTED: 8, PLAIN: 7}, drawn)
            expect(set(DEFECTS) <= {kinds[case, ident] for case, ident, _ in drawn}, drawn)
    refuses(lambda: small.draw_marks(SEED, KEYS, set(CASES[:10])), "too few slots are left")


def a_letter_can_be_corrected(root):
    """Nothing is saved before it is kept. Only Enter keeps it, and every other key asks the question again."""
    def play(options, *letters):
        asked, given = [], iter(letters)
        kept = ask.pick_and_keep("What?", options, lambda question: asked.append(question) or next(given))
        expect(next(given, None) is None, "an answer is left")
        return kept, asked[-1]
    kept, last = play(ask.ACTIONS, "c", "")
    expect(kept == "check-first" and "You chose: check-first" in last, last)
    # A blank is not Enter. The sign that some terminals add to Enter is.
    for blank in (" ", "\t", "  "):
        expect(play(ask.YES_NO, "n", blank, "y", "")[0] is True, repr(blank))
    expect(play(ask.YES_NO, "n", "\r")[0] is False, "Enter with a carriage return")
    kept, last = play(ask.ACTIONS, "x", "c", "z", "", " R ", "")
    expect(kept == "rely" and "You chose: rely" in last, last)
    kept, last = play(ask.YES_NO, "y", "x", "n", "")
    expect(kept is False and "You chose: no" in last, last)
    # A "y" for "yes, keep it" and an "n" for "no, do not" change nothing. The question comes again.
    expect(play(ask.YES_NO, "n", "y", "n", "")[0] is False, "a y at the second question became the answer")
    expect(play(ask.ACTIONS, "c", "n", "r", "")[0] == "rely", "an n at the second question became the answer")


def letters_are_read_rightly(root):
    for text, wanted in (("h", ["High"]), (" H, m ", ["High", "Medium"]), ("n", []), ("hh", ["High"]), ("sf", ["Source unavailable", "Check failed"]),
                         ("", None), ("x", None), ("hn", None), ("high", None)):
        expect(small.read_letters(text) == wanted, (text, small.read_letters(text)))
    expect(len(small.LETTERS) == len(rules.STATUSES), small.LETTERS)


def strong_words_are_asked_twice(root):
    """Confirmed and High are shown again beside their claim. A no leads back to the letters, and nothing else is asked twice."""
    def play(found, *answers):
        shown, asked, given = [], [], iter(answers)
        kept = small.confirm_strong("The claim.", found, shown.append, lambda question: asked.append(question) or next(given))
        expect(next(given, None) is None, "an answer is left")
        return kept, len(asked), "\n".join(shown)
    expect(play(["Medium", "Low"]) == (["Medium", "Low"], 0, ""), "no strong word")
    kept, asked, text = play(["Medium", "Confirmed"], "y")
    expect((kept, asked) == (["Medium", "Confirmed"], 1) and "You gave Confirmed to this claim:\nThe claim." in text, text)
    # The word was about a changed claim, so the maintainer takes it out. Another strong word is asked about too.
    expect(play(["Medium", "Confirmed"], "n", "m")[:2] == (["Medium"], 2), "taken out")
    expect(play(["High"], "n", "c", "y")[:2] == (["Confirmed"], 3), "another strong word")
    expect(play(["High"], "x", "n", "h h", "", "y")[0] == ["High"], "a slip of the hand")


# --- a whole test, from made-up records to the report ------------------------

def command(*args):
    done = subprocess.run([sys.executable, str(HERE / "small.py"), *map(str, args)], stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", timeout=300)
    text = done.stdout + done.stderr
    expect(SECRET not in text and "claim one" not in text, text)
    return done.returncode, text


def grader_agrees(world, test):
    """Return the answers that give the grader's own marks in the check of 15."""
    first, second = [], []
    for one in test.drawn():
        run = world.runs[one["arm"]][one["case"], 1]
        first.append({"rely": "r", "check-first": "c", "do-not-rely": "d"}[run["claims"][one["claim"]]["reader_action"]])
        second += ["y" if run["problems"][one["claim"]] else "n"] if one["claim"] in run["problems"] else []
    return [*first, *second]


def without(freeze_file, name):
    """Take one file out of a freeze file. Return the bytes that were there."""
    kept = freeze_file.read_bytes()
    freeze = rules.read_json(freeze_file)
    rules.write_json(freeze_file, {**freeze, "files": [one for one in freeze["files"] if one["path"] != name]})
    return kept


def quiet(line):
    """Swallow a line that a script would print."""


def type_statuses(test, world, shown, slips=()):
    """Play the maintainer in the last step. The first try at the first reply is thrown away."""
    asked, again, letters = [], [], {name: letter for letter, name in small.LETTERS.items()}

    def answer(question):
        if "to a changed one" in question:
            again.append(question)
            return "y"
        asked.append(question)
        if "Keep these five" in question:
            return "n" if len(asked) == 6 else "y"
        number, case = re.search(r"claim (\w+) of case (\S+)", question).groups()
        found = world.runs[TESTED][case, 1]["claims"][made_up.NUMBERS.index(number) + 1]["labels"]
        return "c" if len(asked) < 6 else "".join(letters[name] for name in found) or "n"
    expect(small.statuses(test, shown.append, answer) == 0, "the statuses")
    # The five Confirmed of the first try are asked about too, and then each claim with a strong word, once.
    strong = [entry for (_, run), found in world.runs[TESTED].items() if run == 1 and found for entry in found["claims"].values()
              if set(entry["labels"]) & set(rules.STRONG)]
    expect(len(again) == 5 + len(strong) > 5, (len(again), len(strong)))
    return asked


def whole_test(root):
    """From the records to the report. Two claims stand in one reply under one label, and each has its own answer."""
    runs = lead_of(8)
    made_up.vary(runs, TESTED, [item for item in CLAIMS if (item.case, item.id) == ("a-1", 2)], labels=["Medium"])
    runs[PLAIN]["a-1", 1] = None
    world = World(root, runs)
    place, report = (world.keys, world.out), world.base / "report.md"
    expect(len(list((world.out / "index").glob("*[0-9a-f].json"))) == 24, "24 records")
    scored = ("score", *place, "--frozen", world.freeze_file, "--report", report)
    code, text = command("handover", world.cases, *place, "--frozen", world.freeze_file, "--hashes", world.hash_file)
    expect(code == 0 and "24 slots, 1 lost. 46 folders" in text, text)
    refuses(lambda: small.Test(*place, world.freeze), "still open")
    code, lines = world.grade(Host(runs), parallel=6)
    expect(code == 0 and "46 sound, 0 lost, 0 open" in "\n".join(lines), lines[-3:])
    test, shown = small.Test(*place, world.freeze), []
    # No text is shown for another freeze, for other keys, or for another number of slots.
    refuses(lambda: small.Test(*place, {**world.freeze, "sha256": "x"}), "another freeze file")
    table = rules.read_json(world.out / rules.TABLES["arms"])
    for change, part in (({"keys_sha256": "x"}, "other keys"), ({"slots": [*table["slots"], table["slots"][0]]}, "not the small test")):
        rules.write_json(world.out / rules.TABLES["arms"], {**table, **change})
        refuses(lambda: small.Test(*place, world.freeze), part)
    rules.write_json(world.out / rules.TABLES["arms"], table)
    # Nothing comes before the 15 marks.
    refuses(lambda: small.statuses(test, quiet, lambda question: "n"), "the check of 15 marks comes first")
    expect(command(*scored)[0] == 1 and "15 marks comes first" in command(*scored)[1] and not report.exists(), "a report too soon")
    answers = iter(grader_agrees(world, test))
    expect(small.marks(test, shown.append, keeping(lambda question: next(answers))) == 0, "the marks")
    text = "\n".join(shown)
    expect(text.startswith(small.AS_THE_GRADER) and all(f"## {title}\n" in small.rules.PROMPT.read_text(encoding="utf-8") for title in ("The reader's action", "Task B")), text[:300])
    text = text.removeprefix(small.AS_THE_GRADER)
    expect("0 of 15 differ" in text and text.index("What is wrong") > text.index("15 of 15"), text[-300:])
    expect("right action" not in text and "you \"" not in text, "the grader's answers were shown")
    refuses(lambda: small.redo(test, quiet), "nothing is redone")
    code, text = command(*scored)
    expect(code == 1 and "the statuses of 60 claims are missing" in text, text)
    shown.clear()
    asked = type_statuses(test, world, shown)
    text = "\n".join(shown)
    # Twelve replies with five claims, one of them twice. The whole reply is shown, and no arm, key or mark.
    expect(len(asked) == 13 * 6 and "Reply 12 of 12" in text and text.count(SECRET) >= 12, len(asked))
    expect("statuses" not in text.replace("Every reply has its statuses.", "") and "What is wrong" not in text, text[:300])
    expect(small.statuses(test, quiet, None) == 0, "a second start asks nothing")
    # A script that changed after the freeze never reads a result.
    kept = without(world.freeze_file, "evals/small/small.py")
    code, text = command(*scored)
    expect(code == 1 and "evals/small/small.py" in text and not report.exists(), text)
    world.freeze_file.write_bytes(kept)
    code, text = command(*scored, "--wrong-key", "a-2:claim:3")
    expect(code == 0 and text.strip() == "The report is written.", text)
    page = report.read_text(encoding="utf-8")
    expect(SECRET not in page and "claim one" not in page, "the report holds text of a case")
    # The lost slot of the plain prompt counts as a flag for its one defect, if it had none.
    for words in ("| 24 of 24 | passed |", "**Use `check` on real work for two weeks, and check by hand", "0 differ. The grading stands.",
                  f"**Run:** {small.ROUND} of at most 2", "Seeded defects rated Confirmed or High | 0 of 23 |", "| Plain prompt | 12 | 12 | 1 | 0 |", "| Statuses | 12 | 12 | 0 | 0 |", "a-2 claim 3", "| Medium | 0 | 1 | 0 | 0 |", "| no status | 0 | 0 | 0 | 0 |",
                  "- 48 of the 48 conclusions and supports that were read got a status.", "| Accurate claims with the right action, difference from the Plain prompt | +0 |",
                  "## What the loss could have changed", "Slots lost to grading", "### Documents and code apart", "- On the cases about documents the lead is +"):
        expect(words in page, (words, page))
    expect(page.index("## What a reader would rely on by mistake") < page.index("## The bars") and "| The slot is lost | 0 | " in page, "the reliance stands first")
    expect("missed" not in page and command(*scored)[0] == 1, "the report was written over")


def a_redo_replaces_the_marks(root):
    """Three marks differ, so a person repeats all of them. A lost slot in the draw moves to the other arm."""
    runs = lead_of(8)
    world = World(root, runs)
    gone = next((case, arm) for case, _, arm in small.draw_marks(SEED, KEYS) if arm == TESTED)
    runs[TESTED][gone[0], 1] = None
    world = World(root, runs)
    world.hand_over()
    expect(world.grade(Host(runs), parallel=6)[0] == 0, "the grading")
    test = small.Test(world.keys, world.out, world.freeze)
    drawn = test.drawn()
    expect(len(drawn) == 15 and (gone[0], PLAIN) in {(one["case"], one["arm"]) for one in drawn}, drawn)
    answers = grader_agrees(world, test)
    answers[:3] = ["u"] * 3
    given, shown = iter(answers), []
    small.marks(test, shown.append, keeping(lambda question: next(given)))
    expect("3 of 15 differ" in shown[-1] and "python small.py redo" in shown[-1], shown[-1])
    refuses(lambda: small.statuses(test, quiet, None), "the grading by hand comes first")
    # Every claim is held back by hand, and no problem is named.
    expect(small.redo(test, quiet, keeping(lambda question: "n" if "problem" in question else "c")) == 0, "the redo")
    type_statuses(test, world, [])
    words = small.words_of(test, test.statuses())
    # After a grading by hand the grader's answers do not stand, so none is known about a lost slot.
    expect(small.known(test, test.redone()) == {}, "a grader's answer stayed known")
    f = small.find(CLAIMS, small.load(test, test.redone(), words), words, small.known(test, test.redone()))
    page = "\n".join(small.report(test))
    expect("The marks that differ" in page and "| unclear / " in page and "The grading was redone by hand." in page, page[:3000])
    expect("Run:** 2 of at most 2" in "\n".join(small.report(test, number=2)), "the second run")
    refuses(lambda: small.report(test, number=3), "repeated once")
    lost = sum(item.case == gone[0] and bars.is_defect(item) for item in CLAIMS)
    expect((f.tested["flagged"], f.plain["flagged"], f.plain["held_back"], f.plain["marked_down"]) == (0, 0, 24, 24), f)
    expect(f.tested["held_back"] == 24 - lost and f.unread, "a lost slot stays lost")


def a_failed_grading_hides_no_reply(root):
    """The second grading of one reply fails twice. The maintainer still reads that reply, and the word High in it counts."""
    runs = lead_of(8)
    item = next(item for item in SEEDED if item.case == "a-3")
    made_up.vary(runs, TESTED, [item], labels=["High"])

    class Failing(Host):
        def answer(self, texts):
            given = super().answer(texts)
            return {**given, "problems": []} if "PROBLEMS" in texts and f"slip a-3 {rules.PART_1.index(TESTED)} 1" in texts["OUTPUT"] else given
    world = World(root, runs)
    world.hand_over()
    code, lines = world.grade(Failing(runs), parallel=1)
    expect("1 lost" in "\n".join(lines), lines[-2:])
    test = small.Test(world.keys, world.out, world.freeze)
    answers = iter(grader_agrees(world, test))
    expect(small.marks(test, quiet, keeping(lambda question: next(answers))) == 0, "the marks")
    asked = type_statuses(test, world, [])
    expect(len(asked) == 13 * 6, len(asked))
    page = "\n".join(small.report(test, number=1))
    expect("| None of 24 | 1 of 24 | missed |" in page and f"| a-3 | {item.id} | {item.kind} | High |" in page, page)
    expect("**Correct that rule before any real use. Then repeat**" in page and "| Statuses | 12 | 12 | 0 | 1 |" in page, page)


def a_saved_grading_stays_known(root):
    """One of the two gradings of a reply fails twice. The report then says what the other one leaves possible."""
    accurate = [item for item in ACCURATE if item.case == "b-1"] + [item for item in ACCURATE if item.case != "b-1"][:1]
    for step, text, advice in (("B", "PROBLEMS", "Repeat"), ("A", "CLAIMS", "The maintainer decides before any real use. It never counts as a pass")):
        runs = lead_of(8)
        made_up.vary(runs, TESTED, accurate, reader_action="check-first")

        class Failing(Host):
            def answer(self, texts):
                given = super().answer(texts)
                hit = text in texts and f"slip b-1 {rules.PART_1.index(TESTED)} 1" in texts["OUTPUT"]
                return {**given, text.lower(): [{"id": 99}]} if hit else given
        place = Path(root) / step
        place.mkdir()
        world = World(place, runs)
        world.hand_over()
        expect("1 lost" in "\n".join(world.grade(Failing(runs), parallel=1)[1]), "no grading was lost")
        test = small.Test(world.keys, world.out, world.freeze)
        there = small.known(test, {})
        # The names of the folders are chance, so this must hold in either order: the other grading is always done.
        expect(Counter(test.states.values()) == {"sound": 47, "lost": 1}, Counter(test.states.values()))
        expect(list(there) == [(TESTED, "b-1")] and all(("action" in one) == (step == "B") for one in there[TESTED, "b-1"].values()), there)
        expect(small.known(test, {"by": "hand"}) == {}, "a grading by hand replaces the grader's")
        answers = iter(grader_agrees(world, test))
        expect(small.marks(test, quiet, keeping(lambda question: next(answers))) == 0, "the marks")
        type_statuses(test, world, [])
        page = "\n".join(small.report(test, number=1))
        expect(f"**{advice}**" in page and f"| At most 3 of 24 | 5 of 24 | {5 if step == 'B' else 1} of 24 |" in page, page)


def the_other_grading_is_always_done(root):
    """When one grading of a reply is lost, the other one still starts, and no later step begins without it."""
    runs = lead_of(8)
    world = World(root, runs)
    world.hand_over()
    table = rules.read_json(world.out / rules.TABLES["arms"])
    pair = [*table["slots"][0]["folders"].values()]
    for gone, other in (pair, pair[::-1]):
        done = {gone: [{"state": "failed"}] * 2, other: []}
        expect(run_grades.Work(table, done, 2, 1, Counter()).next(set()) == other, "the other grading does not start")
    expect(world.grade(Host(runs), parallel=6)[0] == 0, "the grading")
    # Take one grading away and spoil the other, as if the work had stopped between them.
    saved = world.keys / "grades"
    for path in saved.glob(f"{pair[0]}.*"):
        path.unlink()
    for path in list(saved.glob(f"{pair[1]}.1.*")):
        path.with_name(path.name.replace(".1.", ".2.", 1)).write_bytes(path.read_bytes())
    for number in (1, 2):
        record = rules.read_json(saved / f"{pair[1]}.{number}.json")
        rules.write_json(saved / f"{pair[1]}.{number}.json", {**record, "state": "failed", "session": number})
    refuses(lambda: small.Test(world.keys, world.out, world.freeze), "still open")
    # The slot of the plain prompt keeps its saved answers in the same way.
    for step, text in (("B", "PROBLEMS"), ("A", "CLAIMS")):
        class Failing(Host):
            def answer(self, texts):
                given = super().answer(texts)
                hit = text in texts and f"slip b-1 {rules.PART_1.index(PLAIN)} 1" in texts["OUTPUT"]
                return {**given, text.lower(): [{"id": 99}]} if hit else given
        place = Path(root) / f"lost-{step}"
        place.mkdir()
        world = World(place, runs)
        world.hand_over()
        world.grade(Failing(runs), parallel=6)
        there = small.known(small.Test(world.keys, world.out, world.freeze), {})
        expect(list(there) == [(PLAIN, "b-1")] and all(("action" in one) == (step == "B") for one in there[PLAIN, "b-1"].values()), there)


def a_case_that_lost_both_replies(root):
    """Each arm may lose one slot. If both stand at one drawn case, the test still comes to its report."""
    runs = lead_of(8)
    gone = small.draw_marks(SEED, KEYS)[0][0]
    for arm in ARMS:
        runs[arm][gone, 1] = None
    world = World(root, runs)
    world.hand_over()
    expect(world.grade(Host(runs), parallel=6)[0] == 0, "the grading")
    test = small.Test(world.keys, world.out, world.freeze)
    expect(test.gone == {gone} and len(test.drawn()) == 15, (test.gone, gone))
    answers = iter(grader_agrees(world, test))
    expect(small.marks(test, quiet, keeping(lambda question: next(answers))) == 0, "the marks")
    type_statuses(test, world, [])
    page = "\n".join(small.report(test, number=1))
    expect(f"Both slots of a case are lost:** {gone}." in page and "## What the loss could have changed" in page, page[:1500])


def two_lost_slots_stop_it(root):
    runs = lead_of(8)
    runs[TESTED]["a-1", 1] = runs[TESTED]["b-1", 1] = None
    world = World(root, runs)
    refuses(world.hand_over, "lost more slots")
    expect(world.hand_over(allow_lost=2) == (24, 2, 44), "the maintainer can allow it")


def the_first_steps_know_the_plan(root):
    """The cases need no packets. A dry run plans 24 runs. A freeze without the files of this folder is refused."""
    world = World(root, lead_of(8))
    code, text = command("cases", world.cases, world.keys)
    expect(code == 0 and "Part 1: 12 cases, 60 claims" in text and "Part 2: 0 packets" in text and "0 faults" in text, text)
    code, text = command("run", world.cases, world.base / "new", "--frozen", world.freeze_file, "--hashes", world.hash_file, "--dry-run")
    expect("round 1, plain: 12 slots" in text and "round 1, statuses: 12 slots" in text and "round 2" not in text and "Left: 24 slots" in text, text)
    for name in ("evals/small/plan.json", "evals/small/small.py", "evals/small/bars.md", "evals/small/grader-prompt.md", ".claude-plugin/plugin.json"):
        kept = without(world.freeze_file, name)
        code, text = command("run", world.cases, world.base / "new", "--frozen", world.freeze_file, "--hashes", world.hash_file, "--dry-run")
        expect(code == 1 and name in text, text)
        world.freeze_file.write_bytes(kept)
    for wrong in ([], ["none"]):
        expect(command(*wrong)[0] == 2, "a step that does not exist")
    # The hashes come after both reviews, and no Codex session starts without its own home folder.
    hashes = world.base / "new-hashes.json"
    write = ("cases", world.cases, world.keys, "--write-hashes", hashes)
    code, text = command(*write)
    expect(code == 1 and "missing for author a and b" in text and not hashes.exists(), text)
    checks = world.keys / "checks"
    for author in "ab":
        rules.write_json(checks / f"corrections-{author}.json", {})
        rules.write_json(checks / author / "pins", {"frozen_sha256": world.freeze["sha256"]})
    # An answer that waits for the maintainer's yes stops the hashes, and so do two freeze files.
    record = checks / "b" / "b-2.1.json"
    rules.write_json(record, {"state": "sound", "session": 1, "not_ours": ["one"]})
    record.with_name("b-2.1.events.jsonl").touch()
    code, text = command(*write)
    expect(code == 1 and "1 of the answers in the folder b" in text and not hashes.exists(), text)
    check_grades.accept(checks / "b")
    rules.write_json(checks / "a" / "pins", {"frozen_sha256": "another"})
    code, text = command(*write)
    expect(code == 1 and "different freeze files" in text and not hashes.exists(), text)
    rules.write_json(checks / "a" / "pins", {"frozen_sha256": world.freeze["sha256"]})
    listed = (world.keys / slots.HASH_LIST).read_bytes()
    (world.keys / slots.HASH_LIST).unlink()
    for blank in ("--write-hashes=", "--w="):
        code, text = command("cases", world.cases, world.keys, blank)
        expect(code == 1 and "blank" in text and not (world.keys / slots.HASH_LIST).exists(), text)
    expect(command("cases", world.cases, "")[0] == 1, "a blank keys folder")
    code, text = command(*write)
    expect(code == 0 and hashes.exists(), text)
    held = rules.read_json(world.keys / slots.HASH_LIST)
    expect(held["reviewed_sha256"] == world.freeze["sha256"] and held["cases_sha256"] == rules.cases_digest(rules.read_json(hashes)["sha256"]), held)
    # Cases that were reviewed under another freeze file are not handed over.
    rules.write_json(world.keys / slots.HASH_LIST, {**held, "reviewed_sha256": "another"})
    hand = ("handover", world.cases, world.keys, world.out, "--frozen", world.freeze_file, "--hashes", world.hash_file)
    code, text = command(*hand)
    expect(code == 1 and "reviewed with another freeze file" in text and not (world.keys / "handover").exists(), text)
    # Without a handover nothing is graded. Without a home folder of its own no Codex session starts, whatever form the option has.
    (world.keys / slots.HASH_LIST).write_bytes(listed)
    code, text = command("grade", world.keys, world.out, "--frozen", world.freeze_file)
    expect(code == 1 and "the handover comes first" in text, text)
    code, text = command(*hand[:-1], "")
    expect(code == 1 and "blank" in text, text)
    expect(command(*hand)[0] == 0, "the handover")
    folder = str(world.base)
    for step in (("review", "a", world.cases, world.keys), ("grade", world.keys, world.out)):
        for home, part in (((), "needs --codex-home"), (("--codex-home=",), "blank"), (("--codex-home", ""), "blank"), (("--codex-home", folder, "--codex-ho="), "blank"),
                           (("--codex-home", Path.home() / ".codex"), "ordinary")):
            if part == "ordinary" and not (Path.home() / ".codex").is_dir():
                continue
            # A computer without Codex runs this too. No session starts, so any program can stand in.
            code, text = command(*step, "--frozen", world.freeze_file, "--codex", sys.executable, *home)
            expect(code == 1 and part in text, (step[0], home, text))
    # Another key list stops the grading before any session.
    rules.write_json(world.keys / slots.HASH_LIST, {**held, "more": 1})
    code, text = command("grade", world.keys, world.out, "--frozen", world.freeze_file)
    expect(code == 1 and "other keys" in text, text)
    expect(command("review", world.cases)[0] == 1, "a review without its author")
    for good in ("a-1:claim:5", "b-6:claim:1"):
        small.wrong_key(good)
    for bad in ("a-1:claim:6", "a-1:trap:1", "c-1:claim:1"):
        try:
            small.wrong_key(bad)
        except argparse.ArgumentTypeError:
            continue
        raise AssertionError(bad)


def all_runs_start(root):
    """The stand-in for the host plays all 24 runs. Each arm gets its own prompt and skills, and nothing is repeated."""
    bench = selftest_batch.Bench(root, CASES)
    # The freeze holds exactly what the step `files` prints.
    code, text = command("files")
    listed = [rules.REPO / name for name in text.split()]
    expect(code == 0 and [small.in_repo(path) for path in listed] == small.frozen_files(), text)
    bench.frozen.write_text(json.dumps(freeze(list(map(str, listed)), bench.claude)), encoding="utf-8")
    # One command compares a whole freeze file, before the authors start.
    code, text = command("files", "--frozen", bench.frozen)
    expect(code == 0 and f"all {len(listed)} files, for round {small.ROUND}" in text, text)
    for name in ("skills/check/SKILL.md", "evals/grading/grader.json", "evals/small/README.md"):
        kept = without(bench.frozen, name)
        code, text = command("files", "--frozen", bench.frozen)
        expect(code == 1 and name in text, text)
        bench.frozen.write_bytes(kept)
    lines, argv = [], bench.argv(whole=True)
    expect(run_batch.run(argv, bench.claude, lines.append) == 0, lines)
    records = bench.records()
    expect({(one["case"], one["arm"], one["run"]) for one in records} == {(case, arm, 1) for case in CASES for arm in ARMS}, lines)
    expect(len(records) == 24 == bench.count_launches() and all(one["output"] for one in records), lines)
    arms = rules.read_json(rules.CONFIG)["arms"]
    prompts = Counter(arm for launch in bench.launches() for arm in ARMS if arms[arm]["steps"][0]["prompt"] in launch["args"])
    expect(prompts == {PLAIN: 12, TESTED: 12}, prompts)
    expect(run_batch.run(argv, bench.claude, lines.append) == 0 and bench.count_launches() == 24, "a finished batch ran again")
    # The freeze of the full test does not cover this plan.
    # The folder belongs to these settings, also for a freeze that holds both files.
    pins = rules.read_json(bench.out / "index" / "batch.pins")
    expect(pins["config_sha256"] == sha256((HERE / "plan.json").read_bytes()), pins)
    rules.write_json(bench.out / "index" / "batch.pins", {**pins, "config_sha256": sha256((HERE.parent / "runner" / "arms.json").read_bytes())})
    refuses(lambda: run_batch.run(argv, bench.claude, lines.append), "config_sha256")
    # A folder that does not say which settings it had is refused too, and so is a blank list of hashes.
    rules.write_json(bench.out / "index" / "batch.pins", {name: value for name, value in pins.items() if name != "config_sha256"})
    refuses(lambda: run_batch.run(argv, bench.claude, lines.append), "config_sha256")
    refuses(lambda: run_batch.run([*argv, "--hashes="], bench.claude, lines.append), "blank")
    bench.frozen.write_text(json.dumps(freeze([str(path) for path in listed if path not in small.OWN], bench.claude)), encoding="utf-8")
    refuses(lambda: run_batch.run(argv, bench.claude, lines.append), "the freeze does not hold these scripts")


CHECKS = {
    "the plan follows the full test": the_plan_follows_the_full_test,
    "the prompt lacks only the labels": the_prompt_lacks_only_the_labels,
    "the page and the script agree": the_page_and_the_script_agree,
    "scores: every reading has its turn": every_reading_has_its_turn,
    "scores: one strong word on a wrong claim decides": strong_words_need_no_vote,
    "scores: a lost slot never helps": a_lost_slot_never_helps,
    "scores: a loss alone goes to the maintainer": a_loss_alone_goes_to_the_maintainer,
    "scores: what is known about a loss stays": what_is_known_about_a_loss_stays,
    "scores: one advice for a repeat": one_advice_for_a_repeat,
    "scores: a pass can wait for the maintainer": a_pass_can_wait,
    "scores: what is said beside a lead": what_is_said_beside_a_lead,
    "maintainer: the draw follows the page": the_draw_follows_the_page,
    "maintainer: a case without a reply is not drawn": a_case_without_a_reply_is_not_drawn,
    "maintainer: a letter can be corrected": a_letter_can_be_corrected,
    "maintainer: the letters": letters_are_read_rightly,
    "maintainer: strong words are asked twice": strong_words_are_asked_twice,
    "whole: from the records to the report": whole_test,
    "whole: a grading by hand replaces the marks": a_redo_replaces_the_marks,
    "whole: a failed grading hides no reply": a_failed_grading_hides_no_reply,
    "whole: a saved grading stays known": a_saved_grading_stays_known,
    "whole: the other grading is always done": the_other_grading_is_always_done,
    "whole: a case that lost both replies": a_case_that_lost_both_replies,
    "whole: two lost slots stop it": two_lost_slots_stop_it,
    "whole: the first steps know the plan": the_first_steps_know_the_plan,
    "whole: all 24 runs start": all_runs_start,
}


if __name__ == "__main__":
    selftest.POOL_SECONDS, selftest.SINGLE_SECONDS, selftest.ALL_SECONDS = 400, 60, 540
    selftest.main(CHECKS, {})
