from corpus_parser_AIO import (
    SOURCE_PATTERN,
    Segment,
    clean,
    extract_date,
    find_source_start,
    get_source,
    highlight_form,
    is_entry_number,
    is_source,
    parse_legacy_source,
    parse_segments,
    parse_uploaded_files,
    quality_check,
    read_rtf,
    split_place,
)
from excel_export_AIO import COLUMNS, write_excel
from variety_AIO import VARIETY_ABBREVIATIONS, extract_variety


def convert_uploaded_files(uploaded_files):
    return write_excel(parse_uploaded_files(uploaded_files))
