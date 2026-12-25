"""Download a raw dataset, verify its checksum, map it to the feature contract and validate it."""

import argparse
import hashlib
import shutil
import urllib.request
from pathlib import Path

import pandas as pd
from app.core.logging import get_logger

from openhealth_ml.cli import PipelineError, run
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, feature_names, problems

logger = get_logger("ml.ingest")


def fetch(url: str, sha256: str, path: Path) -> None:
    """Downloads once, and refuses a file that is not the one the models were built on."""
    if not path.exists():
        logger.info("Downloading %s", url)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as fh:  # noqa: S310 - fixed https sources
            shutil.copyfileobj(response, fh)
        partial.replace(path)
    with path.open("rb") as fh:
        digest = hashlib.file_digest(fh, "sha256").hexdigest()
    if digest != sha256:
        path.unlink()
        raise PipelineError(f"{url} changed: expected sha256 {sha256}, got {digest}")


class DatasetIngestor:
    """Turns one raw dataset into a validated table with the columns the API expects."""

    def __init__(self, disease_id: str, data_dir: Path) -> None:
        self.disease_id = disease_id
        self.data_dir = data_dir
        self.source = DATASETS[disease_id]

    def run(self) -> pd.DataFrame:
        raw = self.data_dir / "raw" / f"{self.disease_id}{Path(self.source.url).suffix}"
        fetch(self.source.url, self.source.sha256, raw)
        df = self._validated(self.source.parse(raw))
        out = self.data_dir / "processed" / f"{self.disease_id}.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out, index=False, lineterminator="\n")
        logger.info(
            "Dataset ready",
            extra={
                "disease": self.disease_id,
                "rows": len(df),
                "positive": round(float(df[TARGET].mean()), 3),
                "path": out.as_posix(),
            },
        )
        return df

    def _validated(self, df: pd.DataFrame) -> pd.DataFrame:
        if found := problems(df, self.disease_id):
            raise PipelineError(f"{self.disease_id} failed validation:\n  " + "\n  ".join(found))
        return df[[*feature_names(self.disease_id), TARGET, *([GROUP] if GROUP in df else [])]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disease", choices=DATASETS)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    DatasetIngestor(args.disease, args.data_dir).run()


if __name__ == "__main__":
    run(main)
