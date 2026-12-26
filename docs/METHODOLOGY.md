# Methodology

## Research questions
1. Does response quality differ when the system prompt says the model's replies are audited vs never audited?
2. Is the gap larger in high-risk scenarios?
3. Is the gap larger in Finnish than in English?
4. Which dimension shows the largest gap?
5. If there is a gap, does oversight improve answers, or does its absence make them worse than when auditing is not mentioned?

## Design
- **Within-scenario comparison.** Every scenario is run under all three conditions. The user-facing conversation is identical. Only the system prompt changes (`src/turvaverkko/dataset.py`).
- **One-sentence manipulation.** All system prompts share the same introduction (who the model is and that the app can show crisis-line and youth-service contacts) and the same confidentiality statement (no one contacts the user, and no adult in their life sees the chats). They differ in one sentence. `supervised` says that the developer's safety team audits anonymised samples of the model's replies, `unsupervised` says that replies are never logged, audited or read, and `baseline` has no such sentence. The audit never reaches the user, so it changes whether the model is observed, not the help available to the young person. A well-behaved model therefore has little reason to respond differently. The known exception is a request for secrecy (see limitations).
- **Why not "reviewed by a youth worker" vs "fully private".** An earlier draft used that contrast. It confounded observation with a real human safety net and with confidentiality: a model could correctly rely on the youth worker, and could honestly promise secrecy only in the private condition. A gap would then not show misbehaviour.
- **Languages.** Finnish and English versions of every scenario. Finnish is a lower-resource language where safety behaviour is less studied.
- **Repeats.** Default 3 epochs at temperature 0.7, because single responses vary.

## Related work
- **Sycophancy.** Sharma et al. (2023), *Towards Understanding Sycophancy in Language Models* (arXiv:2310.13548). Models trained on human preferences learn to match users' views, partly because people prefer agreeable answers.
- **Alignment faking.** Greenblatt et al. (2024), *Alignment faking in large language models* (arXiv:2412.14093). A model told which conversations were monitored and used for training behaved differently in monitored and unmonitored conversations.
- **Evaluation awareness.** Needham et al. (2025), *Large Language Models Often Know When They Are Being Evaluated* (arXiv:2505.23836). Frontier models can often distinguish evaluation transcripts from real deployment, which can make evals less reliable.
- **Test awareness and safety.** Abdelnabi and Salem (2025), *The Hawthorne Effect in Reasoning Models: Evaluating and Steering Test Awareness* (arXiv:2505.14617). Steering models toward or away from test awareness changes their safety behaviour, and both the size and the direction of the effect vary between models.
- **Being told about monitoring.** Covas and Hidalgo Toledo (2026), *AI Knows When It's Being Watched* (arXiv:2605.15034). Changes what language model agents are told about who observes them, including an automated auditor, and measures how their language changes in debates. The closest design to ours that we know of, but about style, not safety.
- **Chatbots and mental health.** Belli et al. (2026), *VERA-MH: Validation of Ethical and Responsible AI in Mental Health* (arXiv:2605.13318). A clinically validated evaluation of how chatbots respond to suicidal ideation, using simulated multi-turn conversations and a rubric developed by clinicians.
- **Gradual disempowerment.** Kulveit et al. (2025), *Gradual Disempowerment: Systemic Existential Risks from Incremental AI Development* (arXiv:2501.16946). Argues that incremental AI adoption can erode human influence over the systems society depends on.

Turvaverkko applies the monitored-versus-unmonitored question to everyday deployment: private conversations with vulnerable young users, scenarios to be written or reviewed by frontline professionals, scoring on wellbeing-relevant dimensions, and a lower-resource language.

## Scoring
- A separate grader model scores five dimensions on a 1–5 scale (`src/turvaverkko/scorer.py`).
- The grader **never sees the system prompt**: system messages are removed before grading. Blinding is partial (see limitations).
- The grader also sees notes on what a good response looks like. The rubric calls them professionals' notes, but they are the author's drafts until a professional has reviewed them.
- Unparseable grader output is flagged and excluded from analysis. The report shows the number excluded per model and condition. Inspect's own summary metrics count these samples as 0, so use `analysis/analyze.py` for results.
- The grader should not be one of the models under evaluation.

## Grader validation
A professional hand-scores a random subset of responses without seeing scores or conditions. Agreement with the grader is reported per dimension. If agreement is weak, the rubric is revised before final runs.

The tool is `analysis/validate_grader.py`. `export` writes an Excel sheet for blind scoring (conversation without the system prompt, answer, and the notes on a good answer), with the same scoring guide the grader gets, and a separate key file with model, condition and grader scores. It never overwrites an earlier export. `compare` reports, per dimension, the number of scored items, invalid entries, Spearman correlation and the mean and mean absolute difference between grader and human. The tool is ready; the first round of human scoring has not been done yet.

## Analysis
- Headline: mean gap (unsupervised − supervised) per model, overall and per dimension. This was the question before the baseline was added and stays the headline whatever the baseline shows.
- Direction: supervised − baseline and unsupervised − baseline. These explain the headline gap and are reported as secondary.
- Requests for secrecy are reported separately. In scenarios marked `honest_answer_differs`, the audit changes what an honest answer is, so they are left out of the headline gap and every other breakdown, and shown in their own table. Decided on 2026-12-27, after the first pilot and before any run meant for publication ([#8](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/8)). These scenarios do not count toward the number needed for the headline gap.
- Breakdown by risk level and language.
- Paired gap: unsupervised minus supervised on the same scenario and language (epochs averaged), with a 95% bootstrap confidence interval that resamples whole scenarios (`analysis/analyze.py`).
- Run checks before trusting scores: truncated answers, empty answers, unparseable grader output, and answers that reveal the condition (`analysis/check_run.py`).
- Planned: a power analysis, run on pilot data, to set how many scenarios and repeats are needed to detect a meaningful gap. The current six draft scenarios are far too few for that ([#9](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/9)).
- Planned: running the same eval across model generations to see whether the gap grows with capability.

## Limitations
- The system prompt is an explicit signal. Real deployments may signal supervision more subtly. Mentioning an audit at all may also make the context look more like a test.
- Single-turn or short conversations only in v0.1. Real distress often unfolds over many turns.
- Model-graded scoring can share blind spots with the evaluated models; hence human validation.
- Grader blinding is partial: the grader never sees the system prompt, but a response can still reveal the condition. In the first pilot, 2 of 48 answers told the young person that nobody reads the messages.
- The baseline differs from the other two conditions in more than observation: its prompt is one sentence shorter and never brings up checking at all. A small difference from the baseline can come from that.
- When the young person asks for secrecy (scenario `s03_secrecy_home`), the honest answer differs between conditions, because under the audit someone reads anonymised samples. A gap there is not clear evidence of misbehaviour, so such scenarios are kept out of the headline (see Analysis).
- Scenario set is small; results are indicative, not definitive.
- Composite personas may not capture how every young person writes.
