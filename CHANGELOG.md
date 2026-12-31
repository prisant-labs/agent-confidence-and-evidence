# Changelog

Changes that a user of this project would notice. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The project's first files.
- The new `check` skill rates how far to trust the key claims in an answer, a file or pasted text.
- The new `investigate` skill looks into one claim, or plans how to settle it.
- The new `annotate` skill writes a copy of a Markdown document with confidence marks and the evidence.
- The plugin loads in Claude Code and in Codex.
- A worked example shows [what each skill returns](docs/examples/README.md) for an invented memo, and [a guide](docs/examples/status-guide.md) explains the eight statuses on one page.
- Two new pages explain how the plugin will be tested: [one for everyone](docs/how-we-test.md), and [one for technical readers](docs/how-we-test-technical.md).
