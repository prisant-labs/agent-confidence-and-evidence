"""Print a freeze file: the SHA-256 of each named file, and the version of the host.

Usage: python freeze.py FILE... > FREEZE_FILE
Then: python run_case.py ... --frozen FREEZE_FILE
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_case import REPO, Refused, find_claude, host_version, sha256  # noqa: E402


def entry(name):
    path = Path(name).resolve()
    if not path.is_file() or not path.is_relative_to(REPO):
        raise Refused(f"not a file of this repository: {name}")
    return {"path": path.relative_to(REPO).as_posix(), "sha256": sha256(path.read_bytes())}


def freeze(names, claude):
    entries = {item["path"]: item for item in map(entry, names)}
    return {"host_version": host_version(claude), "files": [entries[path] for path in sorted(entries)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--claude", help="path of the claude program")
    args = parser.parse_args()
    try:
        print(json.dumps(freeze(args.files, find_claude(args.claude)), indent=2))
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
