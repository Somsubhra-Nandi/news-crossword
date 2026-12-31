"""Whole puzzles, judged by the official checker."""
import json

import pytest

from crossword.demo import CHANCES, play_all
from crossword.demo_data import TEST_CLUES, TEST_DATE
from crossword.grid import build_grids
from crossword.puzzle_writer import make_puzzle, save_puzzle


def saved_test_puzzle(seed, folder):
    """Build, play and save one puzzle, then read the file back."""
    grid = build_grids(list(TEST_CLUES), seed, max_grids=1)[0]
    puzzle = make_puzzle(f"TEST-DATA-{seed}", TEST_DATE, grid, TEST_CLUES)
    plays = [referee.official_play() for referee in play_all(puzzle, CHANCES, seed)]
    path = folder / "puzzle.json"
    save_puzzle(puzzle, plays, path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_official_sample_passes(sample, official_check):
    assert official_check(sample) == []


@pytest.mark.parametrize("seed", range(100))
def test_generated_puzzle_passes_official_checker(seed, official_check, tmp_path):
    assert official_check(saved_test_puzzle(seed, tmp_path)) == []


def test_same_fields_as_the_sample(sample, tmp_path):
    ours = saved_test_puzzle(1, tmp_path)
    assert list(ours) == list(sample)
    assert list(ours["words"][0]) == list(sample["words"][0])
    assert list(ours["words"][0]["source"]) == list(sample["words"][0]["source"])
    assert list(ours["plays"][0]) == list(sample["plays"][0])
    assert list(ours["plays"][0]["attempts"][0]) == list(sample["plays"][0]["attempts"][0])
