"""Download, verify, and extract the EuroSAT RGB dataset.

Source: https://zenodo.org/records/7711810 (DOI 10.5281/zenodo.7711810)
File:   EuroSAT_RGB.zip (27,000 Sentinel-2 RGB JPEG images, 10 classes)

The archive is downloaded to data/EuroSAT_RGB.zip, its MD5 checksum is
verified against the value published on the Zenodo record, and only then is
it extracted to data/EuroSAT_RGB/<class>/*.jpg. The data/ folder is
git-ignored; nothing here needs to be committed.

Run from the repository root:
    .venv\\Scripts\\python.exe scripts\\fetch_data.py
"""

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
ZIP_PATH = DATA_DIR / "EuroSAT_RGB.zip"
EXTRACT_DIR = DATA_DIR / "EuroSAT_RGB"

URL = "https://zenodo.org/records/7711810/files/EuroSAT_RGB.zip?download=1"
EXPECTED_MD5 = "f46e308c4d50d4bf32fedad2d3d62f3b"
EXPECTED_IMAGES = 27_000
EXPECTED_CLASSES = 10


def md5_of_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """Return the MD5 hex digest of a file, read in chunks."""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, destination: Path) -> None:
    """Stream the archive to a temporary file and move it into place."""
    partial = destination.with_suffix(".zip.part")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0 Safari/537.36"
            ),
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(request) as response, partial.open("wb") as out:
        total = int(response.headers.get("Content-Length", 0))
        done = 0
        milestone = 0
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total and done >= milestone + total // 10:
                milestone = done - (done % (total // 10))
                print(f"  downloaded {done / 1e6:6.1f} / {total / 1e6:.1f} MB", flush=True)
    partial.replace(destination)


def extract(archive: Path, destination: Path) -> None:
    """Extract the archive safely (reject paths that escape the destination)."""
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            target = (destination / member).resolve()
            if destination.resolve() not in target.parents and target != destination.resolve():
                raise RuntimeError(f"Refusing to extract unsafe path: {member}")
        bundle.extractall(destination)


def class_counts(root: Path) -> dict:
    """Return {class_name: number_of_jpgs} for the extracted dataset."""
    return {
        folder.name: sum(1 for _ in folder.glob("*.jpg"))
        for folder in sorted(root.iterdir())
        if folder.is_dir()
    }


def main() -> int:
    if EXTRACT_DIR.exists():
        counts = class_counts(EXTRACT_DIR)
        if sum(counts.values()) == EXPECTED_IMAGES and len(counts) == EXPECTED_CLASSES:
            print(f"Dataset already extracted at {EXTRACT_DIR}")
            for name, count in counts.items():
                print(f"  {name:<24} {count:>6}")
            print(f"  {'TOTAL':<24} {sum(counts.values()):>6}")
            return 0

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if ZIP_PATH.exists():
        if md5_of_file(ZIP_PATH) == EXPECTED_MD5:
            print(f"Archive already present and verified: {ZIP_PATH}")
        else:
            print("Existing archive fails the MD5 check; downloading a fresh copy.")
            ZIP_PATH.unlink()

    if not ZIP_PATH.exists():
        print(f"Downloading {URL}")
        download(URL, ZIP_PATH)

    actual = md5_of_file(ZIP_PATH)
    print(f"MD5 of {ZIP_PATH.name}: {actual}")
    if actual != EXPECTED_MD5:
        ZIP_PATH.unlink()
        print(
            f"MD5 MISMATCH: expected {EXPECTED_MD5}. The archive was deleted and "
            "nothing was extracted. Stopping.",
            file=sys.stderr,
        )
        return 1
    print("MD5 matches the Zenodo record.")

    print(f"Extracting to {EXTRACT_DIR}")
    extract(ZIP_PATH, DATA_DIR)

    if not EXTRACT_DIR.exists():
        print(f"Expected folder {EXTRACT_DIR} was not created by the archive.", file=sys.stderr)
        return 1

    counts = class_counts(EXTRACT_DIR)
    for name, count in counts.items():
        print(f"  {name:<24} {count:>6}")
    total = sum(counts.values())
    print(f"  {'TOTAL':<24} {total:>6}")

    if total != EXPECTED_IMAGES or len(counts) != EXPECTED_CLASSES:
        print(
            f"Unexpected dataset shape: {total} images in {len(counts)} classes "
            f"(expected {EXPECTED_IMAGES} in {EXPECTED_CLASSES}).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
