"""Test parsing of raw Stage 1 input records."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    build_step1_raw_input_dataframe,
)


class Step1RawParserTests(unittest.TestCase):
    def test_unparseable_numeric_field_is_rejected_without_aborting_file(self) -> None:
        with tempfile.TemporaryDirectory(prefix="step1-raw-parser-") as temp:
            source = Path(temp) / "input.dat"
            rejected = Path(temp) / "rejected.txt"
            source.write_text("2026 10 21 12 0 0 1 invalid\n", encoding="utf-8")

            dataframe, read_lines, written_lines = build_step1_raw_input_dataframe(
                source,
                rejected,
                expected_columns=8,
            )

            self.assertTrue(dataframe.empty)
            self.assertEqual(read_lines, 1)
            self.assertEqual(written_lines, 0)
            self.assertIn("Line 1 (Malformed numeric data)", rejected.read_text(encoding="utf-8"))


    def test_acquisition_type_is_validated_before_narrowing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="step1-raw-parser-") as temp:
            source = Path(temp) / "input.dat"
            rejected = Path(temp) / "rejected.txt"
            types = ["1", "1.4", "257", "258", "nan", "inf", "2", "3"]
            source.write_text(
                "".join(f"2026 10 21 12 0 0 {code} 10\n" for code in types),
                encoding="utf-8",
            )
            frame, read_lines, written_lines = build_step1_raw_input_dataframe(
                source, rejected, expected_columns=8
            )
            self.assertEqual(read_lines, 8)
            self.assertEqual(written_lines, 3)
            self.assertEqual(frame["column_6"].tolist(), [1, 2, 3])
            self.assertEqual(frame["event_id"].tolist(), [1, 7, 8])
            self.assertEqual(rejected.read_text().count("Invalid acquisition type"), 5)


if __name__ == "__main__":
    unittest.main()
