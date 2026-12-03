import unittest

from corpus_parser_AIO import parse_legacy_source, parse_segments
from rtf_reader_AIO import Segment
from variety_AIO import extract_variety


class MetadataParsingTests(unittest.TestCase):
    def test_source_entry_number_does_not_hide_variety(self):
        records = parse_segments(
            [
                Segment("Guittone, Lettere in prosa, a. 1294 (tosc.) 3)", True),
                Segment("Abadesse", True),
                Segment("E donne religiose.", False),
            ]
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["Source"],
            "Guittone, Lettere in prosa, a. 1294 (tosc.)",
        )
        self.assertEqual(records[0]["Variety"], "toscano")

    def test_compound_variety_annotation_is_expanded(self):
        self.assertEqual(
            extract_variety("A. Pucci, Apollonio (fior.>tosc.or.-merid.)"),
            "fiorentino > toscano orientale - meridionale",
        )

    def test_variety_is_recognized_from_source_name(self):
        source_varieties = (
            ("Doc. venez., 1282", "veneziano"),
            ("Doc. sen., 1299 (3)", "senese"),
            ("Lett. prat., 1407", "pratese"),
            ("Parafr. pav. del Neminem laedi, 1342", "pavese"),
        )
        for source, variety in source_varieties:
            with self.subTest(source=source):
                records = parse_segments(
                    [
                        Segment(source, True),
                        Segment("1)", True),
                        Segment("Abadesse", True),
                        Segment("Test context.", False),
                    ]
                )

                self.assertEqual(len(records), 1)
                self.assertEqual(records[0]["Variety"], variety)

    def test_source_with_roman_date_and_entry_number_is_recognized(self):
        records = parse_segments(
            [
                Segment(
                    "Conti morali (ed. Segre), XIII ex. (sen.) 28)",
                    True,
                ),
                Segment("Abadessa", True),
                Segment("Test context.", False),
            ]
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["Source"],
            "Conti morali (ed. Segre), XIII ex. (sen.)",
        )
        self.assertEqual(records[0]["Variety"], "senese")

    def test_quality_index_recognizes_supported_codes_and_is_optional(self):
        for quality_index in ("TS", "TPC", "TPL"):
            with self.subTest(quality_index=quality_index):
                result = parse_legacy_source(
                    "# [] % Zucchero, Santà, 1310 (fior.): "
                    f"{quality_index}"
                )
                self.assertEqual(result[2], quality_index)

        without_quality_index = parse_legacy_source(
            "# [] % Zucchero, Santà, 1310 (fior.)"
        )
        self.assertEqual(without_quality_index[2], "")


if __name__ == "__main__":
    unittest.main()
