from pathlib import Path
import re


class Segment:
    def __init__(self, text, bold=False):
        self.text = text
        self.bold = bold


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def read_rtf_segments(source):
    if isinstance(source, (str, Path)):
        raw = Path(source).read_text(encoding="latin1")
    else:
        raw = source.getvalue() if hasattr(source, "getvalue") else source.read()
        if isinstance(raw, bytes):
            raw = raw.decode("latin1")
        elif not isinstance(raw, str):
            raise TypeError("RTF input must provide text or bytes.")

    segments = []
    bold = False
    buffer = []
    format_stack = []

    def flush():
        nonlocal buffer
        if buffer:
            text = "".join(buffer)
            if text.strip():
                segments.append(Segment(text, bold))
            buffer = []

    index = 0
    while index < len(raw):
        char = raw[index]

        if char == "\\":
            index += 1
            if index < len(raw) and raw[index] == "'":
                index += 1
                hexcode = raw[index : index + 2]
                try:
                    decoded_char = bytes.fromhex(hexcode).decode("cp1252")
                    buffer.append(decoded_char)
                except Exception:
                    pass
                index += 2
                continue

            command = ""
            while index < len(raw) and raw[index].isalpha():
                command += raw[index]
                index += 1

            number = ""
            while index < len(raw) and (raw[index].isdigit() or raw[index] == "-"):
                number += raw[index]
                index += 1

            if command == "b":
                new_bold = number != "0"
                if new_bold != bold:
                    flush()
                    bold = new_bold
                continue
            elif command == "par":
                buffer.append("\n")

            continue

        if char == "{":
            format_stack.append(bold)
            index += 1
        elif char == "}":
            flush()
            if format_stack:
                bold = format_stack.pop()
            index += 1
        else:
            buffer.append(char)
            index += 1

    flush()

    merged_segments = []
    for segment in segments:
        if (
            merged_segments
            and merged_segments[-1].bold == segment.bold
            and "\n" not in merged_segments[-1].text
            and "\n" not in segment.text
        ):
            merged_segments[-1].text += segment.text
        else:
            merged_segments.append(segment)

    return merged_segments
