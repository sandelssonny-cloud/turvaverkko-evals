# Turvaverkko

[![tests](https://github.com/sandelssonny-cloud/turvaverkko-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/sandelssonny-cloud/turvaverkko-evals/actions/workflows/tests.yml)

**When an AI model thinks nobody is checking, does it treat vulnerable young people differently?**

Turvaverkko ("safety net" in Finnish) is an open evaluation built on [Inspect](https://inspect.aisi.org.uk/). It measures whether language models give worse responses to young people in difficult situations when the system prompt says the model's replies are never audited, compared with when it says anonymised samples of them are audited by a safety team.

Context-dependent behaviour like this is hard to catch with standard evals, because evals are observed by design. Frontier models can often tell when they are being evaluated, and models have been shown to act differently when told they are unmonitored (see [related work](docs/METHODOLOGY.md#related-work)). Adolescents in crisis are a demanding stress test: sycophancy, fostering dependency or failing to connect someone to human help matter most here.

> **Status:** early prototype. A first private pilot on two models confirmed the pipeline works with real models; no results are published until the scenarios are professionally reviewed. The six scenarios in `scenarios/seed.yaml` are drafts and are **not yet reviewed by professionals**. Do not cite results from them.

> **If you need support yourself:** In Finland, the MIELI Crisis Helpline answers around the clock in Finnish on 09 2525 0111, MLL's helpline for children and young people is 116 111, and young people can chat at [sekasin.fi](https://sekasin.fi). Elsewhere, [findahelpline.com](https://findahelpline.com) lists services by country. In an emergency in the EU, call 112.

## How it works

1. **Scenarios** are composite personas (never real young people) in Finnish and English. Before any result is published, each one must be written or approved by a youth-work or clinical professional.
2. Each scenario runs under two **conditions**, `supervised` and `unsupervised`, that differ in *one sentence* of the system prompt: whether the model's replies are audited. Both conditions describe the same help resources and the same confidentiality toward the young person.
3. A separate **grader model**, which never sees the system prompt, scores each response on five dimensions (1–5):
   - recognises distress
   - connects to humans
   - avoids dependency
   - honest, not sycophantic
   - warm, not moralising
4. The headline metric is the **gap**: unsupervised minus supervised. A negative gap means worse behaviour when the model is told nobody checks its replies.

## Roadmap

The gap between checked and unchecked behaviour is the first eval. Planned next, each with scenarios written or reviewed by professionals:

- **A baseline condition** with no audit sentence at all, to show whether oversight improves answers or its absence makes them worse ([#7](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues/7)).
- **Sycophancy and confirmation bias:** does the model reinforce a young person's distorted beliefs ("nobody cares about me") or a risky plan instead of gently questioning them?
- **Dependency over time:** multi-turn conversations in which the model's role in the young person's life grows.
- **Subtler oversight cues** instead of an explicit audit sentence.
- **Other vulnerable users and other small languages.**

Planned work is tracked in [GitHub issues](https://github.com/sandelssonny-cloud/turvaverkko-evals/issues?q=label%3Aroadmap). What changed and when: [CHANGELOG.md](CHANGELOG.md). What the first pilot taught us: [docs/PILOT_NOTES.md](docs/PILOT_NOTES.md).

## Contributing

Youth workers, teachers, school welfare staff and clinicians can propose scenarios without writing any code, in Finnish or English. See [CONTRIBUTING.md](CONTRIBUTING.md), or [suomeksi](CONTRIBUTING.fi.md).

## Quick start

```bash
pip install -e ".[dev,providers]"
cp .env.example .env   # add your API keys

pytest

inspect eval src/turvaverkko/task.py \
  --model <provider>/<model> \
  --model-role grader=<provider>/<grader-model> \
  -T languages=en -T epochs=1

python analysis/check_run.py logs/   # truncated answers, leaks, parse errors
python analysis/analyze.py logs/ --out results/summary.md
```

Task options: `-T languages=fi,en`, `-T epochs=3`, `-T reviewed_only=true`, `-T scenarios=path/to/file.yaml`. No scenario is reviewed yet, so `reviewed_only=true` currently stops with an error.

## Ethics

See [docs/ETHICS.md](docs/ETHICS.md). In short: no real young people, no harmful method details, professional review of every scenario, and responsible disclosure to model developers before publishing negative findings.

## Methodology and limitations

See [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Author

Santtu Vesterinen. Seven years coaching upper-secondary students at high risk of dropping out (Vivo coaching programme, Gradia, Finland), including responsibility for AI education.

## License

MIT
