# Old Italian Annotation Tool

A Streamlit app for converting OVI RTF exports to Excel and annotating corpus
workbooks one record at a time.

## Features

- Upload one or more RTF exports and download a combined Excel workbook.
- Upload an existing `.xlsx` workbook, configure annotation columns and
  dropdown values, and annotate each record with previous/next navigation.
- Download the annotated workbook and re-upload it later to continue.
- Count identical form/source/annotation, form/variety/annotation, or
  variety/annotation combinations from an annotated worksheet, then download
  the count tables as an Excel workbook.

Annotation progress is carried in the downloaded workbook; the app does not
use a persistent database.

## Run locally

Use Python 3.14 (the version used for local validation), then install the
dependencies and start the app:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run db_streamlit_app_AIO.py
```

The app opens at the local URL printed by Streamlit.

Run the tests with:

```bash
python -m unittest discover -v
```

## Project layout

- `db_streamlit_app_AIO.py` — Streamlit pages and annotation workflow.
- `annotation_counting_AIO.py` — annotation-combination counting and Excel
  export.
- `rtf2excel_AIO.py` — public converter entry point kept stable for the app.
- `rtf_reader_AIO.py` — RTF decoding and segment extraction.
- `corpus_parser_AIO.py` — source, entry, and metadata parsing.
- `variety_AIO.py` — variety abbreviations and recognition.
- `excel_export_AIO.py` — Excel workbook generation.
- `test_*.py` — parser and annotation-counting tests.

## Deploy on Streamlit Community Cloud

1. Push the project source to a GitHub repository. The root
   `requirements.txt` contains the app's pinned Python dependencies.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app
   and select the repository, branch, and `db_streamlit_app_AIO.py` as the
   entrypoint.
3. In **Advanced settings**, choose Python 3.14 to match the locally tested
   version. Community Cloud otherwise defaults to Python 3.12.
4. No app secrets are currently required.

The app processes user uploads on the server while the session is active and
does not use a persistent database. Do not upload sensitive files. The project
`.gitignore` excludes local RTF/DOCX source data, Excel workbooks, virtual
environments, and local secrets; review the files selected for GitHub before
publishing.
