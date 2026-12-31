"""Shared test helpers."""
import importlib.util
import json
from pathlib import Path

import pytest

STARTER = Path(__file__).resolve().parents[1] / "starter"


@pytest.fixture(scope="session")
def official_check():
    """The real check() function from starter/check_puzzle.py. Returns a list of errors."""
    spec = importlib.util.spec_from_file_location("check_puzzle", STARTER / "check_puzzle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check


@pytest.fixture
def sample():
    return json.loads((STARTER / "sample_puzzle.json").read_text(encoding="utf-8"))
