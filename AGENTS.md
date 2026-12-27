# agent-confidence-and-evidence

This project is building a plugin for Claude Code and Codex that shows how confident you should be in each important claim an AI agent makes, and the evidence behind it.

## Where things are

- `_local/` is private to this computer. Git ignores it and most searches skip it, so start at `_local/README.md`, which says what each folder holds.
- A tracked file never cites a file inside `_local/`, because nobody else has that file. Naming the folder is fine.
- Decisions are in `docs/internal/decisions/`. Read them before you change how the project is built, and add a record when you make such a change.
- `CHANGELOG.md` lists what a user would notice. Add to its "Unreleased" section.

## Rules

- Write commit messages in the conventional form: `feat:`, `fix:`, `docs:`, `chore:`.
- Never commit a password, a key or an `.env` file.

## Gotchas

- Run `claude plugin validate .` before a commit.
- Never edit a generated manifest by hand.
- A skill's folder name matches the name in its `SKILL.md`.
- A plugin's own `CLAUDE.md` is not loaded for people who install it, so their instructions belong in a skill.
