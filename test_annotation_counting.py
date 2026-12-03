import unittest
from io import BytesIO

from openpyxl import load_workbook

from annotation_counting_AIO import (
    count_annotation_combinations,
    write_count_workbook,
)


class AnnotationCountingTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "Form": "avere",
                "Source": "Source A",
                "Variety": "toscano",
                "Lemma": "lemma 1",
                "Significato": "meaning 1",
            },
            {
                "Form": "avere",
                "Source": "Source A",
                "Variety": "toscano",
                "Lemma": "lemma 1",
                "Significato": "meaning 1",
            },
            {
                "Form": "avere",
                "Source": "Source A",
                "Variety": "toscano",
                "Lemma": "lemma 1",
                "Significato": "meaning 2",
            },
            {
                "Form": "avere",
                "Source": "Source B",
                "Variety": None,
                "Lemma": None,
                "Significato": "meaning 2",
            },
        ]

    def test_counts_combinations_of_multiple_annotations_and_blanks(self):
        results = count_annotation_combinations(
            self.rows,
            ["Lemma", "Significato"],
            [
                "Form + Source + Annotation",
                "Form + Variety + Annotation",
                "Variety + Annotation",
            ],
        )

        source_counts = {
            (row["Source"], row["Lemma"], row["Significato"]): row["Count"]
            for row in results["Form + Source + Annotation"]
        }
        self.assertEqual(
            source_counts[("Source A", "lemma 1", "meaning 1")],
            2,
        )
        self.assertEqual(
            source_counts[("Source A", "lemma 1", "meaning 2")],
            1,
        )
        self.assertEqual(
            source_counts[("Source B", "(blank)", "meaning 2")],
            1,
        )

        variety_counts = {
            (row["Variety"], row["Lemma"], row["Significato"]): row["Count"]
            for row in results["Variety + Annotation"]
        }
        self.assertEqual(
            variety_counts[("toscano", "lemma 1", "meaning 1")],
            2,
        )
        self.assertEqual(
            variety_counts[("(blank)", "(blank)", "meaning 2")],
            1,
        )

    def test_count_tables_export_to_separate_worksheets(self):
        count_tables = count_annotation_combinations(
            self.rows,
            ["Lemma", "Significato"],
            [
                "Form + Source + Annotation",
                "Form + Variety + Annotation",
                "Variety + Annotation",
            ],
        )

        workbook = load_workbook(
            BytesIO(write_count_workbook(count_tables)),
            read_only=True,
            data_only=True,
        )

        self.assertEqual(
            workbook.sheetnames,
            ["Form_Source", "Form_Variety", "Variety"],
        )
        self.assertEqual(
            next(workbook["Variety"].iter_rows(values_only=True))[0],
            "Variety",
        )


if __name__ == "__main__":
    unittest.main()
