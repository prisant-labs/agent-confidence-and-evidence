# How to use the three skills

This guide is for everyday use. If you have not run a skill yet, begin with [your first check](getting-started.md). Every option and form is listed in [the reference](reference.md).

The commands below are shortened. In Claude Code, each one begins with `/agent-confidence-and-evidence:`, so `check` means `/agent-confidence-and-evidence:check`. In Codex, it begins with `$agent-confidence-and-evidence:`.

## Which skill do I need?

| Your question | Skill | What you get |
|---|---|---|
| "Can I rely on this text?" | `check` | A reply that lists the important claims, the worst first |
| "I must send this document on. How do my readers see what is solid?" | `annotate` | A copy with a mark beside each rated claim, and the evidence at the end |
| "This one claim worries me" | `investigate` | A closer look at one claim, with the evidence for it and against it |
| "How could we find out?" | `investigate --plan` | Steps that would settle the claim. Nothing is run |

If you are unsure, start with `check`. It is the quickest way to see where a text is weak, and it saves no file.

## `check`: before you rely on a text

```text
check                          the last answer in this conversation
check report.md                a file
check report.md --top 3        only the three claims that matter most
```

You can also ask in plain words, such as "how sure are you about that?". Claude may then start the skill by itself. If it does not, type the command. In a trial on 2027-01-02, two AI writers made up 60 requests. Each request opened a new session of Claude Code, with no other plugin. `check` started for 27 of the 30 requests that asked how far to trust something. It started for none of the 30 others. The three misses were short everyday claims, such as a tip from a neighbour. With many other skills installed, it may start less often.

**What to do with the answer:**

1. Read the claims marked LOOK HERE. A decision depends on them, and the evidence does not carry them yet.
2. Do what the line "Next" says, or ask someone to.
3. Look at "Not rated in this pass" at the end. Nobody checked those claims.
4. For any other claim that your decision depends on, open the source under "Checked" yourself.

**Good moments for it:** when a coding agent says that it is done, before you act on research, and before you repeat a number to someone else.

## `annotate`: before you send a document on

```text
annotate report.md
```

The skill writes `report.annotated.md` beside your file. Your own file stays as it is.

- **It needs Markdown.** For a Word file or a PDF, use `check`, or convert the document first.
- **It corrects nothing.** Wrong sentences stay in the copy, with a mark. Correct your document first, and then run the skill on it again. It writes `report.annotated-2.md`, because it never overwrites a copy. Do not give it a marked copy: it stops there.
- **Read the copy before you send it.** The entries at the end can repeat details from private sources that your document leaves out.
- **It makes a document much longer.** Every important claim gets an entry. Our memo grew from about 140 words to about 1,000. Use `--top 5` when readers need only the main claims.

## `investigate`: when one claim matters

```text
investigate "Most of our members want evening opening."
investigate 2                  claim 2 of the last check
investigate C2                 claim C2 of an annotated copy
```

The skill takes one claim at a time. It says what would settle the claim, and then searches for evidence on both sides. It only starts when you type its name. A claim that you give by its number is rated again, so its status can change.

**If you cannot settle the claim now,** ask for a plan:

```text
investigate "This change will end the complaints." --plan
investigate "This change will end the complaints." --plan --for agent
```

The first plan is for a person. The second is a brief that you can paste into a new session with another agent.

## A second opinion that is really separate

An agent that wrote a text is a weak judge of it. By default, the same agent writes and rates, and the answer says so.

Add `--fresh` when a decision depends on the text. The work then goes to a new agent that has not seen your conversation. It gets the text and the sources, but not the reasoning behind them. This takes longer and costs more. If no new agent can start, the same agent does the work and says that it was not independent. You can then run the skill in a new session.

## What leaves your computer

The plugin has no server, and it collects nothing. It is a set of instructions that your agent follows.

- **Your agent reads your files,** as it does for any other request. What it reads goes to the company that runs the model, under your own account and its terms.
- **The web is on by default** for all three skills. The rules forbid private names and figures in a search. They are instructions, and no lock, so use `--no-web` for a private text. A web page that your text names then counts as Source unavailable.
- **The agent may run commands** to check a claim, such as a search or a test. The skills tell it to ask before it runs anything that changes files, sends something or publishes something. Your permission settings are the real limit.
- **An annotated copy is a new file** with evidence in it. Read it before you share it.

## What it costs

A run uses your normal allowance. These are our five example runs, with the model `claude-opus-5-6`, on short texts and with the web off. The prices are what the same work would have cost at the prices for developers.

| Run | Time | Price |
|---|---|---|
| `check`, a memo of one page | 57 seconds | $0.26 |
| `annotate`, the same memo | 91 seconds | $0.46 |
| `investigate`, one claim | 27 seconds | $0.18 |
| `check`, a coding agent's report with three files | 45 seconds | $0.22 |
| `investigate --plan`, one claim | 23 seconds | $0.17 |

These sessions loaded nothing but this plugin. Runs differ: on 2027-01-02, the same request to `annotate` took 157 seconds and cost $0.72. The first run again, in a session with many other plugins and tools, cost $0.59 and took 58 seconds. A longer text, more sources, the web, `--fresh` and `--deep` also add to the cost. `--deep` looks for several independent sources. We have not measured by how much. We have not published the records behind these figures.

**A longer document costs more.** In a trial on 2027-01-02, `annotate` marked three invented documents of about 660 to 1,540 words, twice each. A run took two and a half to four and a half minutes, and its price was $0.70 to $0.97. Each copy had about two and a half to four times as many words as its document.

## When something goes wrong

| What you see | Why | What to do |
|---|---|---|
| Claude Code does not know the command | The plugin is not loaded in this session | Start Claude Code with `--plugin-dir` and the path of the repository |
| "I cannot open the rules page", or something like it | The plugin's folders were separated | Use a complete copy of the repository |
| Many claims are Source unavailable | The agent could not reach the files behind the text | Start in the folder that holds them, or name their paths |
| Check failed | A file was damaged, or a command broke | Repair the file, or ask for another way to check |
| Nearly everything is Medium or Low | The text says more than its sources do, or the sources are missing | Read the line "Gap". It names what is missing for each claim |
| Too many claims to read | `check` rates every claim that the conclusion depends on | Use `--top 3` |
| Two runs differ | An AI does not answer twice in the same way | Compare the reasons, and not only the statuses. Open the source yourself |
| The skill started when you did not want it | Claude thought that you were asking for a rating | Say so. Claude goes on with your request |

## Questions people ask

**Is a claim rated High true?** Not surely. High means strong evidence, but the claim is still a conclusion. Nobody has measured yet how often High is wrong.

**Why does it give no percentage?** A number such as 85% would look measured, and nothing here is measured. The rules forbid it.

**Does it find every mistake?** No. It rates the claims that it picks, from the sources that it can open. A claim that nobody rated is listed at the end.

**Does it rate every answer by itself?** No. You start a skill, or Claude does when you ask how sure it is or ask for confidence marks.

**Does it work for code?** Yes, for statements about code, such as "all tests pass". [The second example](examples/README.md#a-coding-agents-report) shows that. It is no code review.
