# Your first check, in about five minutes

You will run `check` on a short invented memo, read the answer, and then try it on a text of your own. You need no knowledge of code, but you do type two commands.

## What you need

- **Claude Code,** installed and signed in. We used version 2.1.358. An older one may work, but we have not tried it.
- **A copy of this repository on your computer.** The plugin is not in a marketplace yet, so Claude Code loads it from that copy.

```text
git clone https://github.com/prisant-labs/agent-confidence-and-evidence.git
```

The repository is private for now, so the command works only for people who have access.

## 1. Copy the example

Copy the folder `docs/examples/evening-opening` to a place outside the repository, such as your desktop. Our own replies lie inside the repository. In a separate copy, the skill has only the memo and its sources in front of it.

## 2. Start Claude Code in that copy

Open a terminal in the copied folder. Then type this, with the full path of the repository in place of `PATH`:

```text
claude --plugin-dir "PATH"
```

This loads the plugin for this one session. It installs nothing, and it changes no settings. Type the command again next time.

## 3. Ask for a check

Type this in Claude Code:

```text
/agent-confidence-and-evidence:check memo.md --no-web
```

Our run took about a minute. Claude Code may first ask whether it may run a command, for example to add up the numbers in a file. You can read the command before you agree. If you refuse, the skill has less to go on, and it should say so.

## 4. Read the answer

The first line counts the claims and says how many need a look. The claims follow, the worst first. One of ours looked like this:

> **LOOK HERE · Disproved · observed:** "The number of visitors grew every week."

- **LOOK HERE** means that a decision depends on this claim, and that the evidence does not carry it. Read these claims first.
- **Disproved** is the status. There are eight, and [the status guide](examples/status-guide.md) explains them on one page.
- **observed** says how it is known. Here the agent opened the file and looked at the numbers.
- The line **Checked** below it says what was opened, and **Next** says what to do.

Your answer will differ in its wording, and it may differ in some ratings. [The example page](examples/README.md) shows ours, and explains what to do with it.

## 5. Try it on your own text

Stay in a folder with your text and, if you can, with the files that it is based on. The skill can only judge what it can open.

| You want to check | Type |
|---|---|
| A file | `/agent-confidence-and-evidence:check report.md` |
| The last answer that Claude gave you | `/agent-confidence-and-evidence:check` |
| Only the three claims that matter most | `/agent-confidence-and-evidence:check report.md --top 3` |

Without `--no-web`, the skill may also search the web. [The guide](guide.md#what-leaves-your-computer) says what that means for private texts.

## What a good result looks like

You now know which few claims to open yourself before you rely on the text. That is all the plugin promises. It does not tell you that the rest is true, and nobody has measured yet how often its ratings are right.

**Next:** [the guide](guide.md) says which skill fits which job, and what to do when something goes wrong.
