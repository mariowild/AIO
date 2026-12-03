import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

import streamlit as st
from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException

from annotation_counting_AIO import (
    COUNT_GROUP_FIELDS,
    count_annotation_combinations,
    write_count_workbook,
)
from excel_export_AIO import COLUMNS
from rtf2excel_AIO import convert_uploaded_files


ANNOTATION_CONFIG_SHEET = "_app_annotation_config"
ANNOTATION_CONFIG_MARKER = "old_italian_annotation_config_v1"


def render_home_page():
    st.title("AIO – Annotatore per l’Italoromanzo delle Origini")
    st.write(
        "A Streamlit app for converting OVI RTF exports to Excel and "
        "annotating corpus workbooks one record at a time."
    )

    st.subheader("Features")
    st.markdown(
        "- Upload one or more RTF exports and download a combined Excel "
        "workbook.\n"
        "- Configure annotation columns and dropdown values, annotate "
        "records with previous/next navigation, and download the workbook "
        "to continue later.\n"
        "- Count identical form/source/annotation, "
        "form/variety/annotation, or variety/annotation combinations and "
        "download the count tables as an Excel workbook."
    )

    st.subheader("Credits")
    st.write(
        "AIO was developed using AI-assisted coding in Visual Studio Code"
    )


def render_rtf_upload_page():
    st.title("Convert RTF files to Excel")
    st.write("Upload one or more RTF exports to create an Excel workbook.")

    uploaded_files = st.file_uploader(
        "RTF files",
        type=["rtf"],
        accept_multiple_files=True,
        key="rtf_uploads",
    )

    if st.button(
        "Convert to Excel",
        disabled=not uploaded_files,
        key="convert_rtf_files",
    ):
        try:
            with st.spinner("Converting uploaded files..."):
                workbook_bytes = convert_uploaded_files(uploaded_files)
        except (TypeError, ValueError, UnicodeDecodeError) as error:
            st.error(f"Could not convert the uploaded RTF files: {error}")
        else:
            st.session_state["converted_workbook_bytes"] = workbook_bytes
            st.session_state["converted_workbook_name"] = "converted_corpus.xlsx"
            st.success("Excel workbook created.")

    workbook_bytes = st.session_state.get("converted_workbook_bytes")
    if workbook_bytes:
        st.download_button(
            "Download converted workbook",
            data=workbook_bytes,
            file_name=st.session_state["converted_workbook_name"],
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="download_converted_workbook",
        )
        st.info("This workbook is also available on the annotation page.")


def read_sheet_rows(worksheet):
    header_values = next(
        worksheet.iter_rows(min_row=1, max_row=1, values_only=True),
        (),
    )
    header_values = list(header_values)
    while header_values and header_values[-1] is None:
        header_values.pop()

    if not header_values:
        raise ValueError("The selected worksheet has no header row.")

    headers = []
    for index, value in enumerate(header_values, start=1):
        if value is None or not str(value).strip():
            raise ValueError(f"Column {index} has an empty header.")
        headers.append(str(value).strip())

    normalized_headers = [header.casefold() for header in headers]
    if len(set(normalized_headers)) != len(headers):
        raise ValueError("Column names must be unique, ignoring letter case.")

    rows = []
    excel_row_numbers = []
    for row_number, values in enumerate(
        worksheet.iter_rows(
            min_row=2,
            max_row=worksheet.max_row,
            max_col=len(headers),
            values_only=True,
        ),
        start=2,
    ):
        if all(value is None or value == "" for value in values):
            continue
        rows.append(
            {
                header: "" if value is None else str(value)
                for header, value in zip(headers, values)
            }
        )
        excel_row_numbers.append(row_number)

    if not rows:
        raise ValueError("The selected worksheet has no data rows.")

    return headers, rows, excel_row_numbers


def read_annotation_configs(workbook):
    if ANNOTATION_CONFIG_SHEET not in workbook.sheetnames:
        return {}

    worksheet = workbook[ANNOTATION_CONFIG_SHEET]
    if (
        worksheet["A1"].value != ANNOTATION_CONFIG_MARKER
        or worksheet["A2"].value != "Worksheet"
        or worksheet["B2"].value != "Field"
        or worksheet["C2"].value != "Options"
    ):
        raise ValueError(
            f"The worksheet name {ANNOTATION_CONFIG_SHEET!r} is reserved "
            "for annotation settings."
        )

    configs = {}
    for sheet_name, field_name, options_json in worksheet.iter_rows(
        min_row=3,
        min_col=1,
        max_col=3,
        values_only=True,
    ):
        if sheet_name is None and field_name is None and options_json is None:
            continue
        if (
            not isinstance(sheet_name, str)
            or not sheet_name.strip()
            or not isinstance(field_name, str)
            or not field_name.strip()
        ):
            raise ValueError("Saved annotation settings are malformed.")
        if not isinstance(options_json, str):
            raise ValueError(f"Saved options for {field_name!r} are malformed.")

        try:
            options = json.loads(options_json)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Saved options for {field_name!r} are malformed."
            ) from error
        if (
            not isinstance(options, list)
            or not options
            or any(not isinstance(option, str) or not option.strip() for option in options)
            or len({option.casefold() for option in options}) != len(options)
        ):
            raise ValueError(f"Saved options for {field_name!r} are malformed.")

        sheet_config = configs.setdefault(sheet_name, [])
        if len(sheet_config) >= 20:
            raise ValueError(
                f"Too many saved annotation fields for worksheet {sheet_name!r}."
            )
        if any(
            field["name"].casefold() == field_name.casefold()
            for field in sheet_config
        ):
            raise ValueError(
                f"Saved annotation field {field_name!r} is duplicated."
            )
        sheet_config.append({"name": field_name, "options": options})

    return configs


def write_annotation_configs(workbook, configs):
    if ANNOTATION_CONFIG_SHEET in workbook.sheetnames:
        worksheet = workbook[ANNOTATION_CONFIG_SHEET]
        worksheet.delete_rows(1, worksheet.max_row)
    else:
        worksheet = workbook.create_sheet(ANNOTATION_CONFIG_SHEET)

    worksheet["A1"] = ANNOTATION_CONFIG_MARKER
    worksheet.append(["Worksheet", "Field", "Options"])
    for sheet_name, fields in configs.items():
        for field in fields:
            worksheet.append(
                [
                    sheet_name,
                    field["name"],
                    json.dumps(field["options"], ensure_ascii=False),
                ]
            )
    worksheet.sheet_state = "hidden"


def build_annotated_workbook(
    workbook_bytes,
    sheet_name,
    annotation_config,
    edited_rows,
    excel_row_numbers,
):
    if len(edited_rows) != len(excel_row_numbers):
        raise ValueError("Annotation rows do not match the source workbook rows.")

    workbook = load_workbook(BytesIO(workbook_bytes))
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f"Worksheet not found: {sheet_name}")
    worksheet = workbook[sheet_name]
    workbook_configs = read_annotation_configs(workbook)
    previous_fields = workbook_configs.get(sheet_name, [])
    previous_field_names = {
        field["name"].casefold()
        for field in previous_fields
    }

    existing_columns = {}
    for cell in worksheet[1]:
        if cell.value is not None:
            existing_columns[str(cell.value).strip().casefold()] = cell.column
    next_column = worksheet.max_column + 1

    for field in annotation_config:
        normalized_name = field["name"].casefold()
        existing_column = existing_columns.get(normalized_name)
        if existing_column is not None:
            if normalized_name not in previous_field_names:
                raise ValueError(
                    f"Column {field['name']!r} already exists and is not "
                    "a saved annotation field."
                )
            column_index = existing_column
        else:
            column_index = next_column
            next_column += 1
            existing_columns[normalized_name] = column_index

        header_cell = worksheet.cell(row=1, column=column_index)
        header_cell.value = field["name"]
        header_cell.font = Font(bold=True)
        max_width = max(
            len(field["name"]),
            *(len(option) for option in field["options"]),
        )
        worksheet.column_dimensions[header_cell.column_letter].width = min(
            max_width + 2,
            50,
        )

        for edited_row, excel_row_number in zip(edited_rows, excel_row_numbers):
            value = edited_row.get(field["name"], "")
            worksheet.cell(
                row=excel_row_number,
                column=column_index,
                value=value or None,
            )

    workbook_configs[sheet_name] = annotation_config
    write_annotation_configs(workbook, workbook_configs)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_annotation_page():
    st.title("Annotate an Excel workbook")
    st.write(
        "Use the latest conversion from the first page or upload an existing "
        "Excel workbook. Configure annotation columns and their dropdown values."
    )

    converted_bytes = st.session_state.get("converted_workbook_bytes")
    if converted_bytes:
        source_choice = st.radio(
            "Workbook source",
            ("Use latest RTF conversion", "Upload an Excel workbook"),
            horizontal=True,
            key="annotation_workbook_source",
        )
    else:
        source_choice = "Upload an Excel workbook"

    if source_choice == "Use latest RTF conversion":
        workbook_bytes = converted_bytes
        workbook_name = st.session_state.get(
            "converted_workbook_name",
            "converted_corpus.xlsx",
        )
    else:
        uploaded_workbook = st.file_uploader(
            "Excel workbook",
            type=["xlsx"],
            key="annotation_excel_upload",
        )
        if uploaded_workbook is None:
            st.info("Upload an .xlsx workbook to begin annotating.")
            return
        workbook_bytes = uploaded_workbook.getvalue()
        workbook_name = uploaded_workbook.name

    workbook_digest = hashlib.sha256(workbook_bytes).hexdigest()[:16]
    previous_source_digest = st.session_state.get(
        "latest_annotated_source_digest"
    )
    if previous_source_digest != workbook_digest:
        st.session_state.pop("latest_annotated_workbook_bytes", None)
        st.session_state.pop("latest_annotated_workbook_name", None)
        st.session_state["latest_annotated_source_digest"] = workbook_digest

    try:
        workbook = load_workbook(BytesIO(workbook_bytes))
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        st.error(f"Could not read the Excel workbook: {error}")
        return

    try:
        workbook_configs = read_annotation_configs(workbook)
    except ValueError as error:
        st.error(str(error))
        return

    visible_sheets = [
        worksheet.title
        for worksheet in workbook.worksheets
        if worksheet.sheet_state == "visible"
    ]
    if not visible_sheets:
        st.error("The workbook has no visible worksheets to annotate.")
        return

    sheet_name = st.selectbox(
        "Worksheet",
        visible_sheets,
        key=f"annotation_sheet_{workbook_digest}",
    )
    worksheet = workbook[sheet_name]
    try:
        headers, rows, excel_row_numbers = read_sheet_rows(worksheet)
    except ValueError as error:
        st.error(str(error))
        return

    saved_annotation_config = workbook_configs.get(sheet_name, [])
    header_names = {header.casefold() for header in headers}
    missing_saved_fields = [
        field["name"]
        for field in saved_annotation_config
        if field["name"].casefold() not in header_names
    ]
    if missing_saved_fields:
        st.error(
            "Saved annotation columns are missing from the worksheet: "
            + ", ".join(missing_saved_fields)
        )
        return

    st.caption(f"{len(rows)} rows loaded from “{sheet_name}”.")
    st.subheader("Configure annotation fields")

    sheet_digest = hashlib.sha256(sheet_name.encode("utf-8")).hexdigest()[:8]
    config_key = f"annotation_config_{workbook_digest}_{sheet_digest}"
    field_count_key = f"annotation_field_count_{workbook_digest}_{sheet_digest}"
    if config_key not in st.session_state and saved_annotation_config:
        st.session_state[config_key] = saved_annotation_config
    existing_config = st.session_state.get(config_key, [])
    st.session_state.setdefault(
        field_count_key,
        max(1, len(existing_config)),
    )
    field_count = st.number_input(
        "Number of annotation columns",
        min_value=1,
        max_value=20,
        step=1,
        key=field_count_key,
    )

    if saved_annotation_config:
        st.info(
            "Saved annotation settings and values were found in this workbook. "
            "Reapply the setup only if you want to change it."
        )
        if len(saved_annotation_config) > 20:
            st.error("This workbook has more than 20 annotation columns.")
            return

    for index in range(int(field_count)):
        name_key = f"annotation_name_{workbook_digest}_{sheet_digest}_{index}"
        options_key = (
            f"annotation_options_{workbook_digest}_{sheet_digest}_{index}"
        )
        if name_key not in st.session_state:
            st.session_state[name_key] = (
                existing_config[index]["name"]
                if index < len(existing_config)
                else ""
            )
        if options_key not in st.session_state:
            st.session_state[options_key] = (
                "\n".join(existing_config[index]["options"])
                if index < len(existing_config)
                else ""
            )

        name_column, options_column = st.columns([1, 2])
        with name_column:
            st.text_input(
                f"Column {index + 1} name",
                key=name_key,
            )
        with options_column:
            st.text_area(
                f"Dropdown values for column {index + 1} (one per line)",
                key=options_key,
                height=100,
            )

    if st.button(
        "Apply annotation setup",
        key=f"apply_annotation_config_{workbook_digest}_{sheet_digest}",
    ):
        st.session_state.pop(config_key, None)
        candidate_config = []
        errors = []
        names_seen = set()
        saved_annotation_names = {
            field["name"].casefold()
            for field in saved_annotation_config
        }
        source_header_names = header_names - saved_annotation_names

        for index in range(int(field_count)):
            name_key = (
                f"annotation_name_{workbook_digest}_{sheet_digest}_{index}"
            )
            options_key = (
                f"annotation_options_{workbook_digest}_{sheet_digest}_{index}"
            )
            name = st.session_state.get(name_key, "").strip()
            options = [
                value.strip()
                for value in st.session_state.get(options_key, "").splitlines()
                if value.strip()
            ]

            if not name:
                errors.append(f"Column {index + 1} needs a name.")
                continue
            normalized_name = name.casefold()
            if normalized_name in source_header_names:
                errors.append(f"“{name}” already exists in the workbook.")
            if normalized_name in names_seen:
                errors.append(f"“{name}” is listed more than once.")
            names_seen.add(normalized_name)

            if not options:
                errors.append(f"Add at least one dropdown value for “{name}”.")
            if len({option.casefold() for option in options}) != len(options):
                errors.append(f"Dropdown values for “{name}” must be unique.")

            candidate_config.append({"name": name, "options": options})

        if errors:
            st.error(" ".join(errors))
        else:
            st.session_state[config_key] = candidate_config
            st.success("Annotation setup applied.")

    annotation_config = st.session_state.get(config_key)
    if not annotation_config:
        st.info("Set up and apply at least one annotation column to continue.")
        return

    config_digest = hashlib.sha256(
        repr(annotation_config).encode("utf-8")
    ).hexdigest()[:12]

    item_index_key = f"annotation_item_{workbook_digest}_{sheet_digest}"
    annotation_values_key = (
        f"annotation_values_{workbook_digest}_{sheet_digest}"
    )
    annotation_values = st.session_state.setdefault(annotation_values_key, {})
    st.session_state.setdefault(item_index_key, 0)
    if st.session_state[item_index_key] >= len(rows):
        st.session_state[item_index_key] = len(rows) - 1
    item_index = st.session_state[item_index_key]

    previous_column, progress_column, next_column = st.columns([1, 2, 1])
    with previous_column:
        if st.button(
            "← Previous",
            disabled=item_index == 0,
            key=f"annotation_previous_{workbook_digest}_{sheet_digest}",
        ):
            st.session_state[item_index_key] = item_index - 1
            st.rerun()
    with progress_column:
        st.markdown(f"**Item {item_index + 1} of {len(rows)}**")
    with next_column:
        if st.button(
            "Next →",
            disabled=item_index == len(rows) - 1,
            key=f"annotation_next_{workbook_digest}_{sheet_digest}",
        ):
            st.session_state[item_index_key] = item_index + 1
            st.rerun()

    current_row = rows[item_index]
    id_value = current_row.get("ID") or item_index + 1
    source_value = current_row.get("Source", "")
    highlighted_context = current_row.get("Highlighted Context", "")
    if not highlighted_context:
        highlighted_context = current_row.get("Context", "")
        form = current_row.get("Form", "")
        if form:
            highlighted_context = highlighted_context.replace(
                form,
                f"**{form}**",
            )

    id_column, source_column = st.columns([1, 3])
    with id_column:
        st.write("ID")
        st.write(id_value)
    with source_column:
        st.write("Source")
        st.write(source_value or "—")
    st.markdown("**Context**")
    st.markdown(highlighted_context or "—")

    st.subheader("Annotations")
    for field in annotation_config:
        value_key = (
            f"annotation_value_{workbook_digest}_{sheet_digest}_"
            f"{item_index}_{field['name']}"
        )
        current_value = annotation_values.get(
            value_key,
            st.session_state.get(
                value_key,
                current_row.get(field["name"], ""),
            ),
        )
        options = ["", *field["options"]]
        if current_value and current_value not in options:
            options.append(current_value)
        st.session_state.setdefault(value_key, current_value)
        st.selectbox(
            field["name"],
            options,
            key=value_key,
        )
        annotation_values[value_key] = st.session_state[value_key]

    edited_rows = []
    for row_index, row in enumerate(rows):
        edited_row = {}
        for field in annotation_config:
            value_key = (
                f"annotation_value_{workbook_digest}_{sheet_digest}_"
                f"{row_index}_{field['name']}"
            )
            edited_row[field["name"]] = annotation_values.get(
                value_key,
                row.get(field["name"], ""),
            )
        edited_rows.append(edited_row)

    try:
        annotated_bytes = build_annotated_workbook(
            workbook_bytes,
            sheet_name,
            annotation_config,
            edited_rows,
            excel_row_numbers,
        )
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        st.error(f"Could not prepare the annotated workbook: {error}")
        return

    output_name = f"{Path(workbook_name).stem}_annotated.xlsx"
    st.session_state["latest_annotated_workbook_bytes"] = annotated_bytes
    st.session_state["latest_annotated_workbook_name"] = output_name
    st.download_button(
        "Download annotated workbook",
        data=annotated_bytes,
        file_name=output_name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=(
            f"download_annotated_{workbook_digest}_{sheet_digest}_"
            f"{config_digest}"
        ),
    )


def render_counting_page():
    st.title("Count annotated combinations")
    st.write(
        "Count identical combinations of form, source, variety, and "
        "annotation values."
    )

    latest_workbook = st.session_state.get(
        "latest_annotated_workbook_bytes"
    )
    if latest_workbook:
        workbook_source = st.radio(
            "Workbook source",
            (
                "Use latest workbook from Excel annotation",
                "Upload an annotated workbook",
            ),
            horizontal=True,
            key="counting_workbook_source",
        )
    else:
        workbook_source = "Upload an annotated workbook"

    if workbook_source == "Use latest workbook from Excel annotation":
        workbook_bytes = latest_workbook
        workbook_name = st.session_state.get(
            "latest_annotated_workbook_name",
            "annotated_workbook.xlsx",
        )
    else:
        uploaded_workbook = st.file_uploader(
            "Annotated Excel workbook",
            type=["xlsx"],
            key="counting_excel_upload",
        )
        if uploaded_workbook is None:
            st.info("Upload an annotated .xlsx workbook to count.")
            return
        workbook_bytes = uploaded_workbook.getvalue()
        workbook_name = uploaded_workbook.name

    workbook_digest = hashlib.sha256(workbook_bytes).hexdigest()[:16]
    try:
        workbook = load_workbook(BytesIO(workbook_bytes), read_only=True)
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        st.error(f"Could not read the Excel workbook: {error}")
        return

    try:
        workbook_configs = read_annotation_configs(workbook)
    except ValueError as error:
        st.error(str(error))
        return

    visible_sheets = [
        worksheet.title
        for worksheet in workbook.worksheets
        if worksheet.sheet_state == "visible"
    ]
    if not visible_sheets:
        st.error("The workbook has no visible worksheets to count.")
        return

    sheet_name = st.selectbox(
        "Worksheet",
        visible_sheets,
        key=f"counting_sheet_{workbook_digest}",
    )
    try:
        headers, rows, _ = read_sheet_rows(workbook[sheet_name])
    except ValueError as error:
        st.error(str(error))
        return

    saved_annotation_fields = [
        field["name"]
        for field in workbook_configs.get(sheet_name, [])
    ]
    if saved_annotation_fields:
        missing_fields = [
            field
            for field in saved_annotation_fields
            if field not in headers
        ]
        if missing_fields:
            st.error(
                "Saved annotation columns are missing from the worksheet: "
                + ", ".join(missing_fields)
            )
            return
        annotation_fields = saved_annotation_fields
    else:
        base_columns = {column.casefold() for column in COLUMNS}
        annotation_fields = [
            header
            for header in headers
            if header.casefold() not in base_columns
        ]

    if not annotation_fields:
        st.error(
            "No annotation columns were found. Annotate the worksheet first "
            "or add at least one annotation column."
        )
        return

    sheet_digest = hashlib.sha256(sheet_name.encode("utf-8")).hexdigest()[:8]
    selected_annotation_fields = st.multiselect(
        "Annotation columns to combine",
        annotation_fields,
        default=annotation_fields,
        key=f"counting_fields_{workbook_digest}_{sheet_digest}",
    )
    selected_count_types = st.multiselect(
        "Combination counts",
        list(COUNT_GROUP_FIELDS),
        default=list(COUNT_GROUP_FIELDS),
        key=f"counting_types_{workbook_digest}_{sheet_digest}",
    )
    st.caption(
        "Missing values are counted together as “(blank)”. "
        "Completely empty worksheet rows are ignored."
    )

    if not selected_count_types:
        st.info("Select at least one combination count.")
        return

    try:
        count_tables = count_annotation_combinations(
            rows,
            selected_annotation_fields,
            selected_count_types,
        )
        count_workbook = write_count_workbook(count_tables)
    except (OSError, ValueError) as error:
        st.error(f"Could not create the count tables: {error}")
        return

    st.caption(f"{len(rows)} data rows counted from “{sheet_name}”.")
    for count_type, table in count_tables.items():
        st.subheader(count_type)
        st.caption(f"{len(table)} unique combinations")
        st.dataframe(table, hide_index=True, use_container_width=True)

    output_name = f"{Path(workbook_name).stem}_counts.xlsx"
    st.download_button(
        "Download count tables",
        data=count_workbook,
        file_name=output_name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"download_count_tables_{workbook_digest}_{sheet_digest}",
    )


st.set_page_config(
    page_title="Old Italian Annotation Tool",
    page_icon="📚",
    layout="wide",
)

navigation = st.navigation(
    [
        st.Page(
            render_home_page,
            title="Home",
            icon="🏠",
        ),
        st.Page(
            render_rtf_upload_page,
            title="RTF to Excel",
            icon="📄",
        ),
        st.Page(
            render_annotation_page,
            title="Excel annotation",
            icon="📝",
        ),
        st.Page(
            render_counting_page,
            title="Count annotations",
            icon="🔢",
        ),
    ]
)
navigation.run()
