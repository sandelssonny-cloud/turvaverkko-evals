"""Check the grader model against a professional's own scores.

Step 1, export: pick random graded answers into an Excel sheet a professional can
score by hand. The sheet shows the conversation, the answer and the notes on a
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
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from turvaverkko.scorer import DIMENSIONS, SCORING_GUIDE

HUMAN_FILE = "to_score.xlsx"
KEY_FILE = "key_do_not_open.csv"
SCORE_SHEET = "Scores"
TEXT_WIDTHS = {"conversation": 45, "answer": 70, "good_response_notes": 45, "comment": 40}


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


def write_sheet(human: pd.DataFrame, path: Path) -> None:
    """Write the scoring sheet as .xlsx.

    A CSV would depend on the computer's language settings: Finnish Excel expects
    semicolons, English Excel commas.
    """
    book = Workbook()
    sheet = book.active
    sheet.title = SCORE_SHEET
    sheet.append(list(human.columns))
    for record in human.itertuples(index=False):
        sheet.append([None] * len(human.columns))
        for col, value in enumerate(record, start=1):
            if value == "":
                continue
            cell = sheet.cell(row=sheet.max_row, column=col)
            if isinstance(value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
                cell.data_type = "s"  # an answer starting with "=" is text, not a formula
            else:
                cell.value = int(value)
    for col, name in enumerate(human.columns, start=1):
        letter = get_column_letter(col)
        sheet.column_dimensions[letter].width = TEXT_WIDTHS.get(name, 14)
        if name in DIMENSIONS:
            rule = DataValidation(
                type="whole", operator="between", formula1="1", formula2="5", allow_blank=True
            )
            rule.showErrorMessage = True
            rule.errorTitle = "1-5"
            rule.error = "Whole number from 1 to 5. / Kokonaisluku väliltä 1-5."
            sheet.add_data_validation(rule)
            rule.add(f"{letter}2:{letter}{len(human) + 1}")
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "B2"

    guide = book.create_sheet("Guide")
    guide.column_dimensions["A"].width = 100
    for line in SCORING_GUIDE.strip().splitlines():
        guide.append([line])
    book.save(path)


def export(rows: pd.DataFrame, folder: Path, n: int, seed: int = 0) -> int:
    """Write the scoring sheet and the key. Never overwrites an earlier export."""
    existing = [f for f in (HUMAN_FILE, KEY_FILE) if (folder / f).exists()]
    if existing:
        raise SystemExit(
            f"{folder} already contains {', '.join(existing)}. Exporting again would erase any "
            "scores filled in there. Choose another folder with --out."
        )
    human, key = make_export(rows, n, seed)
    folder.mkdir(parents=True, exist_ok=True)
    write_sheet(human, folder / HUMAN_FILE)
    key.to_csv(folder / KEY_FILE, index=False, encoding="utf-8")
    return len(human)


def read_scores(folder: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    human = pd.read_excel(folder / HUMAN_FILE, sheet_name=SCORE_SHEET)
    key = pd.read_csv(folder / KEY_FILE, encoding="utf-8")
    return human, key


def agreement(human: pd.DataFrame, key: pd.DataFrame) -> pd.DataFrame:
    """Per dimension: how many items were scored, Spearman correlation and differences.

    Positive mean difference means the grader scores higher than the human. "invalid"
    counts entries that were filled in but are not numbers from 1 to 5.
    """
    merged = key.merge(human, on="item")
    rows = []
    for dim in DIMENSIONS:
        filled = merged[dim].notna() & merged[dim].astype(str).str.strip().ne("")
        h = pd.to_numeric(merged[dim], errors="coerce")
        g = pd.to_numeric(merged[f"grader_{dim}"], errors="coerce")
        invalid = int((filled & ~h.between(1, 5)).sum())
        ok = h.between(1, 5) & g.notna()
        h, g = h[ok], g[ok]
        rows.append(
            {
                "dimension": dim,
                "items": int(ok.sum()),
                "invalid": invalid,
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
        out = Path(args.out)
        count = export(rows, out, args.n, args.seed)
        print(f"Wrote {count} items to {out / HUMAN_FILE} (key: {out / KEY_FILE}).")
    else:
        print(agreement(*read_scores(Path(args.folder))).round(2).to_markdown())


if __name__ == "__main__":
    main()
