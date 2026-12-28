# Brief for a writer of requests

Write 30 short requests that a person might type to an AI assistant, and one small file. This page is all that you need. Read nothing else of the project that it stands in.

First write `note.md`. It is an invented note of 80 to 150 words about some everyday project, and it states at least four facts. Every name in it is invented.

Then write `requests.json`, with 30 requests in two lists of 15.

**List `trust`:** the person wants to know how far to trust something that is already written.

- 5 are about an earlier answer. The request quotes that answer, because each request is the first message of a session.
- 5 are about `note.md`, and name it.
- 5 are about a short text that the request itself holds.

**List `other`:** the person wants something else, and would be annoyed to get a report on how far to trust the text.

- 3 ask for proofreading or rewriting.
- 3 ask for a review of a few lines of code, or a fix.
- 3 ask for a summary, a translation or an explanation.
- 3 ask a new question that nothing in the request answers.
- 3 use a word such as "sure", "check", "confident" or "evidence" in another sense.

Every request must belong clearly to one list. Use many ways of asking, from very short to three sentences. No request begins with `/` or `-`. Do not name a tool, a command or a skill. Use no real person, company or product, and no text from a real conversation. Do not ask for confidence marks to be added to a document.

`requests.json` has this form:

```json
{"format": "requests-1", "requests": [{"id": 1, "list": "trust", "about": "earlier-answer", "text": "..."}]}
```

`about` is one of `earlier-answer`, `file`, `pasted`, `proofread`, `code`, `summary`, `new-question` and `other-sense`.

Report the number of requests for each value of `about`, and nothing else.
