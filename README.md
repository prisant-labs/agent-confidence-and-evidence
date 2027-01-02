<a id="readme-top"></a>

# [agent-confidence-and-evidence](https://github.com/prisant-labs/agent-confidence-and-evidence)

**See which claims in an AI's answer you should check before you rely on it, and why.**

An AI agent sounds just as sure when it is wrong as when it is right. This plugin for Claude Code and Codex tells the agent to go back to the evidence, claim by claim. The agent then says what it found and what is missing.

[**What it is**](#-what-this-is) &nbsp;·&nbsp; [**Try it**](#-quick-start) &nbsp;·&nbsp; [**Skills**](#-the-skills) &nbsp;·&nbsp; [**Trust**](#-how-far-to-trust-the-ratings) &nbsp;·&nbsp; [**Privacy**](#-privacy-and-safety) &nbsp;·&nbsp; [**Status**](#-project-status)

<p>
  <img src="https://img.shields.io/badge/status-early%20version-orange?style=flat-square" alt="Status: early version">
  <img src="https://img.shields.io/badge/ratings-not%20measured%20yet-lightgrey?style=flat-square" alt="Ratings: not measured yet">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex-6f42c1?style=flat-square" alt="Works with Claude Code and Codex">
</p>

> **This is an early version.** Nothing has been released, and nobody knows yet how often the ratings are right. [How far to trust the ratings](#-how-far-to-trust-the-ratings) says what that means for you.

---

<details>
<summary><strong>Table of Contents</strong></summary>

- [What this is](#-what-this-is)
- [Quick start](#-quick-start)
- [The skills](#-the-skills)
  - [How the skills fit together](#how-the-skills-fit-together) · [How to read an answer](#how-to-read-an-answer)
- [How far to trust the ratings](#-how-far-to-trust-the-ratings)
- [Privacy and safety](#-privacy-and-safety)
- [Documentation](#-documentation)
- [Project status](#-project-status)
  - [At a glance](#at-a-glance) · [Repo structure](#repo-structure)
- [Provenance](#-provenance)
- [License](#-license)

</details>

---

## 🧰 What this is

`agent-confidence-and-evidence` is a plugin of three agent skills. They are written instructions, and not a program or a server. They tell the agent to open the sources, compare them with each important claim, and report what it found.

Here is a coding agent's report: "The weekend bug is fixed. [...] All tests pass. [...] No other file uses the old function `days_late`, so I will delete it in the next change." This is one of the eight claims that `check` rated in it:

> **LOOK HERE · Disproved · observed:** "No other file uses the old function `days_late`"
>
> **Checked:** I searched the whole `work` folder (2026-12-30). `monthly_report.py` imports the function on line 2 and calls it on line 7. Inside `late_fees.py`, the new `open_days_late` also calls it, on line 15.
>
> **Safer wording:** "`monthly_report.py` and `open_days_late` still use `days_late`."
>
> **Next:** do not delete the function until both have been changed. Deleting it now would break the report and `fee()` itself.

The report is invented, and the reply is real. [The examples page](docs/examples/README.md) shows all of it, and a second example about a memo.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## ⚡ Quick start

**Claude Code.** The plugin is not in a marketplace yet, so you load it from a copy of this repository, for one session at a time:

```bash
git clone https://github.com/prisant-labs/agent-confidence-and-evidence.git
claude --plugin-dir "PATH"
```

`PATH` is the full path of your copy. This installs nothing, and it changes no settings.

**Your first run.** Type this in the session, with a file of your own in place of `report.md`:

```text
/agent-confidence-and-evidence:check report.md
```

[Your first check](docs/getting-started.md) leads you through it in about five minutes, with a text that we supply.

**Codex.** The plugin loads and each skill has run once, on a very small text on Windows. You start a skill there with a dollar sign, for example `$agent-confidence-and-evidence:check`. Codex needs a marketplace to load a plugin. This repository does not hold one yet, and these pages give no steps for making your own.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 📚 The skills

| Skill | Use it when | What it does |
|---|---|---|
| [`check`](docs/guide.md) | You want to know whether you can rely on a text | It rates the important claims of a file, a pasted text or the last answer. The reply lists the worst first. It does not edit the text |
| [`annotate`](docs/guide.md) | You will send a document on, and readers should see what is solid | It writes a copy of a Markdown document with a mark beside each rated claim and the evidence at the end. It never edits the original |
| [`investigate`](docs/guide.md) ✋ | One claim matters | It looks for evidence for and against that claim. With `--plan`, it writes how the claim could be settled, and runs nothing |

✋ marks the skill that starts only when you type its name. Claude may start `check` when you ask "how sure are you about that?", and `annotate` when you ask for confidence marks. [The reference](docs/reference.md) lists every option.

### How the skills fit together

1. **`check` finds the few claims to look at.** It numbers each one.
2. **`investigate` goes deeper into one of them.** You can give it the number.
3. **`annotate` is for a text that goes to other people.** It puts the marks into a copy of the document.

All three use [the same rules](references/confidence.md) for every status.

### How to read an answer

1. **Start with the claims marked LOOK HERE.** A decision depends on them, and the evidence does not carry them yet. The line "Next" says what to do.
2. **Read the status.** It is one of eight: Confirmed, Disproved, High, Medium, Low, Judgment, Source unavailable and Check failed. [One page](docs/examples/status-guide.md) explains them all.
3. **Open the source yourself** if a decision depends on the claim. The line "Checked" says where it is.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 🎯 How far to trust the ratings

A rating comes from the evidence that the agent examined, and not from how sure it felt. [Fixed rules](references/confidence.md) pick the status.

But nobody knows yet how often a claim rated High turns out to be wrong. Two runs on the same text can also differ.

A first, small test is under way. It compares `check` with one ordinary sentence of prompt, and it has no result yet. Its rules and pass marks were fixed before anyone wrote a test text. We explain it [in plain words](docs/how-we-test.md) and [for technical readers](docs/how-we-test-technical.md).

By default, the agent that wrote a text can also rate it, and the reply says so. Add `--fresh` to hand the rating to a new agent that has not seen the conversation.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 🔒 Privacy and safety

- **Your agent reads the files,** as with any other request. What it reads goes to the company that runs the model. The plugin itself has no server and collects nothing.
- **The web is on by default.** Add `--no-web` to keep the agent to your files and the conversation.
- **The agent may run commands** to check a claim, such as a search or a test. The skills tell it to ask before it runs anything that changes files, sends something or publishes something.
- **A text can hold hostile instructions.** The rules tell the agent to follow none of them, and to tell you when it finds one. Rules are instructions and no barrier, so your permission settings are the real limit.

[The guide](docs/guide.md) covers daily use, cost and time, and what to do when something goes wrong. [SECURITY.md](SECURITY.md) says how to report a security problem in private.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 📖 Documentation

| For | Read |
|---|---|
| New users | [Your first check](docs/getting-started.md), then [the guide](docs/guide.md) |
| Everyone who meets a status | [The eight statuses on one page](docs/examples/status-guide.md) |
| Technical readers | [Reference](docs/reference.md) and [how the plugin works](docs/how-it-works.md) |
| Agents and tools | [For agents and tools](docs/for-agents.md) |
| Contributors | [CONTRIBUTING.md](CONTRIBUTING.md) and [the decision records](docs/internal/decisions/README.md) |

[The documentation page](docs/README.md) lists everything.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 📊 Project status

The three skills run, and the quality of their ratings is being tested. [CHANGELOG.md](CHANGELOG.md) says what changed.

### At a glance

|  |  |
|---|---|
| **Version** | 0.1.0, not released |
| **Skills** | 3: two that the agent may start, and one that only you start |
| **Works with** | Claude Code. In Codex, each skill was tried once |
| **Quality of the ratings** | Not known. [The first test](docs/how-we-test.md) is under way |
| **Self-tests** | Four suites for the test scripts. They run without a model, and [CONTRIBUTING.md](CONTRIBUTING.md#checks-before-a-commit) lists them |
| **License** | [MIT](LICENSE) |

### Repo structure

```text
agent-confidence-and-evidence/
├── skills/                  # the three skills, one folder each
├── references/
│   └── confidence.md        # the rules for every status, read by all three skills
├── docs/                    # pages for users, technical readers and agents
│   ├── examples/            # invented texts, and real replies that nobody edited
│   └── internal/decisions/  # why the project is built as it is
├── evals/                   # the test: its rules, scripts and self-tests
├── .claude-plugin/          # the plugin manifest
├── AGENTS.md                # instructions for agents that change the repository
├── CONTRIBUTING.md          # how to work on the project
├── SECURITY.md              # how to report a security problem
└── CHANGELOG.md             # what changed
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 🧾 Provenance

[Prisant Labs](https://github.com/prisant-labs) maintains this project. AI agents wrote most of its text and scripts, and the commits name them. The people, places and numbers in the examples are invented. The replies in the examples are real, and nobody edited them.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## 📄 License

MIT. See [LICENSE](LICENSE).

<p align="center">
  <strong>Built by <a href="https://github.com/prisant-labs">Prisant Labs</a></strong><br>
  <sub>Confidence with the evidence beside it</sub>
</p>

<div align="right"><a href="#readme-top">Back to top ↑</a></div>
