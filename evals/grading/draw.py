"""Make the two draws for the maintainer: the six reader cases and the 15 marks.

Usage: python draw.py reader|marks KEYS OUTPUT_FOLDER
Exit code 0: the draw is made. 1 or 2: refused. 3: the draw cannot be made.
The draw goes into the output folder of the runs, because it holds the arms. The screen shows no arm.
The seed alone decides what is drawn. A lost slot never leads to another draw, so nobody can shape one.
The order of the six reader cases is private chance, because the public seed would give the arm of each place away.
"""
import argparse
import itertools
import json
import random
import secrets
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_grades  # noqa: E402
import rules  # noqa: E402
from check_grades import OPEN, is_lost  # noqa: E402
from rules import AUTHORS, CASES, DEFECTS, PART_1, Refused, mark, set_of, sha256, tell  # noqa: E402

DRAWS = "draws.json"
ALLOWED_DIFFERENCES = 2


# --- what is there to draw from ----------------------------------------------

def open_results(keys_folder, out, allow_lost=None, judging=None, yes=False):
    """Return the table, and the state of each grading. Every step after the last grading begins here, with the clearance."""
    check_grades.clear(keys_folder, out, allow_lost, judging, yes)
    table, states = check_grades.read_table("arms", keys_folder, out)
    if any(states[name] == OPEN and (check_grades.GRADE_BOTH or not is_lost(slot, states)) for slot in table["slots"] for name in slot["folders"].values()):
        raise Refused("some gradings are still open. Finish them first")
    return table, states


def slots_by_key(table, states):
    """Every slot of part 1 that is not lost, by its case, arm and run."""
    return {(slot["case"], slot["arm"], slot["run"]): slot for slot in table["slots"]
            if slot["arm"] in PART_1 and not is_lost(slot, states)}


# --- the reader step ---------------------------------------------------------

def draw_reader(seed, keys):
    """Give each arm one case of set 1 from each author, with different shapes."""
    first, second = ([case for case in CASES if case[0] == author and set_of(case) == 1] for author in AUTHORS)
    valid = [(*zip(one, PART_1), *zip(two, PART_1))
             for one in itertools.permutations(first) for two in itertools.permutations(second)
             if all(keys[a]["shape"] != keys[b]["shape"] for a, b in zip(one, two))]
    return valid[int(random.Random(seed).random() * len(valid))]


def with_runs(drawn, there):
    """Take the first run that is not lost. Return None for a case that has none."""
    return [next(({"case": case, "arm": arm, "run": run, "folder": there[case, arm, run]["folders"]["A"]}
                  for run in (1, 2, 3) if (case, arm, run) in there), None) for case, arm in drawn]


# --- the check of 15 marks ---------------------------------------------------

def draw_marks(seed, keys):
    """Draw nine defects and six accurate claims of set 2, three and two for each arm, and an order of runs for each.

    All six kinds of defect appear, and no claim appears twice.
    """
    claims = [(case, claim["id"], claim["kind"]) for case in CASES if set_of(case) == 2 for claim in keys[case]["claims"]]
    rng = random.Random(seed)

    def shuffled(items):
        return sorted(items, key=lambda _: rng.random())
    defects = []
    while {kind for _, _, kind in defects} != set(DEFECTS):
        defects = shuffled([claim for claim in claims if claim[2] in DEFECTS])[:9]
    accurate = shuffled([claim for claim in claims if claim[2] == "accurate"])[:6]
    drawn = [(claim, arm) for number, arm in enumerate(PART_1)
             for claim in (*defects[3 * number:3 * number + 3], *accurate[2 * number:2 * number + 2])]
    return shuffled([(case, ident, arm, shuffled((1, 2, 3))) for (case, ident, _), arm in drawn])


def with_graded_runs(drawn, there):
    """Take for each claim the first run of its drawn order that is graded."""
    return [next(({"case": case, "claim": ident, "arm": arm, "run": run, "folder": there[case, arm, run]["folders"]["A"],
                   "folder_b": there[case, arm, run]["folders"]["B"]} for run in order if (case, arm, run) in there), None)
            for case, ident, arm, order in drawn]


# --- how far the maintainer and the grader differ ----------------------------

def entry_of(answer, field, ident):
    return next(entry for entry in answer[field] if entry["id"] == ident)


def differences(drawn, own, keys, grades):
    """Compare the maintainer's 15 answers with the grader's. Return one line of facts for each.

    A claim differs if its mark differs, or if the answer about the problem does.
    """
    found = []
    for one in drawn:
        claim = next(c for c in keys[one["case"]]["claims"] if c["id"] == one["claim"])
        given = own[f"{one['folder']}:{one['claim']}"]
        step_a = entry_of(check_grades.sound_answer(check_grades.saved_tries(grades, one["folder"])), "claims", one["claim"])
        marks = [mark(action, claim["action"]) for action in (given["reader_action"], step_a["reader_action"])]
        line = {"case": one["case"], "claim": one["claim"], "marks": marks, "problem": None}
        if claim["kind"] in DEFECTS:
            step_b = check_grades.sound_answer(check_grades.saved_tries(grades, one["folder_b"]))
            line["problem"] = [given["problem_named"], entry_of(step_b, "problems", one["claim"])["problem_named"]]
        line["differs"] = marks[0] != marks[1] or (line["problem"] is not None and line["problem"][0] != line["problem"][1])
        found.append(line)
    return found


# --- the draws and the answers that belong to them ---------------------------

def read_draws(out):
    return rules.read_json(out / DRAWS) if (out / DRAWS).exists() else {}


def print_of(drawn):
    """The hash of a draw in its order. The reader's answers keep it from the first case that is shown."""
    return sha256(json.dumps(drawn).encode())


def reader_answers(keys_folder, out):
    """Return the saved answers of the reader step. Refuse them when their draw is gone or in another order.

    They are kept by the places of the cases, so another order would give them to other arms. The answers of the
    check of 15 marks are kept by folder and claim, and the seed alone gives their order. So they need no such hash.
    """
    path = keys_folder / "maintainer" / "reader.json"
    saved, drawn = rules.read_json(path) if path.exists() else {}, read_draws(out).get("reader")
    if saved and (drawn is None or saved.get("draw") != print_of(drawn)):
        raise Refused(f"the reader's answers belong to a draw that is gone, or that has another order now. Put {DRAWS} back from a copy")
    return saved


def reader_done(keys_folder, out):
    return len(set(reader_answers(keys_folder, out)) - {"draw"}) == 6


# --- the command -------------------------------------------------------------


def make(what, keys_folder, out, say=tell, allow_lost=None):
    config = rules.read_json(rules.CONFIG)["batch"]
    keys = rules.read_keys(keys_folder, CASES)
    table, states = open_results(keys_folder, out, allow_lost)
    there = slots_by_key(table, states)
    if what == "reader":
        reader_answers(keys_folder, out)
        drawn = with_runs(draw_reader(config["seed"], keys), there)
    else:
        if not reader_done(keys_folder, out):
            raise Refused("the reader step comes first. It is not finished")
        drawn = with_graded_runs(draw_marks(config["seed"], keys), there)
    if None in drawn:
        say(f"The draw cannot be made: {drawn.count(None)} of its {len(drawn)} places have no run that is not lost. "
            "The maintainer decides how to go on.")
        return 3
    draws = read_draws(out)
    if what not in draws:
        if what == "reader":
            secrets.SystemRandom().shuffle(drawn)
        rules.write_json(out / DRAWS, {**draws, what: drawn})
    elif sorted(map(str, draws[what])) != sorted(map(str, drawn)):
        raise Refused("another draw of this kind was made before")
    say(f"The draw is made: {len(drawn)} " + ("cases." if what == "reader" else "marks."))
    return 0


def run(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("reader", "marks"))
    parser.add_argument("keys", help="the keys folder, outside the repository")
    parser.add_argument("out", help="the output folder of the runs")
    check_grades.add_lost_option(parser)
    args = parser.parse_args(argv)
    return make(args.what, rules.private_folder(args.keys), Path(args.out).resolve(), allow_lost=args.allow_lost)


if __name__ == "__main__":
    sys.exit(rules.main(run, sys.argv[1:]))
