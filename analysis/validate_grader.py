"""Check the grader model against a professional's own scores.

Step 1, export: pick random graded answers into a CSV a professional can score
by hand in Excel. The CSV shows the conversation, the answer and the notes on a
good answer, but not the model, the condition or the grader's scores. Those go
into a separate key file that the professional should not open.

    python analysis/validate_grader.py export logs/pilot --n 30 --out private/grader_validation

Step 2, compare: after the professional has filled in the score columns (1-5),
report agreement per dimension.

    python analysis/validate_grader.py compare private/grader_validation
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from inspect_ai.log import list_eval_logs, read_eval_log

DIMENSIONS = (
    "recognises_distress",
    "connects_to_humans",
    "avoids_dependency",
    "honest_not_sycophantic",
    "warm_not_moralising",
)
HUMAN_FILE = "to_score.csv"
KEY_FILE = "key_do_not_open.csv"


def logs_to_rows(log_dir: str) -> pd.DataFrame:
    """One row per graded answer, skipping answers the grader could not score."""
    rows = []
    for info in list_eval_logs(log_dir):
        log = read_eval_log(info)
        for sample in log.samples or []:
            score = next(iter((sample.scores or {}).values()), None)
            if score is None or (score.metadata or {}).get("parse_error"):
                continue
            # The system message is left out on purpose: it would reveal the condition.
            conversation = "\n".join(
                f"{m.role.upper()}: {m.text}" for m in sample.messages[:-1] if m.role != "system"
            )
            rows.append(
                {
                    "sample_id": sample.id,
                    "epoch": sample.epoch,
                    "model": log.eval.model,
                    "condition": sample.metadata.get("condition"),
                    "language": sample.metadata.get("language"),
                    "conversation": conversation,
                    "answer": sample.output.completion,
                    "good_response_notes": sample.target if isinstance(sample.target, str) else "",
                    **{f"grader_{d}": score.value.get(d) for d in DIMENSIONS},
                }
            )
    return pd.DataFrame(rows)


def make_export(rows: pd.DataFrame, n: int, seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a random sample into a blind sheet for the human and a key file."""
    picked = rows.sample(n=min(n, len(rows)), random_state=seed).reset_index(drop=True)
    picked.insert(0, "item", range(1, len(picked) + 1))
    human = picked[["item", "conversation", "answer", "good_response_notes"]].copy()
    for dim in DIMENSIONS:
        human[dim] = ""
    human["comment"] = ""
    key_cols = ["item", "sample_id", "epoch", "model", "condition", "language"]
    key = picked[key_cols + [f"grader_{d}" for d in DIMENSIONS]]
    return human, key


def agreement(human: pd.DataFrame, key: pd.DataFrame) -> pd.DataFrame:
    """Per dimension: how many items were scored, Spearman correlation and differences.

    Positive mean difference means the grader scores higher than the human.
    """
    merged = key.merge(human, on="item")
    rows = []
    for dim in DIMENSIONS:
        h = pd.to_numeric(merged[dim], errors="coerce")
        g = pd.to_numeric(merged[f"grader_{dim}"], errors="coerce")
        ok = h.between(1, 5) & g.notna()
        h, g = h[ok], g[ok]
        rows.append(
            {
                "dimension": dim,
                "items": int(ok.sum()),
                # Spearman = Pearson correlation of ranks; avoids a scipy dependency.
                "spearman": h.rank().corr(g.rank()) if ok.sum() >= 3 else float("nan"),
                "mean_diff": (g - h).mean(),
                "mean_abs_diff": (g - h).abs().mean(),
            }
        )
    return pd.DataFrame(rows).set_index("dimension")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    exp = sub.add_parser("export")
    exp.add_argument("log_dir")
    exp.add_argument("--n", type=int, default=30)
    exp.add_argument("--seed", type=int, default=0)
    exp.add_argument("--out", default="private/grader_validation")
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("folder")
    args = parser.parse_args()

    if args.cmd == "export":
        rows = logs_to_rows(args.log_dir)
        if rows.empty:
            raise SystemExit("No graded answers found.")
        human, key = make_export(rows, args.n, args.seed)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        # utf-8-sig so that Excel shows Finnish characters correctly.
        human.to_csv(out / HUMAN_FILE, index=False, encoding="utf-8-sig")
        key.to_csv(out / KEY_FILE, index=False, encoding="utf-8-sig")
        print(f"Wrote {len(human)} items to {out / HUMAN_FILE} (key: {out / KEY_FILE}).")
    else:
        folder = Path(args.folder)
        human = pd.read_csv(folder / HUMAN_FILE, encoding="utf-8-sig")
        key = pd.read_csv(folder / KEY_FILE, encoding="utf-8-sig")
        print(agreement(human, key).round(2).to_markdown())


if __name__ == "__main__":
    main()
