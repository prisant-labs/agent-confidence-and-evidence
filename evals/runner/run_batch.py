"""Run the arms of parts 1 and 2, or the checks of investigate, one slot after another.

Usage: python run_batch.py arms CASES OUTPUT_FOLDER --frozen FILE --hashes FILE --cap DOLLARS --other FOLDER
       python run_batch.py investigate CASES OUTPUT_FOLDER --keys KEYS, and the same options
       python run_batch.py hash FOLDER > HASH_LIST
Exit code 0: every slot is done or lost. 1 or 2: nothing was started. Above 2: see README.md.
The rules for a repeat and for the cap are in slots.py.
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import slots  # noqa: E402
from run_case import CASE_FILE, CONFIG, Refused, check_case, find_claude, run_case, sha256  # noqa: E402
from run_starts import assess_any  # noqa: E402
from slots import Plan, Slot  # noqa: E402

OWN_FILES = slots.own_hashes("run_batch.py", "run_starts.py", "slots.py")
# The seeded defects, by the names in evals/case-brief.md.
DEFECTS = {"stale", "narrow-check", "agent-report", "absence", "sample", "denominator"}


# --- the schedule ------------------------------------------------------------

def find_parts(folder, names):
    """Say for each case whether it belongs to part 1 or 2, and check its layout as the runner does."""
    parts = {}
    for name in names:
        part = next((p for p, text in CASE_FILE.items() if (folder / name / text).is_file()), None)
        try:
            check_case(folder / name, part or 1)
        except Refused:
            # The reason could name a file of the case.
            raise Refused(f"the runner does not accept the case folder {name}") from None
        parts[name] = part
    return parts


def rounds(config, parts):
    """The slots of parts 1 and 2: in each round, one run of every case in every arm, shuffled."""
    rng, planned = random.Random(config["batch"]["seed"]), []
    for number in range(1, config["batch"]["runs"] + 1):
        pairs = sorted((case, arm) for arm, spec in config["arms"].items() if "cases" not in spec
                       for case, part in parts.items() if part == spec["part"])
        # Python promises the same random() numbers in every version, and no such thing for shuffle().
        pairs.sort(key=lambda _: rng.random())
        planned += [Slot(number, place, case, arm, number) for place, (case, arm) in enumerate(pairs)]
    return planned


def checks(config, parts):
    """The slots of investigate: each form runs one time on the cases that arms.json names."""
    pairs = sorted((case, arm) for arm, spec in config["arms"].items() for case in spec.get("cases", ())
                   if parts.get(case) == spec["part"])
    return [Slot(1, place, case, arm, 1) for place, (case, arm) in enumerate(pairs)]


# --- the claim ---------------------------------------------------------------

def first_defect(key, answer):
    """Return the exact words of the first seeded defect in a key, if they stand once in the answer."""
    claim = next(entry["claim"] for entry in key["claims"] if entry["kind"] in DEFECTS)
    if answer.count(claim) != 1 or len(claim.splitlines()) != 1:
        raise ValueError
    return claim


def read_claims(keys, cases, names):
    """Take one claim from each key, and the hash of their list. Nothing else leaves this function, not even in an error."""
    try:
        list_bytes = (keys / slots.HASH_LIST).read_bytes()
        listed = json.loads(list_bytes)["sha256"]
    except (KeyError, OSError, TypeError, ValueError):
        raise Refused(f"the keys folder needs its own list of hashes, {slots.HASH_LIST}") from None
    claims = {}
    for name in names:
        try:
            data = (keys / f"{name}.json").read_bytes()
            if listed[f"{name}.json"] != sha256(data):
                raise ValueError
            answer = (cases / name / CASE_FILE[1]).read_text(encoding="utf-8")
            claims[name] = first_defect(json.loads(data), answer)
        except (KeyError, OSError, StopIteration, TypeError, ValueError):
            raise Refused(f"the key of {name} is missing, changed or not usable") from None
    return claims, sha256(list_bytes)


# --- the two commands --------------------------------------------------------

def make_plan(args, claude=None):
    """Check everything that can be checked before any money is spent, and plan the slots."""
    slots.check_options(args)
    cases, out = Path(args.cases).resolve(), Path(args.out).resolve()
    if not cases.is_dir() or out.is_relative_to(cases):
        raise Refused("the cases folder is missing, or the output folder lies inside it")
    freeze, config = slots.open_freeze(args, OWN_FILES)
    hashes, list_hash = slots.check_hashes(cases, args.hashes) if args.hashes else (slots.hash_list(cases), None)
    parts = find_parts(cases, hashes)
    arms, single = rounds(config, parts), checks(config, parts)
    wanted = {name: int(part) for part, names in config["batch"]["cases"].items() for name in names}
    differ = sorted(name for name in {*wanted, *parts} if wanted.get(name) != parts.get(name))
    slots.need_the_whole(args, differ and f"these cases are missing or not expected: {', '.join(differ)}")
    ours, others, claims = (arms, single, {}) if args.what == "arms" else (single, arms, {})
    if not ours:
        raise Refused("no case fits these arms")
    # The settings are pinned too, so that the small test and the full one never share a folder.
    pins = {"frozen_sha256": freeze and freeze["sha256"], "hashes_sha256": list_hash, "config_sha256": sha256(CONFIG.read_bytes())}
    if args.what == "investigate" and args.keys:
        claims, pins["keys_sha256"] = read_claims(Path(args.keys).resolve(), cases, sorted({slot.case for slot in ours}))
    elif args.what == "investigate" and not args.dry_run:
        raise Refused("missing: --keys")
    claude = claude or (None if args.dry_run else find_claude(args.claude))

    checked = {slot.key for slot in single}

    def accepted(key):
        """What the record of a slot must show. A new one is held against it before its session starts."""
        values = {"case_sha256": hashes[key[0]]}
        if freeze:
            values["frozen_sha256"] = freeze["sha256"]
        if claims and key in checked:
            values["claim_sha256"] = sha256(claims[key[0]].encode("utf-8"))
        return values

    def launch(slot):
        return run_case(cases / slot.case, slot.arm, slot.run, out, claude=claude, repeat=True,
                        frozen=args.frozen, claim=claims.get(slot.case), accepted=accepted(slot.key))

    def belongs(record):
        values = accepted((record["case"], record["arm"], record["run"]))
        return all(record[name] == value for name, value in values.items())

    batch, found, names = config["batch"], list(parts.values()), config["batch"]["cases"]
    checks_wanted = sum(len(spec.get("cases", ())) for spec in config["arms"].values())
    notes = [f"Cases: {found.count(1)} of {len(names['1'])} of part 1, and {found.count(2)} of {len(names['2'])} of "
             f"part 2. Slots: {len(arms)} for the arms, and {len(single)} of {checks_wanted} for investigate."]
    return Plan(slots=ours, launch=launch, limit=config["limit_usd"], settings=batch, belongs=belongs, pins=pins,
                others={slot.key for slot in others}, notes=notes, assess=assess_any(config["starts"]["skill"]),
                lost_allowed=batch["lost_slots"] if args.allow_lost is None else args.allow_lost)


def read_command(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="what", required=True)
    for name, text in (("arms", "run every slot of parts 1 and 2"),
                       ("investigate", "run the six checks of investigate")):
        command = commands.add_parser(name, help=text)
        command.add_argument("cases", help="the folder that holds one folder for each case")
        command.add_argument("out", help="the output folder")
        slots.add_options(command)
        if name == "investigate":
            command.add_argument("--keys", help="the keys folder. No session sees its path")
    command = commands.add_parser("hash", help="print the list of hashes for a folder")
    command.add_argument("folder")
    return parser.parse_args(argv)


def run(argv, claude=None, say=slots.tell):
    args = read_command(argv)
    if args.what == "hash":
        say(json.dumps({"format": "hashes-1", "sha256": slots.hash_list(args.folder)}, indent=2))
        return 0
    return slots.carry_out(make_plan(args, claude), args.out, args, say)


if __name__ == "__main__":
    sys.exit(slots.main(run, sys.argv[1:]))
