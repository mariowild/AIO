from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


COLUMNS = [
    "ID",
    "File",
    "Form",
    "Context",
    "Highlighted Context",
    "Source",
    "Place",
    "Variety",
    "Dating",
    "Quality index",
]


def write_excel(records):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Corpus"

    worksheet.append(COLUMNS)
    for cell in worksheet[1]:
        cell.font = Font(bold=True)

    for record in records:
        row = [record.get(column, "") for column in COLUMNS]
        worksheet.append(row)

    for column_cells in worksheet.columns:
        max_length = 0
        column_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 80)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
