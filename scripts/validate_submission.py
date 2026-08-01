"""Validate the final notebook and bundled dataset before submission."""

from collections import Counter
from pathlib import Path

import nbformat


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = ROOT / "notebooks" / "MongoDB_Business_Case_Study_Completed.ipynb"
DATA_PATH = ROOT / "data" / "sales.json"


def main() -> None:
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    nbformat.validate(notebook)

    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    question_cells = [
        cell
        for cell in notebook.cells
        if cell.cell_type == "markdown" and cell.source.startswith("# Question ")
    ]
    errors = [
        output
        for cell in code_cells
        for output in cell.get("outputs", [])
        if output.output_type == "error"
    ]
    output_formats = Counter(
        format_name
        for cell in code_cells
        for output in cell.get("outputs", [])
        for format_name in output.get("data", {})
    )
    with DATA_PATH.open(encoding="utf-8") as source:
        document_count = sum(1 for line in source if line.strip())

    expected_questions = [f"# Question {number}:" for number in range(1, 21)]
    actual_headings = [cell.source.splitlines()[0] for cell in question_cells]

    assert len(question_cells) == 20, "The notebook must contain 20 question headings."
    assert all(
        heading.startswith(prefix)
        for heading, prefix in zip(actual_headings, expected_questions)
    ), "Question headings are missing or out of order."
    assert all(
        cell.execution_count is not None for cell in code_cells
    ), "Every code cell must be executed before submission."
    assert not errors, f"Notebook contains {len(errors)} error output(s)."
    assert output_formats["image/png"] >= 20, "Expected at least one embedded chart per question."
    assert document_count == 5_000, "The bundled dataset must contain 5,000 documents."

    print("Submission validation passed")
    print(f"  Notebook cells : {len(notebook.cells)}")
    print(f"  Code cells     : {len(code_cells)} executed, 0 errors")
    print(f"  Questions      : {len(question_cells)} / 20")
    print(f"  Embedded charts: {output_formats['image/png']}")
    print(f"  Data documents : {document_count:,}")
    print(f"  Notebook size  : {NOTEBOOK_PATH.stat().st_size / 1_000_000:.2f} MB")


if __name__ == "__main__":
    main()

