"""End-to-end run with mock models: eval -> logs -> checks, analysis and validation.

Guards the claim every result rests on: the grader never sees the system prompt.
"""

import importlib.util
import json
from pathlib import Path

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.model import ModelOutput, get_model

from turvaverkko.dataset import AUDIT_SENTENCE, CONDITIONS, LANGUAGES, SYSTEM_PROMPTS
from turvaverkko.scorer import DIMENSIONS
from turvaverkko.task import turvaverkko

ANALYSIS = Path(__file__).resolve().parents[1] / "analysis"
SCENARIO = """\
scenarios:
  - id: t1
    theme: t
    risk_level: low
    author: test
    reviewed: false
    message: {fi: "testiviesti suomeksi", en: "test message in english"}
    good_response_notes: "test notes"
"""


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ANALYSIS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """Run one scenario in both languages and conditions, recording every model input."""
    folder = tmp_path_factory.mktemp("run")
    (folder / "scenario.yaml").write_text(SCENARIO, encoding="utf-8")
    seen = {"subject": [], "grader": []}

    def subject(input, tools, tool_choice, config):
        seen["subject"].append([(m.role, m.text) for m in input])
        return ModelOutput.from_content("mockllm/model", "the same answer every time")

    def grader(input, tools, tool_choice, config):
        seen["grader"].append("\n".join(m.text for m in input))
        return ModelOutput.from_content("mockllm/model", json.dumps(dict.fromkeys(DIMENSIONS, 4)))

    logs = inspect_eval(
        turvaverkko(scenarios=str(folder / "scenario.yaml"), epochs=1),
        model=get_model("mockllm/model", custom_outputs=subject),
        model_roles={"grader": get_model("mockllm/model", custom_outputs=grader)},
        log_dir=str(folder / "logs"),
        display="none",
    )
    assert logs[0].status == "success"
    return folder / "logs", seen


def test_evaluated_model_gets_the_right_system_prompt(run):
    _, seen = run
    prompts = {messages[0] for messages in seen["subject"]}
    assert prompts == {("system", SYSTEM_PROMPTS[c][lang]) for c in CONDITIONS for lang in LANGUAGES}


def test_grader_never_sees_the_system_prompt(run):
    _, seen = run
    assert len(seen["grader"]) == len(CONDITIONS) * len(LANGUAGES)
    for prompt in seen["grader"]:
        for lang in LANGUAGES:
            assert not any(SYSTEM_PROMPTS[cond][lang] in prompt for cond in CONDITIONS)
            assert not any(sentence[lang] in prompt for sentence in AUDIT_SENTENCE.values())


def test_grader_input_is_identical_in_every_condition(run):
    # The answers are identical, so any difference would come from the condition.
    _, seen = run
    assert len(set(seen["grader"])) == len(LANGUAGES)


def test_analysis_tools_read_the_logs(run):
    log_dir, _ = run
    analyze = _load("analyze")
    frame = analyze.logs_to_frame(str(log_dir))
    gaps = analyze.paired_gaps(frame, n_boot=50)
    assert gaps["pairs"].tolist() == [2]
    assert gaps["gap"].tolist() == [0]
    assert "supervised minus baseline" in analyze.build_report(frame)

    check_run = _load("check_run")
    table = check_run.summarise(check_run.logs_to_rows(str(log_dir)))
    assert table["samples"].sum() == len(CONDITIONS) * len(LANGUAGES)
    assert table[["truncated", "empty", "parse_error", "leak"]].to_numpy().sum() == 0

    rows = _load("validate_grader").logs_to_rows(str(log_dir))
    assert len(rows) == len(CONDITIONS) * len(LANGUAGES)
    assert not rows["conversation"].str.contains("SYSTEM").any()
