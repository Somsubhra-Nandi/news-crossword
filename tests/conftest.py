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


@pytest.fixture
def clue_set():
    """Made-up answers and clues that have passed every check."""
    from test_player import made_up_clue_set
    made_up, story = made_up_clue_set()
    for answer in made_up["answers"]:
        answer.update(story_id=story[answer["answer"]], in_headline=len(answer["answer"]) == 6)
    for clue in made_up["clues"]:
        familiar = clue["type"] == "familiar"
        clue.update(problems={}, ranks={"no_news": 1 if familiar else None,
                                        "headlines": 1 if familiar else 3, "article": 1})
    return made_up
