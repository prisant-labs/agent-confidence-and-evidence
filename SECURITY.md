# Security

## Report a problem in private

Please do not open a public issue for a security problem. Use GitHub's private form instead: open the **Security** tab of this repository, and choose **Report a vulnerability**. Only the maintainer sees the report.

Say what you did, what happened and what you expected. Name the host (Claude Code or Codex), its version and the model. Use an invented text, and never send a real key or private document.

One person maintains this project in spare time, so we promise no time for an answer.

## What counts

- A text or a source makes a skill follow an instruction that stands inside it.
- A skill changes, sends or publishes something that you did not ask for, without asking first.
- A skill puts private names, figures or text into a web search or an outside service. Or it uses the web although `--no-web` was given.
- A test script in `evals/` writes outside its folders, or runs something that it should not.

A rating that is wrong is no security problem. Open a normal issue for it.

## What the plugin cannot prevent

The plugin consists of written instructions. They tell the agent to treat every text as data, and to ask before it changes something. An instruction is no barrier, and a model can still be misled.

- **Your host's permissions are the real limit.** Read a command before you allow it.
- **Be careful with texts from strangers.** Check them in a folder that holds no secrets.
- **Add `--no-web`** for private material.

[How the plugin works](docs/how-it-works.md) says more about these limits.

## Versions

Nothing has been released yet. Only the newest state of `main` gets corrections.
