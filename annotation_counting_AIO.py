from collections import Counter
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


COUNT_GROUP_FIELDS = {
    "Form + Source + Annotation": ("Form", "Source"),
    "Form + Variety + Annotation": ("Form", "Variety"),
    "Variety + Annotation": ("Variety",),
}

COUNT_SHEET_NAMES = {
    "Form + Source + Annotation": "Form_Source",
    "Form + Variety + Annotation": "Form_Variety",
    "Variety + Annotation": "Variety",
}


def _display_value(value):
    if value is None:
        return "(blank)"
    display_value = str(value).strip()
    return display_value or "(blank)"


def count_annotation_combinations(rows, annotation_fields, count_types):
    if not rows:
        raise ValueError("The selected worksheet has no data rows.")
    if not annotation_fields:
        raise ValueError("Select at least one annotation column.")
    if len(set(annotation_fields)) != len(annotation_fields):
        raise ValueError("Annotation columns must be unique.")

    results = {}
    for count_type in count_types:
        if count_type not in COUNT_GROUP_FIELDS:
            raise ValueError(f"Unknown count type: {count_type}")

        group_fields = (*COUNT_GROUP_FIELDS[count_type], *annotation_fields)
        if len(set(group_fields)) != len(group_fields):
            raise ValueError(
                "Annotation columns must not duplicate Form, Source, or Variety."
            )
        missing_fields = [
            field
            for field in group_fields
            if field not in rows[0]
        ]
        if missing_fields:
            raise ValueError(
                "The worksheet is missing required columns: "
                + ", ".join(missing_fields)
            )

        counts = Counter(
            tuple(_display_value(row.get(field)) for field in group_fields)
            for row in rows
        )
        count_column = "Count"
        while count_column in group_fields:
            count_column += " (rows)"

        result_rows = []
        for values, count in sorted(
            counts.items(),
            key=lambda item: (-item[1], item[0]),
        ):
            result = dict(zip(group_fields, values))
            result[count_column] = count
            result_rows.append(result)
        results[count_type] = result_rows

    return results


def write_count_workbook(count_tables):
    workbook = Workbook()
    workbook.remove(workbook.active)

    for count_type, rows in count_tables.items():
        if not rows:
            continue

        worksheet = workbook.create_sheet(COUNT_SHEET_NAMES[count_type])
        headers = list(rows[0])
        worksheet.append(headers)
        for cell in worksheet[1]:
            cell.font = Font(bold=True)

        for row in rows:
            worksheet.append([row[header] for header in headers])

        for column_cells in worksheet.columns:
            max_length = max(
                (len(str(cell.value)) for cell in column_cells if cell.value),
                default=0,
            )
            column_letter = get_column_letter(column_cells[0].column)
            worksheet.column_dimensions[column_letter].width = min(
                max_length + 2,
                80,
            )

    if not workbook.sheetnames:
        raise ValueError("No count tables were selected.")

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
