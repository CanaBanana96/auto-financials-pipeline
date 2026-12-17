import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="session")
def sample_dir(tmp_path_factory) -> Path:
    """Fresh synthetic company facts files for every test session."""
    from make_sample_data import main

    out = tmp_path_factory.mktemp("sample")
    main(out)
    return out


@pytest.fixture
def tesla_doc(sample_dir) -> dict:
    return json.loads((sample_dir / "companyfacts" / "CIK0001318605.json").read_text())
