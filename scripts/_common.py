import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def data_dir() -> Path:
    return Path(os.environ.get("SMIRK_DATA_DIR", ROOT / "data"))
