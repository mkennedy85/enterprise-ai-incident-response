"""Build a secret-free ZIP for the optional read-only Bedrock bridge."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from render_lightsail import MANIFEST, REPO

EXCLUDE = {"incident_tracker.py", "bedrock_demo_client.py"}


def package(output: Path) -> None:
    sources = {path: REPO / path for path in MANIFEST if path not in EXCLUDE}
    sources["handler.py"] = REPO / "deploy" / "bedrock_lambda.py"
    with output.open("xb") as handle, ZipFile(handle, "w") as archive:
        for path, source in sorted(sources.items()):
            entry = ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output ZIP path")
    package(parser.parse_args().output)


if __name__ == "__main__":
    main()
