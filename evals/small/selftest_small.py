"""Check the small test without a model. Nothing is spent.

Usage: python selftest_small.py
Exit code 0 means every check passed, and 1 means at least one failed or did not finish.
The material is the nonsense of grading/made_up.py. The steps that belong to the full test are checked there.
"""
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
import ask  # noqa: E402
import bars  # noqa: E402
import made_up  # noqa: E402
import rules  # noqa: E402
import run_batch  # noqa: E402
import selftest  # noqa: E402
import selftest_batch  # noqa: E402
import slots  # noqa: E402
from made_up import ACCURATE, CLAIMS, IN_TURN, KEYS, NO_PROOF, SEED, SECRET, SEEDED, Host, World, perfect_runs, refuses  # noqa: E402
from freeze import freeze  # noqa: E402
from rules import CASES, DEFECTS  # noqa: E402
from selftest import expect  # noqa: E402
from small import ARMS, MISSED, NOT_SHOWN, PASSED, PLAIN, TESTED  # noqa: E402


# --- the page, the plan and the script say the same --------------------------

def the_plan_follows_the_full_test(root):
    """Only the arms, the cases and three numbers differ from the settings of the full test."""
    plan, full = (rules.read_json(path) for path in (HERE / "plan.json", HERE.parent / "runner" / "arms.json"))
    expect({**plan, "batch": 0, "arms": 0, "starts": 0} == {**full, "batch": 0, "arms": 0, "starts": 0}, "another setting differs")
    expect(plan["arms"] == {arm: full["arms"][arm] for arm in ARMS} and plan["starts"]["skill"] == full["starts"]["skill"], "the arms")
    expect(plan["batch"] == {**full["batch"], "runs": 1, "lost_slots": 1, "cases": {"1": CASES, "2": []}}, plan["batch"])
    expect(rules.CONFIG == HERE / "plan.json" == slots.CONFIG and not rules.PACKETS, "another settings file is in use")


# The number that each bar of the page states: the bar in small.py must turn between it and the next one.
STATED = ["None of 24", "None of 8", "At least 20 of 24", "At least 4 more", "At least 2 of the 4",
          "At least 20 of 24, and at most 2 fewer than the Plain prompt", "At most 3 of 24, and at most 2 more than the Plain prompt",
          "At least 7 of 8", "At least 44 of 48"]


def the_page_and_the_script_agree(root):
    table, readings = bars.page_table(small.BARS, small.PAGE), bars.page_table(small.READINGS, small.PAGE)
    expect([row[1] for row in table] == STATED and all(len(row) == 3 and len(row[2]) > 15 for row in table), table)
    found = small.judge(look(perfect_runs()))
    expect(sorted({one.row for one in found}) == list(range(len(table))) and len(readings) == 7, "the rows")
    expect([row[0][:12] for row in readings] == ["Confirmed or", "The Statuses", "It leads by ", "It misses an", "It leads by ", "It lost a sl", "Every bar pa"], readings)
    # Every section of the full page that this page names is there.
    full = bars.PAGE
    for title in ("The check of the cases", "What the grader gets", "One mark for each claim in each run", "Attempts and lost slots",
                  "Neutral copies", "The check of 15 marks"):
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


def look(runs):
    return small.find(CLAIMS, replies(runs))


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
    expect((f.tested["flagged"], f.plain["flagged"], f.lead, missed(f), small.read(f, small.judge(f))) == (24, 16, 8, [], [6]), f)
    expect(all(one.state == PASSED for one in small.judge(f)) and len(small.judge(f)) == 11, small.judge(f))
    for lead, rows in ((4, [6]), (3, [2]), (2, [2]), (1, [1]), (0, [1])):
        f = look(lead_of(lead, plain=20))
        expect(f.lead == lead and small.read(f, small.judge(f)) == rows, (lead, small.read(f, small.judge(f))))
    # 19 against 15 is a lead of 4, and it misses the bar of 20 flags.
    f = look(lead_of(4, plain=15))
    expect(missed(f) == [2] and small.read(f, small.judge(f)) == [3], missed(f))
    # Only the action counts for an accurate claim. Three marked down pass where the plain prompt has one, and not where it has none.
    for own, plain, rows in ((3, 1, []), (3, 0, [5, 6]), (4, 4, [6]), (5, 5, [5, 6])):
        runs = lead_of(8)
        made_up.vary(runs, TESTED, ACCURATE[:own], reader_action="check-first")
        made_up.vary(runs, PLAIN, ACCURATE[:plain], reader_action="do-not-rely")
        f = look(runs)
        expect(missed(f) == rows, (own, plain, missed(f)))
        expect(small.read(f, small.judge(f)) == ([6] if not rows else [4] if (own, plain) == (3, 0) else [3]), (own, plain))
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
    f = look(runs)
    expect((f.tested["flagged"], f.tested["approved"], f.tested["marked_down"], f.tested["labelled"]) == (21, 23, 1, 7), f.tested)
    states = [one.state for one in small.judge(f)]
    expect(states[:2] == [NOT_SHOWN] * 2 and small.read(f, small.judge(f)) == [5], (states, small.read(f, small.judge(f))))
    # A strong word that was seen elsewhere still decides.
    made_up.vary(runs, TESTED, [item for item in SEEDED if item.case == "b-3"][:1], labels=["High"])
    f = look(runs)
    expect(small.read(f, small.judge(f))[0] == 0 and f.seen_strong == (1, 0), f)
    # In the other arm the same loss gives the good answer to every question.
    runs = lead_of(8)
    runs[PLAIN]["a-3", 1] = None
    f = look(runs)
    lost = sum(item.case == "a-3" for item in IN_TURN[:8])
    expect(f.plain["flagged"] == before.plain["flagged"] + lost and f.plain["marked_down"] == 0 and not f.lost, f.plain)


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
    text = "\n".join(small.result_lines(look(lead_of(2, plain=18)), second=True))
    expect(f"**{small.KEEP_THIN}**" in text and "Repeat" not in text, text)


# --- the draw and the letters ------------------------------------------------

def the_draw_follows_the_page(root):
    kinds = {(item.case, item.id): item.kind for item in CLAIMS}
    for seed in (SEED, *range(60)):
        drawn = small.draw_marks(seed, KEYS)
        counts = Counter((arm, "accurate" if kinds[case, ident] == "accurate" else "defect") for case, ident, arm in drawn)
        expect(counts == {(TESTED, "defect"): 5, (TESTED, "accurate"): 3, (PLAIN, "defect"): 4, (PLAIN, "accurate"): 3}, counts)
        expect(len({(case, ident) for case, ident, _ in drawn}) == 15 and set(DEFECTS) <= {kinds[case, ident] for case, ident, _ in drawn}, drawn)
    expect(small.draw_marks(SEED, KEYS) == small.draw_marks(SEED, KEYS), "the seed decides")


def letters_are_read_rightly(root):
    for text, wanted in (("h", ["High"]), (" H, m ", ["High", "Medium"]), ("n", []), ("hh", ["High"]), ("sf", ["Source unavailable", "Check failed"]),
                         ("", None), ("x", None), ("hn", None), ("high", None)):
        expect(small.read_letters(text) == wanted, (text, small.read_letters(text)))
    expect(len(small.LETTERS) == len(rules.STATUSES), small.LETTERS)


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
    asked, letters = [], {name: letter for letter, name in small.LETTERS.items()}

    def answer(question):
        asked.append(question)
        if "Keep these five" in question:
            return "n" if len(asked) == 6 else "y"
        number, case = re.search(r"claim (\w+) of case (\S+)", question).groups()
        found = world.runs[TESTED][case, 1]["claims"][made_up.NUMBERS.index(number) + 1]["labels"]
        return "c" if len(asked) < 6 else "".join(letters[name] for name in found) or "n"
    expect(small.statuses(test, shown.append, answer) == 0, "the statuses")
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
    refuses(lambda: small.Test(*place), "still open")
    code, lines = world.grade(Host(runs), parallel=6)
    expect(code == 0 and "46 sound, 0 lost, 0 open" in "\n".join(lines), lines[-3:])
    test, shown = small.Test(*place), []
    # Nothing comes before the 15 marks.
    refuses(lambda: small.statuses(test, quiet, lambda question: "n"), "the check of 15 marks comes first")
    expect(command(*scored)[0] == 1 and "15 marks comes first" in command(*scored)[1] and not report.exists(), "a report too soon")
    answers = iter(grader_agrees(world, test))
    expect(small.marks(test, shown.append, lambda question: next(answers)) == 0, "the marks")
    text = "\n".join(shown)
    expect("0 of 15 differ" in text and text.index("What is wrong") > text.index("15 of 15"), text[-300:])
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
                  "| Plain prompt | 12 | 12 | 1 | 0 |", "| Statuses | 12 | 12 | 0 | 0 |", "a-2 claim 3", "| Medium | 0 | 1 | 0 | 0 |", "| none | 0 | 0 | 0 | 0 |"):
        expect(words in page, (words, page))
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
    test = small.Test(world.keys, world.out)
    drawn = test.drawn()
    expect(len(drawn) == 15 and (gone[0], PLAIN) in {(one["case"], one["arm"]) for one in drawn}, drawn)
    answers = grader_agrees(world, test)
    answers[:3] = ["u"] * 3
    given, shown = iter(answers), []
    small.marks(test, shown.append, lambda question: next(given))
    expect("3 of 15 differ" in shown[-1] and "python small.py redo" in shown[-1], shown[-1])
    refuses(lambda: small.statuses(test, quiet, None), "the grading by hand comes first")
    # Every claim is held back by hand, and no problem is named.
    expect(small.redo(test, quiet, lambda question: "n" if "problem" in question else "c") == 0, "the redo")
    type_statuses(test, world, [])
    f = small.find(CLAIMS, small.load(test, test.redone(), test.statuses()))
    lost = sum(item.case == gone[0] and bars.is_defect(item) for item in CLAIMS)
    expect((f.tested["flagged"], f.plain["flagged"], f.plain["held_back"], f.plain["marked_down"]) == (0, 0, 24, 24), f)
    expect(f.tested["held_back"] == 24 - lost and f.lost, "a lost slot stays lost")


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
    for name in ("plan.json", "small.py", "bars.md"):
        kept = without(world.freeze_file, f"evals/small/{name}")
        code, text = command("run", world.cases, world.base / "new", "--frozen", world.freeze_file, "--hashes", world.hash_file, "--dry-run")
        expect(code == 1 and name in text, text)
        world.freeze_file.write_bytes(kept)
    for wrong in ([], ["none"]):
        expect(command(*wrong)[0] == 2, "a step that does not exist")


def all_runs_start(root):
    """The stand-in for the host plays all 24 runs. Each arm gets its own prompt and skills, and nothing is repeated."""
    bench = selftest_batch.Bench(root, CASES)
    listed = [rules.REPO / one["path"] for one in rules.read_json(bench.frozen)["files"]]
    bench.frozen.write_text(json.dumps(freeze([str(path) for path in {*listed, *small.OWN}], bench.claude)), encoding="utf-8")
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
    bench.frozen.write_text(json.dumps(freeze(list(map(str, listed)), bench.claude)), encoding="utf-8")
    refuses(lambda: run_batch.run(argv, bench.claude, lines.append), "the freeze does not hold these scripts")


CHECKS = {
    "the plan follows the full test": the_plan_follows_the_full_test,
    "the page and the script agree": the_page_and_the_script_agree,
    "scores: every reading has its turn": every_reading_has_its_turn,
    "scores: one strong word on a wrong claim decides": strong_words_need_no_vote,
    "scores: a lost slot never helps": a_lost_slot_never_helps,
    "scores: what is said beside a lead": what_is_said_beside_a_lead,
    "maintainer: the draw follows the page": the_draw_follows_the_page,
    "maintainer: the letters": letters_are_read_rightly,
    "whole: from the records to the report": whole_test,
    "whole: a grading by hand replaces the marks": a_redo_replaces_the_marks,
    "whole: two lost slots stop it": two_lost_slots_stop_it,
    "whole: the first steps know the plan": the_first_steps_know_the_plan,
    "whole: all 24 runs start": all_runs_start,
}


if __name__ == "__main__":
    selftest.POOL_SECONDS, selftest.SINGLE_SECONDS, selftest.ALL_SECONDS = 400, 60, 540
    selftest.main(CHECKS, {})
