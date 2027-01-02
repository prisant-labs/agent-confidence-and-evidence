# Changelog

Changes that a user of this project would notice. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The project's first files.
- The new `check` skill rates how far to trust the key claims in an answer, a file or pasted text.
- The new `investigate` skill looks into one claim, or plans how to settle it.
- The new `annotate` skill writes a copy of a Markdown document with confidence marks and the evidence.
- `annotate` keeps text from a hidden comment out of the visible copy. It also has clearer rules for code inside a list, two claims in one sentence, quoted statements, and a page that only shows a mark as an example.
- With `--fresh`, `annotate` and `investigate` tell the new agent to open no annotated copy, because an earlier rating stands there.
- `investigate` tells the agent how to keep a brief for another agent in one block, so that you can copy all of it.
- `check` and `investigate` tell the agent to ask before it runs anything that changes files, sends something or publishes something.
- The plugin loads in Claude Code and in Codex.
- A new page says [how to report a security problem](SECURITY.md) in private.
- Two worked examples show [what the skills return](docs/examples/README.md): all three for an invented memo, and two for a coding agent's report. Also, [a guide](docs/examples/status-guide.md) explains the eight statuses on one page.
- New pages lead you through [your first check](docs/getting-started.md) and [daily use](docs/guide.md). Others hold [the reference](docs/reference.md), [the design](docs/how-it-works.md) and [advice for agents and tools](docs/for-agents.md).
- Two new pages explain how the plugin is tested: [one for everyone](docs/how-we-test.md), and [one for technical readers](docs/how-we-test-technical.md).
