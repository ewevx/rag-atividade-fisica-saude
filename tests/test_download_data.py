"""Tests for scripts/download_data.py with a fake downloader (no network)."""

# --- Libraries ---
import importlib.util  # importlib: loads the script, which is not inside the package
from pathlib import Path

import pytest

# Load scripts/download_data.py as a module so its functions can be tested
_SCRIPT = Path(__file__).parents[1] / "scripts" / "download_data.py"
_spec = importlib.util.spec_from_file_location("download_data", _SCRIPT)
download_data = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(download_data)

CONTENT = b"%PDF-1.4 fake guide"
SOURCE = download_data.Source(
    filename="guia.pdf", url="https://example.test/guia.pdf",
    sha256=download_data.sha256_of(CONTENT),
)


class FakeFetcher:
    """Returns fixed bytes and counts how many downloads were made."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.calls = 0

    def __call__(self, url: str) -> bytes:
        self.calls += 1
        return self.data


def test_downloads_missing_file(tmp_path: Path) -> None:
    """A missing file is downloaded and written with the right content."""
    fetch = FakeFetcher(CONTENT)

    assert download_data.ensure_file(SOURCE, tmp_path, fetch) == "downloaded"
    assert (tmp_path / "guia.pdf").read_bytes() == CONTENT


def test_skips_file_that_is_already_correct(tmp_path: Path) -> None:
    """If the right version is already there, nothing is downloaded."""
    (tmp_path / "guia.pdf").write_bytes(CONTENT)
    fetch = FakeFetcher(CONTENT)

    assert download_data.ensure_file(SOURCE, tmp_path, fetch) == "ok"
    assert fetch.calls == 0


def test_replaces_corrupted_local_file(tmp_path: Path) -> None:
    """A local file with the wrong content is downloaded again."""
    (tmp_path / "guia.pdf").write_bytes(b"broken")

    assert download_data.ensure_file(SOURCE, tmp_path, FakeFetcher(CONTENT)) == "downloaded"
    assert (tmp_path / "guia.pdf").read_bytes() == CONTENT


def test_changed_official_file_raises_and_writes_nothing(tmp_path: Path) -> None:
    """A different version online is an error, and no file is left behind."""
    with pytest.raises(download_data.ChecksumError):
        download_data.ensure_file(SOURCE, tmp_path, FakeFetcher(b"new version"))

    assert list(tmp_path.iterdir()) == []
