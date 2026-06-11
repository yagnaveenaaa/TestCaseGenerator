"""Export generated test cases to Excel."""

from pathlib import Path
from typing import Any, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


COLUMNS = [
    ("id", "Test ID"),
    ("category", "Category"),
    ("title", "Title"),
    ("preconditions", "Preconditions"),
    ("steps", "Steps"),
    ("test_data", "Test Data"),
    ("expected_result", "Expected Result"),
    ("priority", "Priority"),
]


def _cell_value(tc: dict[str, Any], key: str) -> str:
    value = tc.get(key, "")
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    if isinstance(value, dict):
        return "\n".join(f"{k}: {v}" for k, v in value.items())
    return str(value) if value else ""


def export_to_excel(test_cases: List[dict[str, Any]], output_path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Test Cases"

    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    for col_idx, (_, header) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row_idx, tc in enumerate(test_cases, start=2):
        for col_idx, (key, _) in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=_cell_value(tc, key))
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    for col_idx in range(1, len(COLUMNS) + 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = 22

    ws.row_dimensions[1].height = 24
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(output_path))
    return output_path


def export_summary_sheet(
    test_cases: List[dict[str, Any]],
    output_path: Path,
    requirement_name: str = "",
) -> Path:
    """Export with a summary sheet counting cases per category."""
    path = export_to_excel(test_cases, output_path)
    from openpyxl import load_workbook

    wb = load_workbook(str(path))
    summary = wb.create_sheet("Summary", 0)

    categories = {}
    for tc in test_cases:
        cat = tc.get("category", "unknown")
        categories[cat] = categories.get(cat, 0) + 1

    summary["A1"] = "Requirement"
    summary["B1"] = requirement_name
    summary["A2"] = "Total Test Cases"
    summary["B2"] = len(test_cases)
    summary["A4"] = "Category"
    summary["B4"] = "Count"

    row = 5
    for cat, count in sorted(categories.items()):
        summary.cell(row=row, column=1, value=cat)
        summary.cell(row=row, column=2, value=count)
        row += 1

    wb.save(str(path))
    return path
