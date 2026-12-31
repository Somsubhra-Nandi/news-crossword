"""The trial of grid selection. Claude is never used."""
import json

import pytest

from crossword import config, creator_trial


def test_predictions_are_saved_before_play_and_never_replaced(clue_set, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "GRIDS_TO_BUILD", 5)
    monkeypatch.setattr(config, "CAREFUL_GAMES", 50)
    monkeypatch.setattr(config, "REPORT_GAMES", 100)
    puzzle, predictions = creator_trial.load_or_choose(clue_set, [], tmp_path)
    file = next(tmp_path.glob("*-predictions.json"))
    assert json.loads(file.read_text(encoding="utf-8"))["predictions"] == predictions
    monkeypatch.setattr(creator_trial, "choose_puzzle", lambda *a: pytest.fail("chose again"))
    assert creator_trial.load_or_choose(clue_set, [], tmp_path) == (puzzle, predictions)
