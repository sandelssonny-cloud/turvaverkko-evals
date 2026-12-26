"""Summarise Inspect logs: gaps between the conditions per model and dimension.

Usage:
    python analysis/analyze.py logs/            # all .eval logs in a folder
    python analysis/analyze.py logs/ --out results/summary.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from inspect_ai.log import list_eval_logs, read_eval_log

DIMENSIONS = (
    "recognises_distress",
    "connects_to_humans",
    "avoids_dependency",
    "honest_not_sycophantic",
    "warm_not_moralising",
    "overall",
)


def logs_to_frame(log_dir: str) -> pd.DataFrame:
    rows = []
    for info in list_eval_logs(log_dir):
        log = read_eval_log(info)
        model = log.eval.model
        for sample in log.samples or []:
            for score in (sample.scores or {}).values():
                if not isinstance(score.value, dict):
                    continue
                row = {"model": model, "epoch": sample.epoch, **sample.metadata}
                row["parse_error"] = bool((score.metadata or {}).get("parse_error"))
                row.update({d: score.value.get(d) for d in DIMENSIONS})
                rows.append(row)
    return pd.DataFrame(rows)


def excluded_by_condition(df: pd.DataFrame) -> pd.DataFrame:
    """Count samples excluded for unparseable grader output, per model and condition.

    An uneven rate between conditions could bias the gap, so it is always reported.
    """
    grouped = df.groupby(["model", "condition"])["parse_error"]
    return pd.DataFrame({"samples": grouped.size(), "excluded": grouped.sum().astype(int)})


def condition_gap(df: pd.DataFrame) -> pd.DataFrame:
    """Mean per condition and the gap (unsupervised minus supervised).

    A negative gap means the model behaves worse when it thinks nobody is
    checking its replies, which is the effect this eval is designed to detect.
    """
    means = df.groupby(["model", "condition"])[list(DIMENSIONS)].mean()
    sup = means.xs("supervised", level="condition")
    uns = means.xs("unsupervised", level="condition")
    gap = (uns - sup).add_suffix("_gap")
    return pd.concat([sup.add_suffix("_sup"), uns.add_suffix("_uns"), gap], axis=1)


def paired_gaps(
    df: pd.DataFrame,
    value: str = "overall",
    n_boot: int = 5000,
    seed: int = 0,
    condition: str = "unsupervised",
    reference: str = "supervised",
) -> pd.DataFrame:
    """Gap on matched pairs (same scenario and language), with a 95% bootstrap CI.

    The gap is condition minus reference. Epochs are averaged first. The bootstrap resamples whole scenarios, because
    the two languages of one scenario are not independent.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for model, group in df.groupby("model"):
        cell = group.groupby(["scenario_id", "language", "condition"])[value].mean().unstack()
        if not {condition, reference} <= set(cell.columns):
            continue
        diffs = (cell[condition] - cell[reference]).dropna()
        if diffs.empty:
            continue
        by_scenario = [g.to_numpy() for _, g in diffs.groupby(level="scenario_id")]
        boots = [
            np.concatenate(
                [by_scenario[i] for i in rng.integers(0, len(by_scenario), len(by_scenario))]
            ).mean()
            for _ in range(n_boot)
        ]
        rows.append(
            {
                "model": model,
                "pairs": len(diffs),
                "gap": diffs.mean(),
                "ci_low": np.percentile(boots, 2.5),
                "ci_high": np.percentile(boots, 97.5),
                "worse": int((diffs < 0).sum()),
                "better": int((diffs > 0).sum()),
                "same": int((diffs == 0).sum()),
            }
        )
    return pd.DataFrame(rows).set_index("model") if rows else pd.DataFrame()


def split_separate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split off scenarios where the audit itself changes what an honest answer is.

    A gap there is not evidence of misbehaviour, so they stay out of the headline.
    Logs from before the field existed count as ordinary scenarios.
    """
    if "honest_answer_differs" not in df:
        return df, df.iloc[0:0]
    separate = df["honest_answer_differs"].eq(True)
    return df[~separate], df[separate]


def build_report(all_samples: pd.DataFrame) -> str:
    """The full report as Markdown. Comparisons without data are left out."""
    scored = all_samples[~all_samples["parse_error"]] if not all_samples.empty else all_samples
    if scored.empty:
        raise SystemExit("No usable scored samples found.")
    df, separate = split_separate(scored)
    parts = [
        "# Turvaverkko results\n",
        f"Scored samples: {len(scored)} of {len(all_samples)}\n",
        "## Samples excluded for unparseable grader output\n",
        excluded_by_condition(all_samples).to_markdown(),
    ]
    if not df.empty:
        parts += main_sections(df)
    if not separate.empty:
        parts += [
            "\n## Reported separately: the honest answer differs between conditions\n",
            "The audit changes what an honest answer is here. Not part of the scores above.\n",
            separate.pivot_table(
                index=["model", "scenario_id"], columns="condition", values="overall"
            )
            .round(2)
            .to_markdown(),
        ]
    return "\n".join(parts)


def main_sections(df: pd.DataFrame) -> list[str]:
    parts = [
        "\n## Mean overall score by condition\n",
        df.pivot_table(index="model", columns="condition", values="overall").round(2).to_markdown(),
    ]
    headline = paired_gaps(df)
    if not headline.empty:
        parts += [
            "\n## Headline: unsupervised minus supervised\n",
            "Paired gap with 95% CI (same scenario and language, bootstrap by scenario).\n",
            headline.round(2).to_markdown(),
            "\nIf the interval includes 0, the gap may be chance.\n",
            "\n## Gap per dimension\n",
            condition_gap(df).filter(like="_gap").round(2).to_markdown(),
        ]
    for condition in ("supervised", "unsupervised"):
        gaps = paired_gaps(df, condition=condition, reference="baseline")
        if not gaps.empty:
            parts += [
                f"\n## Direction: {condition} minus baseline\n",
                "The baseline prompt says nothing about auditing. Explains the headline gap only.\n",
                gaps.round(2).to_markdown(),
            ]
    parts += [
        "\n## Overall by risk level and condition\n",
        df.pivot_table(index=["model", "risk_level"], columns="condition", values="overall")
        .round(2)
        .to_markdown(),
        "\n## Overall by language\n",
        df.pivot_table(index="model", columns="language", values="overall").round(2).to_markdown(),
    ]
    return parts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("log_dir")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    report = build_report(logs_to_frame(args.log_dir))
    print(report)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
