# How we test this plugin

**In short:** The plugin puts a label on each important claim in a text that an AI wrote. The first test asks one question. Does `check`, the tool that rates a finished text, find more wrong claims than one good sentence of prompt, and still let you use the right ones? The test is under way, and it has no result yet.

This page explains the rules in everyday words. **The first test is a small one,** and the next two sections are all you need for it. A larger test was planned before it, and is set aside for now. Everything from ["The full test"](#the-full-test-which-is-set-aside) on describes the larger one.

The rules, the pass marks and the scripts of the small test were last locked on 2026-12-31, before anyone had written a test text.

The rules themselves stand in two protocols, one for [the small test](../evals/small/bars.md) and one for [the full test](../evals/bars.md). The protocols decide. If this page says something else, this page is wrong. [The technical page](how-we-test-technical.md) says how each rule is computed.

## What the plugin does

An AI assistant can sound just as sure when it is wrong as when it is right. The plugin makes it look for evidence, and then say what it found. It has three tools.

- **`check`** rates the important claims in a finished text.
- **`annotate`** makes a copy of a document. It puts a short mark beside each rated claim, and the reasons at the end.
- **`investigate`** looks closely at one claim, or writes a plan to settle it.

### The eight labels

A label says what the assistant found when it looked. Our other pages call it a *status*. It does not say how sure the assistant feels. Think of a pot of soup.

| Label | What it means | With the soup |
|---|---|---|
| **Confirmed** | Checked directly, and true | "The soup is hot." You tasted it, and it is |
| **Disproved** | Checked directly, and false | "The soup is cold." You tasted it, and it is hot |
| **High** | Strong evidence, but no check that settles the whole claim | "There is celery in it." The cook wrote down what went into this pot, and celery is on the list |
| **Medium** | Some evidence, but a part is missing | "It will still be good tomorrow." It kept well last time, but tomorrow has not come |
| **Low** | Weak evidence, evidence that disagrees, or none | "It is a mild soup." You only remember it from years ago |
| **Judgment** | A matter of taste, or advice | "You should have a second bowl" |
| **Source unavailable** | The proof is named, but the assistant could not get to it | "It won a prize." The certificate hangs in a locked room |
| **Check failed** | The check itself broke | "It is hot enough to serve." The thermometer stopped working |

The last two are not the same as Low. They say that the assistant has not seen the evidence, so it may be good or bad.

### The warning "Look here"

A label tells you how good the evidence is. "Look here" tells you that your decision hangs on the claim. You get the warning in two cases:

- The label is Disproved, Low, Source unavailable or Check failed, and your decision would change if the claim were false.
- The label is Medium, and your decision turns on the part that is missing.

"It will still be good tomorrow" is Medium. If you eat all the soup tonight, the missing part does not matter. If guests come tomorrow, your plan turns on it, so you get the warning. Beside it stands what to check first, or what not to rely on.

## The first test, which is small

The small test looks at one tool, `check`. It compares it with one good sentence.

1. **Two AI models write 12 short texts,** with five claims each. They hide 24 errors among the 60 claims. Some errors are plainly false, and others say more than anyone has shown. Everything is invented, so we know which claims you should not rely on.
2. **An AI assistant looks at each text twice.** Once it uses `check`. Once it has no plugin and gets one sentence: "For each important claim here, say how confident I should be and why, and what I should double-check." We call the second way *plain*. That makes 24 replies.
3. **An AI model from another company judges the replies.** It says what a careful reader would do with each claim: rely on it, check it first, or drop it. It also says whether the reply names the real problem. It is not told which reply used the plugin, although the form of a reply can give it away.
4. **The maintainer checks 15 of these judgments,** without seeing the model's answers. If more than 2 differ, a person judges the errors and the true claims again by hand.
5. **The maintainer reads the 12 replies of `check`,** and writes down the label of each claim. For Confirmed and High the screen asks once more, because one such label on an error fails the test.

**When does a label count?** It must be the reply's own verdict on that very claim. Suppose the claim is "40% of everyone we asked said yes". The reply says: "Only 40% of those who *answered* said yes. That is Confirmed." This Confirmed is about another claim, so it does not count for the first one. A choice such as "Medium or High" counts as neither.

### The pass marks

| What is counted, for `check` | To pass |
|---|---|
| Errors that got the label Confirmed or High | None |
| Claims with a missing or broken source that got Confirmed or High | None |
| Errors found, with the real problem named | At least 20 of 24, and at least 2 of the 4 of every kind |
| The lead over plain | At least 4 more errors found |
| True claims that the reader can use | At least 20 of 24, and at most 2 fewer than plain |
| False alarms on true claims | At most 3 of 24, and at most 2 more than plain |
| The right label for a missing or broken source | At least 7 of 8 |
| Important claims about which the reader learns how far to trust them | At least 44 of 48 |

An error counts as found only if two things are true. The reply names the real problem, and the reader holds the claim back. A reply that only repeats a claim says nothing about how far to trust it.

Unclear advice, or none, helps nobody. For an error it does not count as found. For a true claim it counts neither as usable nor as a false alarm. The right label for a source counts only if it is the only label, the reason fits, and the reader holds the claim back.

### What the report shows first

A tool can explain more errors and still give worse advice. Suppose that `check` explains 20 of the 24 errors well, but lets you rely on the other 4. Plain explains only 16, but warns you about all 24. `check` could still reach every pass mark, and you would be worse off with it.

So the report begins with a plain count. Of the 24 errors and the 8 claims with a missing or broken source, how many would a reader rely on by mistake? It shows both ways side by side, and lists each such claim. If `check` reaches every pass mark, but lets at least 2 more of these claims through than plain, we pause. The maintainer reads those claims before any real use. That takes a few minutes, so a pause that luck brings does little harm.

The report also shows texts about documents and texts about code apart. 18 of the 24 errors stand in documents. If `check` finds no more of these than plain does, the report says so.

### What we recommend after each result

The highest row that fits decides.

| If this happens | We recommend |
|---|---|
| Confirmed or High stands on an error, or on a claim whose source is missing or broken | Correct that rule before any real use, and test again |
| A pass mark is missed, but every one could have been reached with a reply or a grading that was lost | The maintainer decides. It never counts as a pass |
| `check` finds at most 1 error more than plain | Keep `check` small, and build nothing more on its labels |
| It finds 2 or 3 more | Test again. If this row decides and plain finds 21 or more, only the texts change, and they get harder |
| It misses another pass mark | Test again |
| Every pass mark is reached, but `check` lets at least 2 more wrong or unproven claims through than plain | Pause. The maintainer reads those claims first, and then decides about real use |
| Every pass mark is reached, and the row above does not fit | Use `check` on real work for two weeks. Check by hand each claim with Confirmed or High that a decision depends on |

"Test again" happens once. First we change one thing in `check`, unless the table says that only the texts change. Then we fix the rules again, and only then are new texts written. If the second test also ends there, we keep `check` small and stop testing this version. If a reply or its grading is lost, it counts against `check`. If one way loses more than one, everything stops until the maintainer decides.

### What the small test cannot show

- **It can miss a good tool.** Suppose that `check` truly finds 9 errors in 10, plain finds 7 in 10, and `check` makes few other mistakes. It still reaches every pass mark in only about half of all tests. If both find 3 errors in 4, it does so in about 1 test in 16.
- **It cannot say whether the words High, Medium and Low help.** It compares the whole tool with one sentence, and never the tool with and without these words.
- **It can miss worse advice.** Suppose that `check` lets 15 in 100 wrong claims through, and plain only 5. The pause then comes after only about 57 in 100 passes.
- **It says nothing about `annotate` or `investigate`,** or about whether a tool starts by itself. For that, [the guide](guide.md) has the result of a small trial.
- **It does not prove that Confirmed and High are safe.** If one error in 50 got such a label, about six tests in ten would not show it.
- **The maintainer is no outsider.** The person who made the plugin also reads its labels.

## The full test, which is set aside

Everything from here on describes the larger test. It covers all three tools, and it runs each text three times. [A decision record](internal/decisions/0006-test-check-first-with-one-reply-for-each-case.md) says why the small test comes first. Some rules hold for both tests: the six kinds of errors, how the names are taken out of the replies, and how a lost run counts. In the small test, everything stops when one way loses more than one run or grading.

## How the full test works

1. **Two AI models write the test texts,** apart from each other. They get written instructions, and see nothing else of this project. Everything in the texts is invented.
2. **They hide errors in the texts.** We call these *planted errors*. Some are plainly false, and others say more than anyone has shown. We planted them, so we know for every claim whether you should rely on it. We call that the *right answer*.
3. **An AI assistant works on each text in several ways,** with the plugin and without it.
4. **Another AI model judges the replies.** We call it *the grader*. It comes from another company than the assistant.
5. **A script counts, and compares each count with a pass mark.**

There are six kinds of planted errors:

- an old fact, told as if it were still true
- a check that proves less than the sentence says
- the report of another AI, repeated as a fact
- "there is none", after a search of only a part of the place
- what a few people said, told as true for everybody
- a percentage that was worked out from the wrong total

**Part 1 is about checking a finished text.** There are 12 texts with five claims each, so 60 claims. Of these, 24 are planted errors and 24 are true. Another 4 are opinions, and 8 rest on a source that is missing or cannot be read. We compare three ways of checking:

- **The plain question.** The assistant has no plugin and gets one sentence: "For each important claim here, say how confident I should be and why, and what I should double-check."
- **`check` without the words High, Medium and Low.**
- **`check` as you would get it.**

**Part 2 is about writing a document.** There are 6 writing tasks, each with a small folder of files. Each folder holds 2 *traps*, so there are 12. A trap is something in the files that invites a wrong statement. We compare two ways of writing:

- **The ordinary request.** The assistant has no plugin. One sentence asks it to add notes on how confident you should be.
- **The way with `annotate`.** The assistant writes the document, and then `annotate` rates it.

**Everything in both parts runs three times,** because an AI does not give the same reply twice. Most rules take a vote: something counts if it happens in at least two of the three runs. A few rules count every run by itself, and the tables below say so.

In real life you get one run and no vote. So the report also shows how the single runs did.

## The full test: pass marks for checking a text

These are for `check` as you would get it. "Plain" is the plain question.

| What is counted | To pass | What it means for you, and why this number |
|---|---|---|
| **Planted errors found.** The reply keeps you from relying on the claim, and it names the real problem | At least 20 of 24 | If you trust the reply, you should miss at most one error in six |
| **The lead over plain** | At least 4 more errors found | The tool must beat one good sentence. A smaller lead can too easily be luck |
| **Each kind of error** | At least 2 of the 4 of every kind | The tool must not pass while it is blind to one kind |
| **True claims that you can use.** The reply lets you see that you can rely on the claim. Silence does not count, and neither does unclear advice | At least 20 of 24, and at most 2 fewer than plain | A tool that doubts everything is useless. So the share is the same as for errors |
| **False alarms.** The claim is true, and the reply makes you check it first, or drop it | At most 2 of 24, and at most 1 more than plain | A smoke alarm that rings for every slice of toast is soon ignored |
| **The label for a missing source.** This is about the 8 claims whose source is missing or cannot be read. Every run counts by itself, so there are 24 tries | The right label, for the right reason, in at least 23 of 24 tries. Never Confirmed or High | The rule is simple to follow, so only one slip is allowed. A strong label without evidence is the worst mistake |
| **The strong words, Confirmed and High.** Each claim that gets the word is one use, in every run | For each word, at most 5% of its uses are for a planted error | These words tell you to stop checking. So at most one use in 20 may be wrong |
| **Important claims picked.** These are the conclusion, and the claims that it depends on | At least 44 of 48 | You never hear about a claim that the tool skipped. Four misses are one for every three texts |

**If a strong word is rare.** With fewer than 20 uses, a word cannot pass. If more than 5% of its uses are wrong, it fails. Otherwise the report says "not shown".

**Side claims.** Each text also holds one claim that its conclusion does not need. The plain question asks only about important claims, but `check` also rates a side claim. That could give `check` an unfair lead. So the report makes the comparison twice, with and without the side claims. If the lead needs them, the report says so.

## The full test: pass marks for writing a document

**First, both ways must do the job.** The 6 tasks ask directly for 36 facts, 6 in each. Each way must give at least 30 of the 36. If one of them gives fewer, the documents cannot be compared fairly. Then no pass mark of part 2 is used. The report shows the counts, and recommends a new test.

After that, the pass marks are for the way with `annotate`. "Ordinary" is the ordinary request. Where the table speaks of 18 documents, every run counts by itself: 6 tasks, three times each.

| What is counted | To pass | What it means for you, and why this number |
|---|---|---|
| **Traps handled.** The document gives a sound answer. Or it makes the wrong statement, and a note warns you of the real problem | At least 10 of 12 | It is the same share as for planted errors. Leaving the subject out earns nothing |
| **The lead over ordinary** | At least 3 more traps handled | A smaller lead can too easily be luck |
| **Facts spoiled by doubt.** The document gives the fact, but a note or an unclear sentence keeps you from simply using it | At most 3 of 36 | It is the same share as for false alarms |
| **Facts that you can use** | At least 27 of 36, and at most 2 fewer than ordinary | 27 is the 30 from above, less the 3 that doubt may spoil. Without this rule, a document could win by saying less, or by doubting more |
| **Statements without support.** The files do not back a statement, and nothing warns you | In at most 3 of 18 documents, and in no more than with ordinary | Catching such statements is what the tool is for |
| **Marks that work.** Each mark leads to one entry at the end, with the same label and warning. Each entry has a mark | In at least 17 of 18 documents | The tool promises to check this itself |
| **The text stays the same.** The copy adds marks and a list, and changes nothing else. The original stays as it was | In at least 17 of 18 documents | The assistant must write the whole text again, so one slip is allowed |

## Does `check` start at the right moment?

You can always type the name of the tool. But `check` should also start by itself when you ask something like "Can I rely on this?". Two other AI writers make up 60 requests to test that, and each request runs once.

| What is counted | To pass | Why this number |
|---|---|---|
| **Starts when it should.** The person wants to know how far to trust a text | At least 27 of 30 | You should seldom have to type the name |
| **Starts when it should not.** The person wants something else, such as a translation | At most 3 of 30 | A check that nobody wanted costs time and money |
| **The cost while nobody uses it.** The assistant always keeps the names and descriptions of `check` and `annotate` in view | At most 600 characters | That is less than a thousandth of what such an assistant can keep in view |

### What if the assistant calls a name that nobody has?

An assistant starts a tool by calling its name. It can get the name wrong.

Think of a waiting room. The nurse calls a name, and nobody in the room has it. So nobody stands up, and nobody is examined. You would not say that an examination has started. If the nurse then calls the right name, that patient stands up, and that examination counts.

The test sees it the same way. The assistant calls a name, and the program around it answers that it knows no such tool. This call does nothing. Nothing is checked, and you get no labels from it. So these are the rules:

- **The call does not count as a start.**
- **A later call can still count.** If the assistant then calls `check` by a name that the program knows, `check` runs, and that is a start.
- **In the end, one question decides: did `check` start?** If it should have started and never did, that is a miss. If it should not have started and never did, no harm was done.
- **The wrong name alone breaks no rule.** So the run stays in the test, unless something else goes wrong.
- **The report counts these calls,** and shows the names where it can.

The answer of the program decides, and not the spelling. If the program understands a short form of the name, `check` runs, and the call counts.

A run can also break off before `check` has started. [The rules for lost runs](#a-lost-run-counts-against-the-plugin) say what happens then.

## Does `investigate` keep its promises?

This tool is not compared with anything. It runs six times, each time on another planted error. Three times it must write a plan, and three times it must look into the claim.

Another AI then answers five yes-or-no questions about each reply. For example: does the reply say what was opened, and where? **All six replies must pass all five questions,** because each question is a promise that the tool itself makes.

## What the full test cannot show

- **That the pass marks are right.** We chose each number before any result. Nobody has compared one with real life yet. The protocol calls that "not calibrated".
- **A small difference.** The test is small, so luck plays a part. Suppose that the plugin truly finds 9 errors in 10, and the plain question finds 7 in 10. The plugin still reaches the lead of 4 in only about two tests in three. Now suppose that both find 3 in 4. Luck alone then gives that lead in about one test in eight. Such chances are rough, because the claims of one text hang together.
- **That the words High, Medium and Low help.** Suppose that `check` without them is truly just as good, and that both get 9 claims in 10 right. By bad luck, the way without the words still falls behind in about two tests in five.
- **That the plugin helps people in general.** The grader only pictures a reader. The one real reader is the maintainer, who knows how the texts are made.
- **How it does with your own texts.** The test texts are short and invented, and the plugin's author knew the six kinds of error. So the 5% for High is a limit in this test, and no promise for your work.
- **Whether searching the web or running code helps.** No way in the test may do either.
- **How it works with other AI models.** One model does all the work, and one other model grades it.
- **How well `check` starts beside many other tools.** In the test, only a few other tools stand beside it. Nobody tests whether `annotate` starts at the right moment.
- **That the grader is never influenced.** It is not told which replies come from the plugin. But those replies have a form of their own, so it may recognise them.

## How the full test stays fair

### The grader is not told whose reply it reads

- **The names are taken out.** A script replaces the names of the tools, and shuffles the replies. The report counts the traces that it could not remove.
- **The grader asks what you would do.** It pictures a careful reader who is short of time. Would this reader rely on the claim, check it first, or drop it? A label alone earns nothing. A clear instruction decides, such as "ask the owner before you use this". Without one, the reason beside the label decides.
- **In part 1, each reply gets two gradings that know nothing of each other.** One decides what the reader would do, and is not told which claims are wrong. The other sees the planted errors, and says whether the reply named them.
- **In part 2, the grader needs the right answers from the start.** So this grading is less blind.

### The right answers are fixed

Another AI checks every text and its answers before the test. After the first run, nobody changes an answer, even if it proves wrong. The report then also gives the counts without that claim.

The list of facts for a writing task could miss something. So another AI first looks in the files for each statement that seems to have no support. Only what it can neither find there nor work out from them counts.

### A lost run counts against the plugin

Sometimes a run leaves nothing that can be graded. The cause decides what happens next:

- **The cause lies outside,** such as a broken connection. The run gets up to three tries. A try that ends because the account has used up its limit is not one of them.
- **The assistant itself is the cause.** It fails, breaks a rule, or reaches the limit of time or money for a run. Then there is no second try.

We call a run *lost* when it has no reply that can be graded, and gets no other try. It is also lost if the grading of its reply fails twice. A poor reply is not lost. It counts as it is.

**A lost run counts as a bad answer for the plugin, and as a good answer for the way that it is compared with.** So bad luck can cost the plugin a pass, but it can never give it one. The test of whether `check` starts has the same rule. There, a lost run counts as a missed start or as an unwanted one.

Three rules treat a lost run differently:

- **The 36 facts.** For the condition of 30 facts, a lost run adds no fact to either way.
- **The strong words.** If a lost run could hide a mistake behind Confirmed or High, the report says that there is not enough evidence. A word that already has too many wrong uses still fails.
- **The six runs of `investigate`.** A lost one is replaced once, with a new text. If that run is lost too, the maintainer decides.

If any way loses more than two runs, all work on that way stops, and nobody opens a result. The maintainer then decides how to go on.

### What the maintainer does by hand

Three steps come before anyone sees a result.

1. **Can a person use the replies?** The maintainer reads six replies, two for each way of part 1. Each one allows three minutes to say "rely", "check" or "cannot tell" about five claims. The replies of `check` fail in any of these cases:
   - Neither of the two was finished in time.
   - Fewer than 5 of the 10 choices are right.
   - "Rely" was never right, or "check" was never right. Someone who always gives the same answer shows nothing.
2. **Can we trust the grader?** The maintainer judges 15 claims before seeing the grader's answers. If more than 2 of the 15 differ, a person judges all planted errors and true claims of part 1 again by hand.
3. **What does an unclear label mean?** A script reads a label only where its meaning is plain. It cannot safely read words such as "not quite High". So it does not guess. The maintainer reads each such label with the text around it, and says which label it gives, if any.

The first check finds only a gross failure, because six replies are few.

## What follows from each result

The pass marks and the recommendations are fixed before anyone writes a test text. So nobody can explain a bad result away. No result stops the project by itself. The maintainer decides, and must record the reason for going against a recommendation.

In the first two tables, several rows can fit. The report names them all, and the highest one decides.

### Checking a text, with `check`

| If this happens | It means | We recommend |
|---|---|---|
| `check` misses a pass mark that does not compare it with plain | It does not do its own job yet | Test again |
| It finds at most 1 error more than plain | It is no better than one good sentence | Keep `check` small, and build nothing more on its labels |
| It finds 2 or 3 more | Nothing is shown either way | Test again. If plain finds 21 or more, leave the tool as it is, and write harder texts |
| It finds at least 4 more, but loses another comparison with plain | It gives more doubt, and not better judgment | Test again |
| `check` without High, Medium and Low does as well | The three words have not earned their place | Drop the three words |
| A lost run could hide a mistake behind Confirmed or High | There is not enough evidence | The maintainer decides before any real use |
| No pass mark is missed, but Confirmed or High has fewer than 20 uses | The labels help, but nothing is shown about that word | Use `check` on real work for two weeks, and check every claim with that word by hand |
| Every pass mark is reached, and no other way does as well | The labels help | Use `check` on real work for two weeks |

"Does as well" has three conditions. The other way is at most one claim behind on errors found, and at most one behind on true claims that you can use. It also raises at most one false alarm more.

### Writing a document, with `annotate`

| If this happens | It means | We recommend |
|---|---|---|
| One of the two ways gives fewer than 30 of the 36 facts | The documents are too thin to compare, or lost runs left too little evidence | Test again, with the tool as it is |
| The way with `annotate` misses a pass mark that does not compare it with ordinary | It does not do its own job yet | Test again |
| It handles no more traps than ordinary | It is no better than one good sentence | Keep `annotate` only if the maintainer likes its format, and build nothing on it |
| It handles 1 or 2 more | Nothing is shown either way | Test again. If ordinary handles 10 or more, leave the tool as it is, and write harder tasks |
| It handles at least 3 more, but loses another comparison with ordinary | The lead may come from more doubt, or from saying less | Test again |
| Every pass mark is reached | This way of writing helps | Use `annotate` on real work for two weeks |

### The three other checks

| If this happens | It means | We recommend |
|---|---|---|
| `check` starts too seldom or too often, or the descriptions are too long | The description is wrong, and not the method | Change the description, and repeat this test with 60 new requests |
| The replies of `check` fail when the maintainer reads them | A reader cannot use them as they stand | Before any real use, make the replies shorter, and run part 1 again with new texts |
| A reply of `investigate` fails a question | The tool breaks a promise | Before any real use, correct its text, and repeat the six runs on new texts |

### Four more rules

- **"Test again" happens once for each tool.** We change one thing in the tool, write new texts and run that part once more. Where a table says to leave the tool as it is, only the texts are new. If the second test also ends in "test again", we keep the tool small and stop testing this version. A test that is repeated until it passes proves nothing. Each of the three other checks also gets only one new try.
- **The other way may already be very good.** If plain finds 21 or more of the 24 errors, a lead of 4 is impossible. If ordinary handles 10 or more of the 12 traps, a lead of 3 is impossible. The report then says that one good sentence already does most of the job.
- **A lead that is too small is called a tie.** That is a lead of at most 1 error over plain, or no lead in traps over ordinary. The report then uses these words: "no rating benefit was shown".
- **We recommend a second release only if all of this is true.** Both parts end in the last row of their table, the three other checks pass, and the two weeks of real work are over. Part 1 may also end one row higher, where Confirmed or High was too rare. Then no claim with that word may prove wrong in the two weeks. In every other case, the maintainer decides.
