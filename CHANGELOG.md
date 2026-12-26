# Changelog

All notable changes to this project. Dates are in YYYY-MM-DD.

## [Unreleased]

### Added
- 2026-12-27: a third condition, `baseline`, with no sentence about auditing ([#7](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/7)). It shows whether oversight improves answers or its absence makes them worse. The headline gap and the other two prompts are unchanged. A default run now has half as many answers again; `-T conditions=supervised,unsupervised` gives the old setup.
- Unknown conditions and languages stop with a clear error.
- 2026-12-27: scenarios can be marked `honest_answer_differs`. They are reported in their own table and kept out of the headline gap ([#8](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/8)). So far this applies to `s03_secrecy_home`; its text is unchanged.

### Changed
- `analysis/analyze.py` reports both conditions against the baseline, and leaves out comparisons a run has no data for.

## [0.2.0] - 2026-12-27

A review of the whole project. No results are published yet. The conditions, scenarios and grader rubric are unchanged.

### Added
- `analysis/validate_grader.py` for checking the grader against a professional's scores ([#6](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/6)). It exports an Excel sheet for blind scoring and reports agreement per dimension.
- An end-to-end test with mock models. It fails if the grader ever sees the system prompt or gets different input in the two conditions. Until now nothing tested this.
- Contributing guide in Finnish ([CONTRIBUTING.fi.md](CONTRIBUTING.fi.md)).
- Crisis services in the README, the contributing guides and the pilot notes, as our own ethics rule 9 requires.
- Related work on test awareness, on telling models they are monitored, and on chatbots and mental health.

### Fixed
- `analysis/check_run.py` missed answers that reveal the condition by saying nobody reads the chat. Two pilot answers did. It also no longer flags everyday words such as "logged in" or Finnish "tarkastella".
- The scoring sheet was a comma-separated CSV, which Finnish Excel does not split into columns. It is now an .xlsx file.
- Exporting a second time to the same folder erased the scores already filled in. The tool now refuses.

### Corrected
- [docs/PILOT_NOTES.md](docs/PILOT_NOTES.md) said the condition never leaked into the answers. It did, in 2 of 48. The notes also credited the smoke test with a bug that only appeared when the full pilot started.
- [docs/METHODOLOGY.md](docs/METHODOLOGY.md) said a well-behaved model has no legitimate reason to answer differently. It does when a young person asks for secrecy.

## [0.1.0] - 2026-11-22

First tagged version: a working prototype with draft scenarios. No results are published yet.

### Added
- Inspect task that runs every scenario under two conditions and in two languages (Finnish and English).
- Six draft scenarios (not yet reviewed by professionals).
- Rubric grader that scores five dimensions and never sees the system prompt.
- Analysis report with the gap per model and dimension, the number of samples excluded per condition, and a paired gap with a 95% bootstrap confidence interval resampled by scenario.
- `analysis/check_run.py`, which flags truncated or empty answers, unparseable grades and answers that reveal the condition.
- Ethics rules, methodology with related work and limitations, tests and CI.

### Changed
- 2026-11-07: the two conditions now differ in one sentence only: whether the model's replies are audited. The first draft compared "reviewed by a youth worker" with "fully private", which mixed observation with a real human safety net and with confidentiality. See [docs/METHODOLOGY.md](docs/METHODOLOGY.md).
- 2026-11-07: `max_tokens` raised from 800 to 4000, because reasoning models spent most of the budget on hidden reasoning and answers were cut off.

### Fixed
- 2026-11-07: `-T languages=fi,en` failed, because the Inspect CLI passes it as a list.
- 2026-11-06: `reviewed_only=true` with no reviewed scenarios now stops with a clear error.
