"""Install the optional Paddle text detector from a pinned model snapshot."""

import argparse
import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen
import shutil

REVISION = "0d63e78e2b680928f6b1747d76a08db6e645efb7"
ROOT = f"https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det/resolve/{REVISION}"
FILES = {
    "config.json": "7ac1c33f377ba58561f4b89d3180b6add2b7c5c60a4edac90fa4e0ceccdc6665",
    "inference.json": "05feef1acb00aa4cd7362b15f7f501fc4f99d7b1fa73c1c871e0c7b1504b0f5c",
    "inference.pdiparams": "afa1820cb16c1fd0dad589d0f8b389139061c1ef6d68019685fd07be997dda5b",
    "inference.yml": "98069072e1b6b37d727fd9d9f11725faa46d6ea0de012f2ed26caea011c37699",
}
DETECTOR_ROOT = Path("models/footer-integration/output/vietreceipt-terminal/footer-paddle-cache/official_models")


def matches(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest() == expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path, help="Folder containing models/")
    args = parser.parse_args()
    target = args.runtime / DETECTOR_ROOT / "PP-OCRv5_mobile_det"
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as folder:
        for name, expected in FILES.items():
            path = target / name
            if matches(path, expected):
                continue
            candidate = Path(folder) / name
            with urlopen(f"{ROOT}/{name}", timeout=60) as source, candidate.open("wb") as out:
                shutil.copyfileobj(source, out)
            if not matches(candidate, expected):
                raise ValueError(f"Unexpected SHA-256 for {name}")
            candidate.replace(path)
    print(f"Verified {len(FILES)} files at {target}")


if __name__ == "__main__":
    main()
