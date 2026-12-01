import json
from pathlib import Path

import pytest

from sponsorgraph.ingest import load_dataset

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def source_file():
    return EXAMPLES / "synthetic.json"


@pytest.fixture
def source(source_file):
    return json.loads(source_file.read_text(encoding="utf-8"))


@pytest.fixture
def dataset(source_file):
    return load_dataset(source_file)[0]
