# agent-confidence-and-evidence

**See which claims in an AI's answer you should check before you rely on it, and why.**

An AI agent sounds just as sure when it is wrong as when it is right. This plugin for Claude Code and Codex tells the agent to go back to the evidence, claim by claim. The agent then says what it found and what is missing.

Here is a coding agent's report: "The weekend bug is fixed. [...] All tests pass. [...] No other file uses the old function `days_late`, so I will delete it in the next change." This is one of the eight claims that `check` rated in it:

> **LOOK HERE · Disproved · observed:** "No other file uses the old function `days_late`"
>
> **Checked:** I searched the whole `work` folder (2026-12-30). `monthly_report.py` imports the function on line 2 and calls it on line 7. Inside `late_fees.py`, the new `open_days_late` also calls it, on line 15.
>
> **Safer wording:** "`monthly_report.py` and `open_days_late` still use `days_late`."
>
> **Next:** do not delete the function until both have been changed. Deleting it now would break the report and `fee()` itself.

The report is invented, and the reply is real. [The examples page](docs/examples/README.md) shows all of it, and a second example about a memo.

> **This is an early version.** Nothing has been released, and nobody has measured yet how often the ratings are right. [How far to trust the ratings](#how-far-to-trust-the-ratings) says what that means for you.

## Try it

You need Claude Code and a copy of this repository. The plugin is not in a marketplace yet, so you load it for one session at a time:

```text
claude --plugin-dir "PATH"
```

`PATH` is the full path of your copy. Then type a command, for example:

```text
/agent-confidence-and-evidence:check report.md
```

[Your first check](docs/getting-started.md) leads you through it in about five minutes, with a text that we supply.

**In Codex,** the plugin loads and each skill has run once, on a very small text on Windows. You start a skill there with a dollar sign, for example `$agent-confidence-and-evidence:check`. Codex needs a marketplace to load a plugin, and this repository does not hold one yet.

## The three skills

| Skill | Use it when | What it does |
|---|---|---|
| `check` | You want to know whether you can rely on a text | It rates the important claims of a file, a pasted text or the last answer. The reply lists the worst first. It does not edit the text |
| `annotate` | You will send a document on, and readers should see what is solid | It writes a copy of a Markdown document with a mark beside each rated claim and the evidence at the end. It never edits the original |
| `investigate` | One claim matters | It looks for evidence for and against that claim. With `--plan`, it writes how the claim could be settled, and runs nothing |

Claude may start `check` when you ask "how sure are you about that?", and `annotate` when you ask for confidence marks. `investigate` starts only when you type its name.

## How to read an answer

1. **Start with the claims marked LOOK HERE.** A decision depends on them, and the evidence does not carry them yet. The line "Next" says what to do.
2. **Read the status.** It is one of eight: Confirmed, Disproved, High, Medium, Low, Judgment, Source unavailable and Check failed. [One page](docs/examples/status-guide.md) explains them all.
3. **Open the source yourself** if a decision depends on the claim. The line "Checked" says where it is.

## Before you use it on private texts

- **Your agent reads the files,** as with any other request. What it reads goes to the company that runs the model. The plugin itself has no server and collects nothing.
- **The web is on by default.** Add `--no-web` to keep the agent to your files and the conversation.
- **The agent may run commands** to check a claim, such as a search or a test. The skills tell it to ask before it runs anything that changes files. Your permission settings are the real limit.

[The guide](docs/guide.md) covers daily use, cost and time, and what to do when something goes wrong.

## How far to trust the ratings

A rating comes from the evidence that the agent examined, and not from how sure it felt. [Fixed rules](references/confidence.md) pick the status.

But the ratings have not been measured. Nobody knows yet how often a claim rated High turns out to be wrong. Two runs on the same text can also differ. A first test has fixed rules and has not run. We explain it [in plain words](docs/how-we-test.md) and [for technical readers](docs/how-we-test-technical.md).

By default, the agent that wrote a text can also rate it, and the reply says so. Add `--fresh` to hand the rating to a new agent that has not seen the conversation.

## Documentation

| For | Read |
|---|---|
| New users | [Your first check](docs/getting-started.md), then [the guide](docs/guide.md) |
| Everyone who meets a status | [The eight statuses on one page](docs/examples/status-guide.md) |
| Technical readers | [Reference](docs/reference.md) and [how the plugin works](docs/how-it-works.md) |
| Agents and tools | [For agents and tools](docs/for-agents.md) |
| Contributors | [CONTRIBUTING.md](CONTRIBUTING.md) and [the decision records](docs/internal/decisions/README.md) |

[The documentation page](docs/README.md) lists everything, and [CHANGELOG.md](CHANGELOG.md) says what changed.

## License

MIT. See [LICENSE](LICENSE).
