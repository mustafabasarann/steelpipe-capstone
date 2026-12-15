"""Guard: company data must never enter git. Checks tracked and untracked-but-addable files."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {
    ".xlsx", ".xls", ".xlsm", ".csv", ".parquet", ".feather", ".zip", ".pdf", ".docx",
    ".pptx", ".db", ".sqlite", ".joblib", ".pkl", ".pickle", ".onnx", ".pt", ".pth",
}  # fmt: skip
FORBIDDEN_DIRECTORIES = ("_reference_archive/", "data/", "artifacts/")
# Shapes of the company's order (year-serial) and stock (yy/serial) identifiers.
IDENTIFIER = re.compile(r"\b20\d{2}-\d{3}\b|\b2[3-6]/\d{4}\b")


def find_violations(paths: list[str], read) -> list[str]:
    found = []
    for path in paths:
        if path.startswith(FORBIDDEN_DIRECTORIES) or path.endswith(".local.toml"):
            found.append(f"{path}: private location")
        elif Path(path).suffix.lower() in FORBIDDEN_SUFFIXES:
            found.append(f"{path}: forbidden file type")
        elif IDENTIFIER.search(read(path)):
            found.append(f"{path}: looks like a company identifier")
    return found


def committable_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("not a git checkout")
    names = [name for name in result.stdout.decode("utf-8").split("\0") if name]
    return [name for name in names if (ROOT / name).is_file()]


def test_no_private_content_can_be_committed():
    files = committable_files()
    assert files
    read = lambda name: (ROOT / name).read_text(encoding="utf-8", errors="ignore")  # noqa: E731
    assert find_violations(files, read) == []


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("data/raw.txt", ""),
        ("configs/data.local.toml", ""),
        ("docs/Rapor.XLSX", ""),
        ("docs/note.md", "order 20" + "26-123 failed"),
        ("docs/note.md", "stock 2" + "6/0123 failed"),
    ],
)
def test_guard_detects_violations(path, text):
    assert find_violations([path], lambda _: text)


@pytest.mark.parametrize("text", ["2026-12-15", "CSE 495/496", "13/01/2027", "550-980"])
def test_guard_allows_dates_and_ranges(text):
    assert find_violations(["docs/note.md"], lambda _: text) == []


def test_source_data_package_is_not_ignored():
    result = subprocess.run(
        ["git", "check-ignore", "-q", "src/steelpipe/data/loader.py"], cwd=ROOT, check=False
    )
    assert result.returncode != 0
