"""Build the Lambda package: AutoAlarms and its dependencies, without the AWS SDK Lambda has.

The same inputs always give the same bytes, so Terraform only updates the function when needed.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
DEFAULT = ROOT / "deploy/aws/terraform/autoalarms.zip"
PYTHON = "3.13"
PLATFORMS = {
    "arm64": "manylinux2014_aarch64",
    "aarch64": "manylinux2014_aarch64",
    "x86_64": "manylinux2014_x86_64",
}


def build(output: Path, architecture: str) -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    with tempfile.TemporaryDirectory() as folder:
        staging = Path(folder)
        subprocess.run(
            [
                *(sys.executable, "-m", "pip", "install", "--quiet", "--no-compile"),
                *("--target", folder, "--only-binary", ":all:", "--implementation", "cp"),
                *("--python-version", PYTHON, "--platform", PLATFORMS[architecture]),
                *project["dependencies"],
            ],
            check=True,
        )
        shutil.rmtree(staging / "bin", ignore_errors=True)
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ROOT / "src/autoalarms", staging / "autoalarms", ignore=ignore)
        metadata = staging / f"autoalarms-{project['version']}.dist-info"
        metadata.mkdir()
        (metadata / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: autoalarms\nVersion: {project['version']}\n"
        )
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(p for p in staging.rglob("*") if p.is_file()):
                entry = zipfile.ZipInfo(str(path.relative_to(staging)))
                entry.external_attr = 0o644 << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, path.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--architecture", choices=PLATFORMS, default="arm64")
    options = parser.parse_args()
    build(options.output, options.architecture)
    print(f"{options.output}: {options.output.stat().st_size / 1e6:.1f} MB")
