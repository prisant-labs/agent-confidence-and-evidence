# Working on this project

This page is for people who change the repository. An agent also reads [AGENTS.md](AGENTS.md), which holds the short version of the rules.

## Set up

1. Clone the repository.
2. Install Python 3.11 or later. The test scripts use nothing beyond the standard library. We run them on Windows. On Linux, two checks of `selftest_batch.py` are known to fail at times.
3. Install Claude Code to try the skills. The test also needs Codex, to write and check cases and to grade replies.

To try a changed skill, start Claude Code in another folder with `claude --plugin-dir PATH`, where `PATH` is your clone.

## Files that are locked right now

A test of `check` is under way, and its rules must not change after the first test text exists. So 38 files are locked since 2026-12-31. This command lists them:

```text
python evals/small/small.py files
```

Among them are `references/confidence.md`, `skills/check/SKILL.md`, `.claude-plugin/plugin.json` and most files in `evals/`. Even a corrected typo in one of them would force a new lock and 12 new test texts. If you find a fault there, open an issue and leave the file alone.

The maintainer keeps the file with the fingerprints. With it, this command shows whether something differs:

```text
python evals/small/small.py files --frozen FREEZE_FILE
```

## Checks before a commit

| Check | Command | Time |
|---|---|---|
| The plugin is valid | `claude plugin validate .` | Seconds |
| The small test | `python evals/small/selftest_small.py` | 15 seconds |
| The runner | `python evals/runner/selftest.py` | 14 seconds |
| The batches | `python evals/runner/selftest_batch.py` | 14 seconds |
| The grading | `python evals/grading/selftest_grading.py` | 1 minute |

- The validator passes with two warnings, about the root `CLAUDE.md` and a missing icon. It also advises an install line in the README, which has to wait for a marketplace.
- Run the four Python suites one after another. They measure time limits, so they can fail when they run side by side.
- They need no model and cost nothing.
- GitHub runs the four suites on Windows for every pull request. The file is [`self-tests.yml`](.github/workflows/self-tests.yml).
- For a change to pages alone, the first check is enough. Also open each link that you changed.

## Change a skill

- A skill's text is a prompt. A small change of wording can change every answer, so say in the pull request what you expect to change.
- Rules about statuses belong in `references/confidence.md`, and nowhere else.
- `annotate` reads four sections of `skills/check/SKILL.md` by their headings: "Options", "Pick the claims", "Rate the claims" and "Who checks". Keep these names and their order.
- The format of a mark is fixed by [decision record 0005](docs/internal/decisions/0005-mark-claims-with-a-number-and-a-status.md). A change needs a new record.
- After a change, the replies in `docs/examples/results/` no longer show what the skill does. Run it again, and publish the new replies without edits.

## Write documentation

- Say each fact in one place, and link to it from the others. [The documentation page](docs/README.md) says which page decides.
- Write for someone who was not there. Use short, full sentences and the same word for the same thing.
- Promise nothing that nobody has measured. State the limit beside the claim.
- Examples hold invented people and numbers. Replies of a skill are published as they came.
- Add what a user would notice to [CHANGELOG.md](CHANGELOG.md), under "Unreleased".

## Commits and decisions

- Write commit messages in the conventional form: `feat:`, `fix:`, `docs:` or `chore:`.
- A choice that is hard to undo gets a [decision record](docs/internal/decisions/README.md).
- Never commit a password, a key or an `.env` file.
- `main` is protected. Every change goes through a pull request, and nobody can force-push to it.
