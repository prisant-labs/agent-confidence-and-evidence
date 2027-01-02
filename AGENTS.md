# agent-confidence-and-evidence

This project is building a plugin for Claude Code and Codex that shows how confident you should be in each important claim an AI agent makes, and the evidence behind it.

This page is for agents that change the repository. An agent that only uses the plugin reads `docs/for-agents.md`.

## Where things are

| Path | What it holds |
|---|---|
| `skills/` | The three skills: `check`, `annotate` and `investigate` |
| `references/confidence.md` | The rules for every status. All three skills read it |
| `docs/` | Pages for users and technical readers. `docs/README.md` lists them, and says which page decides |
| `docs/examples/` | Invented inputs, and real replies that nobody edited |
| `docs/internal/decisions/` | Why the project is built as it is |
| `evals/` | The test: its rules, scripts and self-tests. `evals/arms/no-levels/` is a changed copy of `check` for the test, and no skill of the plugin |

- `_local/` is private to the maintainer's computer. If it exists, look there first, because Git ignores it and most searches skip it. Its own README says what each folder holds.
- A tracked file never cites a file inside `_local/`, because nobody else has that file. Naming the folder is fine.
- Read the decisions before you change how the project is built, and add a record when you make such a change.
- `CHANGELOG.md` lists what a user would notice. Add to its "Unreleased" section.

## Locked files

A test of `check` is under way, and 38 files are locked since 2026-12-31. `python evals/small/small.py files` lists them. They include `references/confidence.md`, `skills/check/SKILL.md`, `.claude-plugin/plugin.json` and most of `evals/`.

- Do not change a locked file, not even a typo. Tell the maintainer what you found.
- Never open a test case, an answer key or a grader's mark.
- Do not write a test case if you have read the skills. The authors must not know them.

## Checks

Run every command from the root of the repository.

| Command | When |
|---|---|
| `claude plugin validate .` | Before every commit. It passes with warnings about the root `CLAUDE.md` and a missing icon, and with advice about an install line in the README |
| `python evals/small/selftest_small.py` | After a change in `evals/` |
| `python evals/runner/selftest.py` | The same |
| `python evals/runner/selftest_batch.py` | The same |
| `python evals/grading/selftest_grading.py` | The same |

Run the four suites one after another. They can fail when they run side by side. Together they take about two minutes and cost nothing. GitHub runs them too, for every pull request.

## Rules

- Write commit messages in the conventional form: `feat:`, `fix:`, `docs:`, `chore:`.
- Never commit a password, a key or an `.env` file.
- `main` is protected, so every change needs a pull request.
- Claim nothing about the quality of the ratings that no test has shown.
- Never edit a reply in `docs/examples/results/`. Run the skill again instead.

## Gotchas

- A skill's folder name matches the name in its `SKILL.md`.
- `annotate` finds four sections of `skills/check/SKILL.md` by their headings, so a renamed heading breaks it.
- The pass marks of the full test stand in `evals/bars.md` and in `evals/grading/bars.py`. Those of the small test stand in `evals/small/bars.md` and in `evals/small/small.py`. A change to one needs the other.
- A plugin's own `CLAUDE.md` is not loaded for people who install it, so their instructions belong in a skill.
