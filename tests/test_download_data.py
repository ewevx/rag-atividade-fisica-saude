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


def test_only_option_skips_the_other_files(tmp_path: Path, monkeypatch) -> None:
    """--only guia.pdf touches only that file (the Docker image does not need the supplement)."""
    other = download_data.Source(filename="outro.pdf", url="https://example.invalid/outro.pdf",
                                 sha256="0" * 64)  # would fail if it were downloaded
    monkeypatch.setattr(download_data, "SOURCES", (SOURCE, other))
    (tmp_path / "guia.pdf").write_bytes(CONTENT)  # already there and correct: no download
    argv = ["download_data.py", "--dest", str(tmp_path), "--only", "guia.pdf"]
    monkeypatch.setattr("sys.argv", argv)

    assert download_data.main() == 0
    assert not (tmp_path / "outro.pdf").exists()


class FlakyFetcher:
    """Fails for the official URL and returns `data` for any other URL."""

    def __init__(self, official: str, data: bytes) -> None:
        self.official, self.data = official, data
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        if url == self.official:
            raise OSError("official site unreachable")
        return self.data


def test_uses_mirror_when_official_link_fails(tmp_path: Path) -> None:
    """If the official site fails, the copy is downloaded and checked with the same hash."""
    source = download_data.Source(filename="guia.pdf", url="https://example.test/guia.pdf",
                                  sha256=SOURCE.sha256, mirror_url="https://mirror.test/guia.pdf")
    fetch = FlakyFetcher(source.url, CONTENT)

    assert download_data.ensure_file(source, tmp_path, fetch) == "downloaded (mirror)"
    assert fetch.urls == [source.url, source.mirror_url]
    assert (tmp_path / "guia.pdf").read_bytes() == CONTENT


def test_changed_mirror_copy_is_refused(tmp_path: Path) -> None:
    """A copy with a different hash is refused like a changed official file."""
    source = download_data.Source(filename="guia.pdf", url="https://example.test/guia.pdf",
                                  sha256=SOURCE.sha256, mirror_url="https://mirror.test/guia.pdf")

    with pytest.raises(download_data.ChecksumError):
        download_data.ensure_file(source, tmp_path, FlakyFetcher(source.url, b"other file"))
    assert list(tmp_path.iterdir()) == []


def test_without_mirror_the_network_error_is_raised(tmp_path: Path) -> None:
    """A file without a copy (the supplement) reports the failure of the official link."""
    with pytest.raises(OSError):
        download_data.ensure_file(SOURCE, tmp_path, FlakyFetcher(SOURCE.url, CONTENT))
