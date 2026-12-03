from pathlib import Path
import re

from rtf_reader_AIO import Segment, clean, read_rtf_segments
from variety_AIO import extract_variety


SOURCE_PATTERN = re.compile(r"^(.+)\s+\d+\)$")


def is_source(text):
    return bool(SOURCE_PATTERN.match(clean(text)))


def is_entry_number(text):
    return bool(re.match(r"^\d+\)$", clean(text)))


def find_source_start(segments):
    for index, segment in enumerate(segments):
        for line in segment.text.splitlines():
            text = line.strip()
            if parse_legacy_source(text):
                return index
            if segment.bold and text and not is_entry_number(text):
                return index
    return -1


def get_source(text):
    match = SOURCE_PATTERN.match(clean(text))
    return match.group(1) if match else None


def read_rtf(source):
    merged_segments = read_rtf_segments(source)
    start_index = find_source_start(merged_segments)
    if start_index != -1:
        return [
            Segment(segment.text.strip(), segment.bold)
            for segment in merged_segments[start_index:]
        ]
    return []


def split_place(text):
    pattern = r"(.+?pag\.\s*\d+,\s*riga\s*\d+)(.*)"
    match = re.search(pattern, text, flags=re.I | re.S)

    if match:
        place = clean(match.group(1)).lstrip("-").strip()
        context = clean(match.group(2))
        return place, context

    return "", clean(text)


def extract_date(source):
    if not source:
        return ""
    match = re.search(r"\b\d{4}(?:-\d{2,4})?\b", source)
    if match:
        return match.group(0)

    match = re.search(
        r"\b[IVXLCDM]+\s+(?:sm|pm|in|u\.q|q|m)\.",
        source,
        flags=re.I,
    )
    if match:
        return match.group(0)

    match = re.search(r"\b[IVXLCDM]+\b(?=\s*\()", source, flags=re.I)
    return match.group(0) if match else ""


def highlight_form(context, form):
    if not context or not form:
        return context
    return context.replace(form, f"**{form}**")


def parse_legacy_source(text):
    match = re.match(r"\s*#?\s*\[\]\s*%\s*(.+)", text)
    if not match:
        return None

    citation = match.group(1).strip()
    quality_match = re.search(
        r":\s*(TS|TPC|TPL)\s*$",
        citation,
        flags=re.I,
    )
    quality_index = quality_match.group(1).upper() if quality_match else ""
    if quality_match:
        citation = citation[:quality_match.start()].rstrip(": ")
    citation = re.sub(r"^[A-Z]+\d*\s+", "", citation)
    source = re.split(
        r",\s*(?=(?:Pt\.?\s*\d|cap\.?\s*\d|pag\.?\s*\d|\[?L\.?\s*\d|vol\.?\s*\d|c\.\s*\d|(?:[IVXLCDM]+,\s*)?ott\.\s*\d|Appendice|\d+$))",
        citation,
        maxsplit=1,
        flags=re.I,
    )[0]
    source = re.sub(r",\s*\d+\.\d+$", "", source)
    source = re.sub(r",\s*(?:\d+|Appendice)$", "", source, flags=re.I)
    place_match = re.search(r"\bpag\.\s*\d+(?:\.\d+)?", citation, flags=re.I)
    place = place_match.group(0) if place_match else ""
    return source, place, quality_index


def parse_segments(segments, start_id=1):
    records = []
    current_source = None
    current_place = ""
    current_quality_index = ""
    current_parts = []
    current_form = None
    entry_id = start_id
    skip_page_text = False

    def finish_entry():
        nonlocal entry_id, current_parts, current_form
        if not current_parts:
            return

        fulltext = clean(" ".join(current_parts))
        place, context = split_place(fulltext)

        records.append(
            {
                "ID": entry_id,
                "Form": current_form or "",
                "Context": context,
                "Highlighted Context": highlight_form(context, current_form),
                "Source": current_source or "",
                "Place": place or current_place,
                "Variety": extract_variety(current_source),
                "Dating": extract_date(current_source),
                "Quality index": current_quality_index,
            }
        )

        entry_id += 1
        current_parts = []
        current_form = None

    for segment in segments:
        for line in segment.text.splitlines():
            text = line.strip()
            if not text:
                continue

            legacy_source = parse_legacy_source(text)
            if legacy_source:
                finish_entry()
                current_source, current_place, current_quality_index = legacy_source
                skip_page_text = False
                continue

            if text == "===":
                finish_entry()
                skip_page_text = True
                continue

            if skip_page_text:
                continue

            if segment.bold and is_entry_number(text):
                finish_entry()
                current_place = ""
                continue

            if segment.bold and (extract_date(text) or is_source(text)):
                finish_entry()
                current_source = get_source(text) or clean(text)
                current_place = ""
                current_quality_index = ""
                continue

            if segment.bold:
                form = clean(text)
                if current_form is not None:
                    print("WARNING: multiple forms in one entry:", form)
                current_form = form
                current_parts.append(text)
                continue

            current_parts.append(text)

    finish_entry()
    return records


def parse_uploaded_files(uploaded_files):
    records = []
    next_id = 1

    for uploaded_file in uploaded_files:
        filename = getattr(uploaded_file, "name", "")
        if not filename:
            raise ValueError("Each uploaded RTF file must have a filename.")
        if Path(filename).suffix.lower() != ".rtf":
            raise ValueError(f"Expected an RTF file, got: {filename}")

        file_records = parse_segments(read_rtf(uploaded_file), start_id=next_id)
        for record in file_records:
            record["File"] = filename

        records.extend(file_records)
        next_id += len(file_records)

    return records


def quality_check(records, files):
    print("\nCorpus Quality Check")
    print("-------------------------")
    print("RTF files processed:", len(files))
    print("Entries total:", len(records))

    with_form = sum(1 for record in records if record.get("Form"))
    print("Entries with form:", with_form)
    print("Entries without form:", len(records) - with_form)

    without_place = [record for record in records if not record.get("Place")]
    print("Entries without place:", len(without_place))

    sources = {record.get("Source") for record in records if record.get("Source")}
    print("Sources identified:", len(sources))
    print()
