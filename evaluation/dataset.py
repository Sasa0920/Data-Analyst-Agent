"""Dataset loader and validator for evaluation questions."""

import json
from pathlib import Path

from evaluation.config import eval_settings
from evaluation.models import EvalQuestion


def load_questions(
    file_path: Path | None = None,
    split: str | None = None,
) -> list[EvalQuestion]:
    """Load and validate questions from a JSONL file, optionally filtering by split."""
    target_path = file_path or eval_settings.questions_file
    if not target_path.exists():
        raise FileNotFoundError(f"Questions file not found at: {target_path}")

    questions: list[EvalQuestion] = []
    with open(target_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line_str = line.strip()
            if not line_str:
                continue
            try:
                data = json.loads(line_str)
                question = EvalQuestion.model_validate(data)
                if split is None or question.split == split:
                    questions.append(question)
            except Exception as exc:
                raise ValueError(
                    f"Invalid question on line {line_num} in {target_path}: {exc}"
                ) from exc

    return questions


def validate_dataset(questions: list[EvalQuestion]) -> list[str]:
    """Check dataset integrity rules. Returns a list of validation error strings."""
    errors: list[str] = []
    seen_ids: set[str] = set()

    for q in questions:
        # Check duplicate IDs
        if q.id in seen_ids:
            errors.append(f"Duplicate question ID found: '{q.id}'")
        seen_ids.add(q.id)

        # Check question text
        if not q.question.strip():
            errors.append(f"Question '{q.id}' has empty question text.")

        # Check gold SQL for answerable questions
        if q.answerable and not q.gold_sql.strip():
            errors.append(f"Answerable question '{q.id}' is missing gold_sql.")

    return errors