"""A basic Python script that scans the CSV files in your local Eureka repo and builds a report.

For each column name found across all files, it shows how many files use that column,
how many non-empty values it contains, how many distinct values exist,
the length of the longest value,
and whether it uses the multi-value delimiter.

Also writes a JSON index mapping each field to the files that use it.
"""

import argparse
import csv
import json
import sys
from dataclasses import dataclass, field
from io import TextIOWrapper
from pathlib import Path

import chardet

# Constants - change as needed
SCAN_DIRS = {"checked_out", "in_progress", "done", "metadata_reload"}
DELIM = "|~|"


# Input
def get_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Returns the command-line arguments for this program.

    :return argparse.Namespace: The parsed CLI arguments.
    """
    parser = argparse.ArgumentParser(
        description="Scan CSV files in a local Eureka repo and build a metadata fields report."
    )
    parser.add_argument(
        "--repo_path",
        help="Path to your local Eureka repo.",
        required=True,
        type=str,
    )
    return parser.parse_args(argv)


def resolve_root(args: argparse.Namespace) -> Path:
    """Resolves and validates the repo path from the parsed CLI arguments.

    Raises SystemExit with a clear message if the path does not exist or is not a directory.
    """
    root = Path(args.repo_path).resolve()
    if not root.exists():
        raise SystemExit(f"error: repo path does not exist: {root}")
    if not root.is_dir():
        raise SystemExit(f"error: repo path is not a directory: {root}")
    return root


def get_reports_dir() -> Path:
    """Creates a reports directory if one does not already exist."""
    reports_dir = Path(__file__).resolve().parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    return reports_dir


# CSV encoding detection
def open_text(path: Path) -> TextIOWrapper:
    """Uses chardet to detect the encoding from a sample of the file.

    Notes uncertain or non-UTF-8 encodings in the CLI output and defaults to utf-8-sig
    when detection is ambiguous.
    """
    with open(path, "rb") as f:
        raw = f.read(4096)
    detection = chardet.detect(raw)
    confidence = detection.get("confidence", 0.0)
    # chardet.detect() returns chardet.ResultDict, which defines
    # encoding: Optional[str]. Use get() or str to help type checker
    # understand this is always str.
    encoding = detection.get("encoding") or "utf-8"
    normalized = encoding.lower().replace("-", "")
    is_utf8 = normalized in ("utf8", "ascii")
    is_reliable = confidence >= 0.5

    if not is_utf8 or not is_reliable:
        print(f"Encoding warning: {encoding} ({confidence:.0%}): {path}")
    if is_utf8 or not is_reliable:
        encoding = "utf-8-sig"
    return open(path, "r", encoding=encoding, errors="replace", newline="")


# Scans data model
@dataclass
class FieldStats:
    """Aggregated metrics for each column name across the repo."""

    files_with_field: int = 0
    non_empty_values: int = 0
    distinct_values: set[str] = field(default_factory=set[str])
    max_value_length: int = 0
    uses_delimiter: bool = False

    def observe_value(self, value: str, delim: str) -> None:
        """Fold one non-empty cell into the running stats."""
        self.non_empty_values += 1
        self.distinct_values.add(value)
        self.max_value_length = max(self.max_value_length, len(value))
        if delim in value:
            self.uses_delimiter = True

    def record_file(self) -> None:
        """Increment the counter of files found to have the current field.

        The field itself is tracked as a key in `ScanResult.fields`.
        """
        self.files_with_field += 1


@dataclass
class FieldFileInfo:
    """Tracks which files use each field (JSON index)."""

    files: list[str] = field(default_factory=list[str])


@dataclass
class ScanResult:
    """The single object passed to every report writer."""

    fields: dict[str, FieldStats] = field(default_factory=dict[str, FieldStats])
    file_index: dict[str, FieldFileInfo] = field(default_factory=dict[str, FieldFileInfo])

    def record_file(self, root: Path, path: Path, header: list[str]) -> None:
        """Identifies a file's header, counting each distinct column once.

        Paths are stored relative to the root directory.
        """
        rel_path = str(path.relative_to(root))
        seen: set[str] = set()
        for name in header:
            if name not in self.fields:
                self.fields[name] = FieldStats()
                self.file_index[name] = FieldFileInfo()
            if name not in seen:
                self.fields[name].record_file()
                self.file_index[name].files.append(rel_path)
                seen.add(name)

    def observe_row(self, header: list[str], row: list[str], delim: str) -> None:
        """Folds one data row into the per-field stats."""
        for name, value in zip(header, row):
            value = value.strip()
            if value:
                self.fields[name].observe_value(value, delim)

    def to_report_rows(self) -> list[list[str | int]]:
        """Rows for the CSV report, sorted by field name."""
        return [
            [
                name,
                f.files_with_field,
                f.non_empty_values,
                len(f.distinct_values),
                f.max_value_length,
                "yes" if f.uses_delimiter else "no",
            ]
            for name, f in sorted(self.fields.items())
        ]

    def to_file_index(self) -> dict[str, list[str]]:
        """Mapping of field name to sorted list of files using it."""
        return {name: sorted(info.files) for name, info in sorted(self.file_index.items())}


# Scanning repo
def find_csv_files(root: Path, scan_dirs: set[str] = SCAN_DIRS) -> list[Path]:
    """Returns all CSV files under the SCAN_DIRS constants."""
    return [
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.suffix.lower() == ".csv"
        and path.relative_to(root).parts[0] in scan_dirs
    ]


def scan_csv(root: Path, path: Path, result: ScanResult, delim: str = DELIM) -> None:
    """Scan one CSV file, recording its header and each row into 'result'."""
    with open_text(path) as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            return  # empty file - nothing to count
        result.record_file(root, path, header)
        for row in reader:
            result.observe_row(header, row, delim)


def scan_all(root: Path, csv_files: list[Path], delim: str = DELIM) -> ScanResult:
    """Runs a scan on each file, logging any file errors."""
    result = ScanResult()
    print(f"Scanning {len(csv_files)} CSV files... please wait.")
    for path in csv_files:
        try:
            scan_csv(root, path, result, delim=delim)
        except Exception as e:
            print(f"[error] {path}: {e}", file=sys.stderr)
    return result


# Reports
def write_field_report(result: ScanResult, out_path: Path) -> None:
    """Writes the CSV field report to out_path."""
    with open(out_path, "w", newline="", encoding="utf-8") as report:
        writer = csv.writer(report)
        writer.writerow(
            [
                "field_name",
                "files_with_field",
                "non_empty_values",
                "distinct_values",
                "max_value_length",
                "uses_delimiter",
            ]
        )
        writer.writerows(result.to_report_rows())


def write_file_index(result: ScanResult, out_path: Path) -> None:
    """Writes the JSON file mapping each field to the files that use it."""
    with open(out_path, "w", encoding="utf-8") as json_file:
        json.dump(result.to_file_index(), json_file, indent=2)


def main(argv: list[str] | None = None) -> None:
    """Scan all CSVs under the repo root and write both reports."""
    args = get_args(argv)
    root = resolve_root(args)
    reports_dir = get_reports_dir()

    csv_files = find_csv_files(root)
    result = scan_all(root, csv_files, delim=DELIM)

    csv_out = reports_dir / "eureka_fields.csv"
    json_out = reports_dir / "eureka_files.json"
    write_field_report(result, csv_out)
    write_file_index(result, json_out)

    print(f"\nDone! Scanned {len(csv_files)} files in {root}.")
    print(f"{csv_out.name} & {json_out.name} were saved to {reports_dir}")


if __name__ == "__main__":
    main()
