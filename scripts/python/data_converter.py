#!/usr/bin/env python3
"""Convert UTF-8 CSV files and JSON arrays of records using the standard library.

    python scripts/python/data_converter.py --input data.csv --output data.json --indent 4
    python scripts/python/data_converter.py --input data.json --output data.csv

CSV headers must be unique. JSON objects must have the same nonempty set of
keys. CSV cells that are valid JSON values are decoded; other text (including
IDs like 007) stays text. On export, ambiguous strings such as "true" retain
their JSON quotation marks inside the CSV field so they round-trip as strings.
"""

import argparse
import csv
import json
from pathlib import Path


def decode_cell(value):
    if not value or value.strip() != value:
        return value
    try:
        decoded = json.loads(value)
        # Do not interpret non-standard constants or overflow as JSON numbers.
        json.dumps(decoded, allow_nan=False)
        return decoded
    except ValueError:
        return value


def encode_cell(value):
    if isinstance(value, str) and decode_cell(value) == value:
        return value
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def read_csv(stream):
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if not header or any(not key.strip() for key in header) or len(set(header)) != len(header):
        raise ValueError("CSV requires a header with unique, nonempty names")
    records = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f"CSV line {reader.line_num}: expected {len(header)} fields, got {len(row)}")
        records.append(dict(zip(header, map(decode_cell, row))))
    return records


def csv_rows(records):
    if not isinstance(records, list) or not records or not isinstance(records[0], dict):
        raise ValueError("Expected a nonempty JSON array of objects")
    header = list(records[0])
    if not header or any(not key.strip() for key in header):
        raise ValueError("CSV output requires nonempty column names")
    rows = [header]
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict) or record.keys() != records[0].keys():
            raise ValueError(f"JSON record {index} must have the same keys as record 1")
        rows.append([encode_cell(record[key]) for key in header])
    return rows


def convert(source, destination, indent):
    pair = source.suffix.lower(), destination.suffix.lower()
    with source.open(encoding="utf-8-sig", newline="") as stream:
        if pair == (".csv", ".json"):
            records = read_csv(stream)
        elif pair == (".json", ".csv"):
            rows = csv_rows(json.load(stream))
        else:
            raise ValueError("Use .csv input with .json output, or .json input with .csv output")

    with destination.open("x", encoding="utf-8", newline="") as stream:
        if pair[0] == ".csv":
            json.dump(records, stream, indent=indent, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        else:
            csv.writer(stream).writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Convert CSV to JSON or JSON to CSV.")
    parser.add_argument("--input", required=True, type=Path, help="Source .csv or .json file")
    parser.add_argument("--output", required=True, type=Path, help="New file in the other format")
    parser.add_argument("--indent", type=int, default=2, help="Spaces per JSON level (default: 2)")
    args = parser.parse_args()
    if not 0 <= args.indent <= 16:
        parser.error("--indent must be between 0 and 16")
    try:
        convert(args.input, args.output, args.indent)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
