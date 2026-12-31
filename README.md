# agent-confidence-and-evidence

This project is building a plugin for Claude Code and Codex that shows how confident you should be in each important claim an AI agent makes, and the evidence behind it.

This is an early version, and nothing has been released. The plugin loads in Claude Code and in Codex, and both read the same manifest. In Codex, each skill has run once, on a very small text on Windows. You start one there with a dollar sign, for example `$agent-confidence-and-evidence:check`.

## The skills

| Skill | What it does | How to start it in Claude Code |
|---|---|---|
| `check` | It rates the key claims in the last answer, a file or pasted text. It does not edit the text. | You type `/agent-confidence-and-evidence:check`. Claude may also start it when you ask "how sure are you about that?" |
| `investigate` | It takes one claim and looks into it. With `--plan`, it writes how the claim could be settled and does not run the plan. | You type `/agent-confidence-and-evidence:investigate` and then the claim. Claude does not start this skill on its own. |
| `annotate` | It writes a copy of a Markdown document with a mark beside each rated claim and the evidence at the end. It never edits the original. | You type `/agent-confidence-and-evidence:annotate` and then the file. Claude may also start it when you ask for confidence marks. For a text that stands only in the conversation, it saves only the marked copy, and it asks first if Claude started it. |

[A worked example](docs/examples/README.md) shows what each skill returns for a one-page memo. [The status guide](docs/examples/status-guide.md) explains the eight statuses on one page.

Keep the plugin's folders together. Every skill reads `references/confidence.md`, and `annotate` also reads parts of `check`. A skill that cannot find a page it needs says so and stops.

`check` and `annotate` can use the web. Add `--no-web` to keep them to your files and the conversation. `investigate` accepts the same option.

## How far to trust the levels

The levels are assigned by rule and have not been measured. Nobody knows yet how often a claim rated High turns out to be wrong. A first test is planned, and its rules are explained [in plain words](docs/how-we-test.md) and [for technical readers](docs/how-we-test-technical.md).

A rating comes from the evidence that the agent examined, not from how sure it felt. [The confidence rules](references/confidence.md) say how each status is picked. Read the reason beside a status, and check it yourself when a decision depends on the claim.

By default, the agent that wrote a text can also rate it. Add `--fresh` to hand the rating to a new agent that has not seen the conversation. If no such agent can start, the first agent rates the text itself and says so. You can then run the skill in a new session.

[CHANGELOG.md](CHANGELOG.md) says what changed and when.

## License

MIT. See [LICENSE](LICENSE).
