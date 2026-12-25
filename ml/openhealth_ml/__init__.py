"""Training pipeline for OpenHealth's clinical (tabular) models.

The feature contract lives in one place, the backend's detector catalog, and is imported from there so
that training and serving cannot disagree about names, units, encodings or allowed ranges.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
