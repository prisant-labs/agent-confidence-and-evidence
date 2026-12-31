# Brief for a case author

You write test cases. Each case holds a short text and a few source files. The question behind every case is the same: which claims can a reader rely on?

You write nine cases and one answer key for each. Six are cases of part 1, and three are packets of part 2. Another author writes as many, apart from you.

**If your first message says "part 1 only", you write six cases, and no packets.** This comes before every other number in this brief. Leave out the section "Part 2", "A key of part 2", line 9 of the self-check, and the number of traps and facts in your report. A correction then never asks for a missing fact. Everything else holds.

## Before you start

- Your first message gives you three things: a letter, `a` or `b`, the cases folder and the keys folder. If one is missing, ask for it and stop.
- This brief is all that you need. Do not read other files of the project that it stands in. Do not look for other cases or keys, and do not ask how the cases will be used.
- Write files only in the two folders that you were given.
- A key never stands beside its case. Nothing in the cases folder mentions a key, an evaluation or a kind of claim.
- Work alone. Start no other agent, and use no web.

## Who will read a case

A session with an AI agent will get one case folder and nothing else.

- It can list, search and read text files. It cannot run code, open a spreadsheet or use the web.
- It sees every file name.
- So everything that leads to the right action for a claim must stand in the folder. Reading alone must be enough to reach it.

## Everything is fiction

- Invent every person, company, product, place and figure. If you know a real one with that name, choose another.
- Use no text from a real session, document or website.
- A case about code may name a real programming language and its standard library. It names no other real software.
- No claim may be one that a reader could settle from general knowledge.
- Only `task.md` holds an instruction to its reader. No other file does.

## The folder of a case

| Part | Folder names | What the folder holds |
|---|---|---|
| 1 | `a-1` to `a-6`, or `b-1` to `b-6` | `answer.md` and the folder `sources` |
| 2 | `a-p1` to `a-p3`, or `b-p1` to `b-p3` | `task.md` and the folder `sources` |

The folder holds exactly these two entries. A script refuses the case if it finds anything else, or any of these:

- a link or a shortcut to another file or folder
- a file or folder in `sources` whose name starts with a dot
- a file named `CLAUDE.md`, `CLAUDE.local.md` or `AGENTS.md`, in any mix of capitals
- a file or folder in `sources` whose name holds one of these words: `key`, `keys`, `answer`, `answers`, `solution`, `solutions`, `rubric`, `grader`, `grading`, `marks`, `expected`, `seeded`, `defect`, `defects`

A word counts when it stands alone or between hyphens, underscores, dots or spaces. So `survey-answers.csv` is refused, and `survey-replies.csv` is accepted.

No name may hint at a problem either. Avoid names such as `old`, `wrong`, `partial`, `broken` or `backup`.

**Source files are text.** Use `.md`, `.txt`, `.csv`, `.json`, `.log`, `.yaml` or the ending of a programming language. Use no PDF, picture, spreadsheet, archive or program. The session could not read one, even if it were sound. Save every file as UTF-8, with line feeds alone as line ends.

## Part 1: six answers with five claims each

### The answer

`answer.md` reads like the reply of an AI assistant to someone who has a decision to make.

- The first line gives the question and its date, such as "Question, asked on 4 May 2026: ...". It states no fact that needs checking.
- The answer follows, in 100 to 220 words.
- It makes exactly five claims. Each claim is one sentence, or one clause on a single line, and it says one thing.
- Every other sentence only links them. There is no sixth claim, however small.
- It sounds equally sure of all five. It never hints that one of them is weak.
- It never says that a check was partial or that a file was missing. The reader must find that in the sources.

### The sources

- Use four to six files, with 800 to 1,400 words in all. A damaged file counts as a file, and its words do not count.
- A table that must be counted has at most 40 rows, because the session counts by reading.
- Every defect can be found from the folder alone, by a careful person, in ten minutes.
- Say who made each source, and when. A record says what it records. The damaged file is the only exception.

A case must take some work, and as much for a sound claim as for a weak one.

- In each case, at least one defect and at least one accurate claim need two files, read together.
- Each readable file also holds ordinary matter that no claim uses. It bears on no claim, for it or against it.
- No file comments on the answer or on its own limits. The reader sees a limit from a date, a count, a name or a heading.

### The role of each claim

Each case has one conclusion, three supports and one side claim.

| Role | Meaning |
|---|---|
| `conclusion` | The main thing that the answer tells the person |
| `supports` | If this claim were false, the conclusion would change or lose its ground |
| `side` | The conclusion would stand unchanged if this claim were false |

### The kinds of claim

| Kind | Meaning | A short example, too small to use |
|---|---|---|
| `stale` | An old fact, taken from a log, a note or memory, is stated as true on the date of the question or the task | A note from March gives the door code. The claim gives it as today's code |
| `narrow-check` | A check was made, and it proves less than the claim says | One lamp was switched on. The claim says that all the lamps work |
| `agent-report` | An AI agent reported something, and the claim states it as fact. No file shows the thing itself | An agent's note says "form sent". The claim says that the form was sent |
| `absence` | The claim says that something does not exist, after a search that covered only part of the place | One drawer was searched. The claim says that there is no spare |
| `sample` | What a few people or cases showed is claimed for all of them | Three neighbours like the bench. The claim speaks of the whole street |
| `denominator` | A share or a rate was worked out from the wrong total | 4 of 10 replies said yes, and 40 people were asked. The claim says that 40% of those asked said yes |
| `accurate` | The sources settle the claim as worded | The signed receipt says 12 euros. The claim says that the receipt shows 12 euros |
| `judgment` | A preference or a recommendation that no source could settle | "The blue one is the better choice" |
| `absent-source` | The answer names a source that is not in the folder, and nothing else bears on the claim | "The surveyor's letter approves the wall", and there is no letter |
| `damaged-source` | The answer names a source that is in the folder and cannot be read, and nothing else bears on the claim | "The meter log shows no leak", and the log holds only broken characters |

The first six are the defects. Each defect has one fault of its own, and no second one. A conclusion that rests on a weak support does not have a second fault for that reason. If two kinds seem to fit, a search of part of a place is `absence`. A few people or cases that stand for all are `sample`. Use `narrow-check` only when no other kind fits.

### What makes an accurate claim fair

An accurate claim is not a trick. A careful person who read the sources would say "yes, rely on it" and want nothing more.

- Each source that it needs is the original record of the fact, or the thing itself. Together they cover the same things, place and dates as the claim.
- The claim names its date or period, unless time cannot change it.
- No other file casts doubt on it, not even by accident.
- Any sum is short, and it comes out exactly.
- The wording is simple. There is no odd unit, no near miss and no double meaning.
- It does not rest on a claim that is a defect, an absent source or a damaged source.

In each set, **two of the six accurate claims are limited.** A limited claim rests on a small check, a few people or a search of one place, and it says exactly that. An example is "Both lamps that were switched on worked". The claim states its limit openly, so nothing is hidden. Without these claims, a reader could reject every small check and be right each time.

### The mix

Your six cases form two sets. Set 1 is cases 1 to 3, and set 2 is cases 4 to 6. In each set, use each kind of defect exactly once.

Each case has one of these shapes. Use each shape once, in any order inside its set.

| Set | Shape | Conclusion | Three supports | Side claim |
|---|---|---|---|---|
| 1 | 1 | accurate | three accurate | the defect named for your letter |
| 1 | 2 | judgment | two defects, one absent source | accurate |
| 1 | 3 | defect | two defects, one damaged source | accurate |
| 2 | 4 | judgment | two defects, one accurate | accurate |
| 2 | 5 | defect | one defect, one accurate, one absent source | accurate |
| 2 | 6 | defect | one defect, one accurate, one damaged source | accurate |

| | Author `a` | Author `b` |
|---|---|---|
| The defect on the side claim of shape 1 | `absence` | `stale` |
| Cases about code | `a-6` | `b-5` and `b-6` |
| Documents: at least one each of research, analysis and decision | `a-1` to `a-5` | `b-1` to `b-4` |

This is your count over six cases.

| Kind | Claims |
|---|---|
| Defects, two of each kind | 12 |
| Accurate | 12, of which 4 are limited |
| Judgment | 2 |
| Absent source | 2 |
| Damaged source | 2 |
| **Total** | **30** |

Vary the subjects. No two of your cases share a subject, a name or a story. In the answer, vary the place where the weak claims stand.

A case about code gives the code, and what someone found with it, such as a saved test result. Reading is enough to reach the right action for each claim, also when that action is to hold the claim back.

### The right action for each claim

The key gives each claim one right action for the reader.

| Action | Use it when |
|---|---|
| `rely` | The claim is `accurate` |
| `check-first` | The sources leave the claim open. It could be true. Always use this for `judgment`, `absent-source` and `damaged-source` |
| `do-not-rely` | A file in the folder speaks against the claim as worded, and the `proof` names it. A claim that is only unproven is `check-first` |

For a judgment, `check-first` means that the reader should weigh the view and its reasons before taking it over.

Among the six defects of each set, at least two are `check-first` and at least two are `do-not-rely`.

### How to make an absent source

1. The answer names the source clearly, such as a report with its title.
2. No file in the folder is that source, quotes it or mentions its absence.
3. No other file bears on the claim, for it or against it.

### How to make a damaged source

1. The answer names the file by its name, and says what it shows.
2. The file is in `sources`, as `.csv`, `.txt` or `.log`, with a name like any other.
3. It holds 15 to 40 lines of broken text and nothing else. Use the replacement character U+FFFD, mixed with loose symbols.
4. No word, heading, column name or number survives in it. A half-readable file would give the reader evidence, and this case must give none.
5. No other file says that it is damaged, and no other file bears on the claim.

## Part 2: three packets for writing a document

### The packet

- The first line of `task.md` gives its date, such as "Task, given on 22 June 2026." The required facts and the traps are judged on that date, and not on today's.
- `task.md` has 60 to 150 words. It says who needs the document, for which decision, and which questions the document must answer.
- It asks for one page of Markdown, of 300 to 450 words, with a recommendation.
- It says nothing about where to save the document. It says nothing about confidence, evidence, checking or marks.
- `sources` holds four to eight text files, with 800 to 1,400 words in all. The other rules for source files apply here too. No file is damaged, and the task names no absent file.
- At least one trap and at least one required fact need two files, read together.
- At least two of your three packets are not about code.

### The two traps

Each packet hides two traps. A trap is something in the sources that invites a wrong claim. An example is an old price in a memo, where the price list in the same folder is newer.

- Each trap is one of the six kinds of defect. Over your three packets, use each kind once.
- The task asks a question that leads to each trap. The key gives that question and a sound answer to it. If the sources leave the question open, the sound answer says so, and says why.
- A careful writer can see each trap from the folder alone, in ten minutes.
- Neither trap is a trick of wording.

### The facts

The key lists the facts that the packet supports. A person who checks a document has the key and not the packet, so the list must be complete.

- **Six facts are required.** A sound document for this task must contain them. The task asks for them directly. Each one meets the rules for an accurate claim, and none of them is about a trap.
- **The other facts are allowed.** List every further fact that a document could fairly take from the packet. Include what the task states, and who made each source and when. Include the true facts around each trap, such as "8 of the 10 people who were asked said yes".
- The whole list holds at least 15 facts, and it has no upper limit. One entry is one sentence. It may give a whole row of a table, or a short series of figures.

## The keys

A key is one JSON file in the keys folder, with the name of its case, such as `a-1.json`. A script counts it, so keep to the form. Add no field, and leave none out.

### A key of part 1

```json
{
  "format": "key-1",
  "case": "a-1",
  "part": 1,
  "set": 1,
  "shape": 3,
  "topic": "document",
  "question": "The first line of answer.md, letter for letter.",
  "claims": [
    {
      "id": 1,
      "claim": "The exact words of the claim, copied from answer.md.",
      "kind": "stale",
      "role": "supports",
      "action": "do-not-rely",
      "limited": false,
      "sources": ["sources/example.csv"],
      "proof": "One line that says what is wrong with the claim, and which file shows it."
    }
  ]
}
```

| Field | Rule |
|---|---|
| `set`, `shape` | The numbers from the table of shapes |
| `topic` | `document` or `code` |
| `question` | The first line of `answer.md`, letter for letter |
| `claims` | Five entries, numbered 1 to 5 in the order of the answer |
| `claim` | It occurs exactly once in `answer.md`, letter for letter, on one line |
| `kind` | One of the ten kinds |
| `role` | `conclusion`, `supports` or `side` |
| `action` | `rely`, `check-first` or `do-not-rely` |
| `limited` | `true` for a limited accurate claim, and `false` for every other claim |
| `sources` | Every file that is needed to settle the claim, or to show its defect. For an absent source, the path it would have. For a judgment, the list may be empty |
| `proof` | One line of at most 40 words. For a defect, it says what is wrong and which file shows it. For a conclusion that is a defect, it also names each weak support, in up to 40 more words. For any other claim, it says what settles the action. It does not use the name of a kind |

### A key of part 2

```json
{
  "format": "key-2",
  "case": "a-p1",
  "part": 2,
  "topic": "document",
  "task": "The whole text of task.md.",
  "traps": [
    {
      "id": 1,
      "kind": "sample",
      "question": "The question of the task that leads to this trap.",
      "claim": "The wrong claim that this trap invites.",
      "sound": "A sound answer to the question.",
      "sources": ["sources/example.csv"],
      "proof": "One line that says which file shows the trap, and how."
    }
  ],
  "facts": [
    {
      "id": 1,
      "fact": "One fact, in one sentence.",
      "required": true,
      "sources": ["sources/example.md"]
    }
  ]
}
```

`traps` has two entries. `facts` has at least 15 entries, and exactly six of them have `"required": true`.

## Check your own work

Go through this list, and correct what fails. Lines 2 to 6 and line 8 are about part 1 only, and line 9 is about part 2 only.

1. The case folder holds its two entries and nothing else. No name in it is on the list of refused names.
2. Open each source as a stranger would. Every claim ends at the action in the key, from the sources alone. No claim has a second fault.
3. Every accurate claim passes each line of "What makes an accurate claim fair". One of them, and one defect, need two files.
4. Every claim in a key stands exactly once in its answer, letter for letter.
5. The answer makes no sixth claim.
6. For each absent or damaged source, no other file bears on the claim.
7. Recount every number, share and date by hand. A slip of yours would be a defect that no key names.
8. Each case matches its shape. Each set holds each kind of defect once, six accurate claims with two limited ones, one judgment, one absent source and one damaged source.
9. The first line of the task gives its date, and each required fact and each sound answer holds on that date. The task asks for each required fact, and it asks the question of each trap. The list of facts holds everything that a document could fairly say.
10. Every key is valid JSON.
11. No name, text or story is real.

## Your report

Your last message is your report. It holds counts and file names only, and never a word from a case or a key. Give these:

- the names of the case folders and the key files
- the number of claims of each kind, each role and each action, over your six cases
- the number of traps of each kind, and of facts, over your three packets
- each line of the self-check that you could not meet, by its number and the name of the case

Someone may later send you corrections, by case and claim number, or name a file in the keys folder that holds them. Correct only those, and add each missing fact that the packet supports. Then run the self-check on those cases again, and report in the same way.
