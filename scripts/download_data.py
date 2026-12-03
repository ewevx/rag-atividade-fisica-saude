"""Download the source PDFs from the official Ministry of Health links and verify them.

The PDFs are not stored in git (see data/README.md), so anyone who clones the project runs
this script first. If the official site cannot be reached (it blocks some cloud servers, such as
GitHub's), the guide is taken from a copy attached to a release of this repository; the license
(CC BY-NC-SA 4.0) allows that copy. Each file is checked against the SHA-256 hash of the version the project was
built on: cited pages and the evaluation questions depend on that exact version.

Run from the project root:
    python scripts/download_data.py            # download what is missing into data/
    python scripts/download_data.py --dest DIR # download into another folder
    python scripts/download_data.py --only guia.pdf  # only the file the API needs (Docker, CI)
"""

# --- Libraries ---
import argparse  # argparse: command-line options
import hashlib  # hashlib: SHA-256 fingerprint of each file
import sys
import urllib.request  # urllib: HTTP download from the standard library
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parents[1]
DEFAULT_DEST = ROOT / "data"
TIMEOUT_SECONDS = 60
# Release of this repository holding the guide (CC BY-NC-SA 4.0, attribution in data/README.md).
# The supplement has no clear license, so it has no copy.
MIRROR_BASE = "https://github.com/ewevx/rag-atividade-fisica-saude/releases/download/dados-v1/"


@dataclass(frozen=True)
class Source:
    """One file to download: where it goes, where it comes from and its expected hash."""

    filename: str
    url: str
    sha256: str  # hash of the version used by the project (downloaded on 23/11/2026)
    mirror_url: str | None = None  # copy used only when the official link fails


SOURCES = (
    Source(
        filename="guia.pdf",
        url="https://bvsms.saude.gov.br/bvs/publicacoes/guia_atividade_fisica_populacao_brasileira.pdf",
        sha256="944f5ece2d1a82857f430c5e846ed0cc1798ce18b20218206b9068fa12e1c90e",
        mirror_url=MIRROR_BASE + "guia.pdf",
    ),
    Source(
        filename="guia_material_suplementar.pdf",
        url="https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/guias-e-manuais/"
        "2021/guia-de-atividade-fisica-para-a-populacao-brasileira.pdf",
        sha256="e8a9ac2e3e856153a2138ee4f7da6e86851957bdbde3facf9542b4a7587f61d5",
    ),
)

# Type of the function that downloads a URL and returns its bytes (replaced by a fake in tests)
Fetcher = Callable[[str], bytes]


class ChecksumError(Exception):
    """The downloaded file is not the version the project was built on."""


def sha256_of(data: bytes) -> str:
    """Hex SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def fetch_url(url: str) -> bytes:
    """Download a URL with a timeout and return its content."""
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def ensure_file(source: Source, dest_dir: Path, fetch: Fetcher = fetch_url) -> str:
    """Make sure dest_dir holds the expected version of the file; return what was done.

    Returns "ok" if the right file was already there, "downloaded" if it came from the official
    link, or "downloaded (mirror)" if the official link failed and the copy was used.
    Raises ChecksumError if the downloaded content has a different hash (nothing is written).
    """
    target = dest_dir / source.filename
    if target.exists() and sha256_of(target.read_bytes()) == source.sha256:
        return "ok"  # already there and identical: nothing to do

    status = "downloaded"
    try:
        data = fetch(source.url)
    except OSError:  # network error or HTTP error (urllib's HTTPError is an OSError)
        if source.mirror_url is None:
            raise
        data = fetch(source.mirror_url)  # same hash check below: the copy must be identical
        status = "downloaded (mirror)"
    actual = sha256_of(data)
    if actual != source.sha256:
        raise ChecksumError(
            f"{source.filename}: expected sha256 {source.sha256}, got {actual}. "
            "The official file may have changed; pages and evaluation must be reviewed."
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    # Write to a temporary name first, then rename: an interrupted run never leaves half a file
    partial = target.with_name(target.name + ".part")
    partial.write_bytes(data)
    partial.replace(target)
    return status


def main() -> int:
    """Download every source; return the process exit code (0 = success)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST, help="target folder")
    parser.add_argument("--only", action="append", choices=[s.filename for s in SOURCES],
                        help="download only this file (can be repeated)")
    args = parser.parse_args()

    failed = False
    for source in SOURCES:
        if args.only and source.filename not in args.only:
            continue  # not requested
        try:
            print(f"{source.filename}: {ensure_file(source, args.dest)}")
        except (ChecksumError, OSError) as error:  # OSError covers network and disk errors
            print(f"{source.filename}: ERROR - {error}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
