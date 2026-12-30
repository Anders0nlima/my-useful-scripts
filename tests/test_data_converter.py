import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "python" / "data_converter.py"


class DataConverterTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.directory = Path(self.tempdir.name)

    def convert(self, source, destination, *options):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                "--input",
                str(source),
                "--output",
                str(destination),
                *options,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_csv_to_json_handles_quoted_unicode_and_types(self):
        source = self.directory / "input.csv"
        destination = self.directory / "output.json"
        with source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["name", "count", "rate", "active", "disabled", "empty", "code"])
            writer.writerow(['東京, "north"\nsecond line', "42", "3.5", "true", "false", "null", "007"])

        result = self.convert(source, destination, "--indent", "4")

        self.assertEqual(result.returncode, 0, result.stderr)
        text = destination.read_text(encoding="utf-8")
        self.assertIn('\n    {', text)
        rows = json.loads(text)
        self.assertEqual(
            rows,
            [{
                "name": '東京, "north"\nsecond line',
                "count": 42,
                "rate": 3.5,
                "active": True,
                "disabled": False,
                "empty": None,
                "code": "007",
            }],
        )
        for key, expected_type in (
            ("count", int),
            ("rate", float),
            ("active", bool),
            ("disabled", bool),
            ("empty", type(None)),
            ("code", str),
        ):
            with self.subTest(key=key):
                self.assertIs(type(rows[0][key]), expected_type)

    def test_json_csv_json_preserves_strings_that_look_like_values(self):
        source = self.directory / "input.json"
        intermediate = self.directory / "middle.csv"
        destination = self.directory / "output.json"
        rows = [
            {"id": "123", "flag": "true", "label": 'a, "b"\n京都'},
            {"id": "007", "flag": "false", "label": "plain"},
        ]
        source.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

        result = self.convert(source, intermediate)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.convert(intermediate, destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(destination.read_text(encoding="utf-8")), rows)

    def test_rejects_ragged_csv(self):
        for contents in ("a,b\n1\n", "a,b\n1,2,3\n"):
            with self.subTest(contents=contents):
                source = self.directory / "input.csv"
                destination = self.directory / "output.json"
                source.write_text(contents, encoding="utf-8")
                result = self.convert(source, destination)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(destination.exists())

    def test_rejects_duplicate_csv_headers(self):
        source = self.directory / "input.csv"
        destination = self.directory / "output.json"
        source.write_text("name,name\nfirst,second\n", encoding="utf-8")

        result = self.convert(source, destination)

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(destination.exists())

    def test_rejects_non_list_json(self):
        source = self.directory / "input.json"
        destination = self.directory / "output.csv"
        source.write_text('{"name": "sample"}', encoding="utf-8")

        result = self.convert(source, destination)

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(destination.exists())

    def test_does_not_overwrite_existing_output(self):
        source = self.directory / "input.csv"
        destination = self.directory / "output.json"
        source.write_text("name\nexample\n", encoding="utf-8")
        destination.write_text("existing content", encoding="utf-8")

        result = self.convert(source, destination)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(destination.read_text(encoding="utf-8"), "existing content")


if __name__ == "__main__":
    unittest.main()
