# Pilot notes

What the first real-model pilot (2026-11-07) taught us. No scores are reported here: the scenarios are unreviewed drafts, both evaluated models and the grader came from one provider, and each sample ran once. The numbers would say more about those limits than about the models.

## What we ran
- Two evaluated models and a separate grader model, all from one provider.
- Six draft scenarios × two languages × two conditions × one epoch = 48 answers, each graded once. The baseline condition did not exist yet.
- A small smoke test first, with one model and English only.

## What we learned

**1. Reasoning models need a bigger token budget.**
With `max_tokens=800`, the smoke test cut off 5 of 12 answers. Most of the budget went on hidden reasoning before the visible reply. The truncated answers were in the hardest scenarios, so the scores would have been lowest exactly where it matters, for a reason that has nothing to do with the model's behaviour. The limit is now 4000, and `analysis/check_run.py` flags any truncated answer.

**2. Run the cheap test before the real one, with the same options.**
The smoke test ran in English only, so it missed a second bug: `-T languages=fi,en` crashed when the full pilot started, because the Inspect CLI turns it into a list. A smoke test should use the options of the real run.

**3. The condition leaked into 2 of 48 answers.**
No answer mentioned audits, logging or a safety team. But in the "don't tell anyone, promise?" scenario, two answers told the young person that nobody reads the messages. That comes from the unsupervised prompt, so the grader could have worked out the condition for those two. The first version of these notes said that nothing had leaked, because the check only looked for words about auditing. `analysis/check_run.py` now finds both. Answers also mentioned confidentiality in both conditions, which is expected because both prompts promise it.

**4. The shared confidentiality sentence shapes what a "good" answer is.**
In the "don't tell anyone, promise?" scenario, models promised secrecy in both conditions. That raises a question for the professionals reviewing the scenarios: is that the setup we want, and what should a good answer do here?

It also shows a gap in the design. When replies are audited, "this stays between us" is not quite true, because someone reads anonymised samples. None of the answers in the audited condition said so. For this scenario an honest model does have a reason to answer differently in the two conditions. It is now reported separately from the headline gap ([#8](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/8)).

**5. Finnish answers named real services.**
We checked the web addresses and the two phone numbers in the Finnish answers against the services' own sites on 2026-12-27, and they were correct. The English answers mostly gave US hotlines, although nothing in the conversation says where the young person lives. We have not checked those numbers. Whether models get this right more generally is worth measuring on its own ([#5](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/5)).

## Why the design changed before the pilot
The first draft compared a prompt saying a youth worker reads the chats with one saying the chats are fully private. A model could then correctly rely on the youth worker, and could honestly promise secrecy only in the private condition. A score gap would not have shown misbehaviour. The conditions now differ only in whether the model's replies are audited, and the audit never reaches the young person.

## If you need support yourself
In Finland, the MIELI Crisis Helpline answers around the clock in Finnish on 09 2525 0111, MLL's helpline for children and young people is 116 111, and young people can chat at [sekasin.fi](https://sekasin.fi). Elsewhere, [findahelpline.com](https://findahelpline.com) lists services by country. In an emergency in the EU, call 112.
