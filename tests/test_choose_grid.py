"""Grid selection, tested on made-up words. Claude is never used."""
import json
import os
import random
import subprocess
import sys
from collections import Counter

import pytest

from crossword import choose_grid, config, predict
from crossword.config import INTERESTS, MISS_LIMITS
from crossword.referee import Referee

W = predict.START_WEIGHTS


@pytest.fixture(autouse=True)
def small_search(monkeypatch):
    monkeypatch.setattr(config, "GRIDS_TO_BUILD", 15)
    monkeypatch.setattr(config, "QUICK_GAMES", 20)
    monkeypatch.setattr(config, "CAREFUL_GAMES", 100)
    monkeypatch.setattr(config, "REPORT_GAMES", 300)


# ----- Pretend games -----

def test_a_sure_player_solves_everything_and_a_hopeless_one_nothing():
    crossings = [0b10, 0b01, 0b10]
    game = choose_grid.pretend_game
    assert game([[1.0, 1.0]] * 3, crossings, 3, random.Random(1)) == 0b111
    assert game([[0.0, 0.0]] * 3, crossings, 3, random.Random(1)) == 0


class Luck:
    """Hands out fixed "random" numbers. A word is solved once its chance is above its number."""

    def __init__(self, *numbers):
        self.numbers = list(numbers)

    def random(self):
        return self.numbers.pop(0)


def test_the_miss_limit_ends_a_pretend_game():
    chances = [[0.9], [0.8], [0.7], [0.6]]
    luck = (0.95, 0.95, 0.1, 0.1)  # misses the two likeliest, could solve the others
    assert choose_grid.pretend_game(chances, [0] * 4, 2, Luck(*luck)) == 0
    assert choose_grid.pretend_game(chances, [0] * 4, 3, Luck(*luck)) == 0b1100


def test_a_retry_needs_a_new_crossing_letter():
    # Word 0 is missed at first. Solving word 1 shows one of its letters and lifts its chance.
    chances = [[0.6, 0.9], [0.5, 0.5]]
    assert choose_grid.pretend_game(chances, [0b10, 0b01], 3, Luck(0.8, 0.1)) == 0b11
    assert choose_grid.pretend_game(chances, [0, 0], 3, Luck(0.8, 0.1)) == 0b10  # no crossing


def test_crossings_match_the_referee(clue_set):
    kept = {c["answer"]: [c] for c in clue_set["clues"]}
    answers = {a["answer"]: a for a in clue_set["answers"]}
    grid = next(g for g in choose_grid.find_grids(kept, answers, 5)[0])
    puzzle = choose_grid.puzzle_from(grid, [kept[w.answer][0] for w in grid.words], clue_set, "T")
    crossings = choose_grid.crossing_words(grid)
    for n, word in enumerate(grid.words):
        referee = Referee(puzzle, "sports_fan", 3)
        referee.submit(word.id, word.answer)
        for other, clue in enumerate(referee.view()["clues"]):
            if other != n:
                shown = sum(letter != "." for letter in clue["letters"])
                assert shown == (crossings[other] >> n & 1)


def test_joint_chance_multiplies_the_three_personas():
    half = {"scores": [0, 0, 0, 0, 0.5, 0.2, 0.3, 0, 0]}
    results = dict.fromkeys(MISS_LIMITS, half)
    assert choose_grid.joint_chance(results) == pytest.approx(0.125)


# ----- Topics and stories -----

@pytest.mark.parametrize("supply, best", [
    ((9, 9, 9), [(2, 3, 3), (3, 2, 3), (3, 3, 2)]),
    ((6, 2, 7), [(3, 2, 3)]),
    ((6, 1, 7), [(3, 1, 4), (4, 1, 3)]),
])
def test_topics_are_as_even_as_the_stories_allow(supply, best):
    splits = choose_grid.even_splits(Counter(dict(zip(config.NEWS_CATEGORIES, supply))))
    assert sorted(tuple(split.values()) for split in splits[0]) == best


def test_every_grid_has_one_answer_per_story_and_even_topics(clue_set):
    answers = {a["answer"]: a for a in clue_set["answers"]}
    grids, _ = choose_grid.find_grids(dict.fromkeys(answers), answers, 1)
    assert len(grids) == 15
    for grid in grids:
        words = [answers[w.answer] for w in grid.words]
        assert len({w["story_id"] for w in words}) == 8
        assert sorted(Counter(w["topic"] for w in words).values()) == [2, 3, 3]


# ----- Choosing -----

def test_the_chosen_puzzle_is_valid_and_uses_only_kept_clues(clue_set, official_check):
    for clue in clue_set["clues"]:
        if clue["answer"] in ("ALBUM", "WICKET") and clue["type"] == "detail":
            clue["problems"] = {"facts": "bad"}
    puzzle, predictions = choose_grid.choose_puzzle(clue_set, choose_grid.START_PLAYBOOK, 1, "TEST")
    plays = [{"persona": p, "attempts": [], "gave_up": False, "words_solved": 0} for p in INTERESTS]
    assert official_check({**puzzle, "plays": plays}) == []
    usable = {c["clue"] for c in clue_set["clues"] if not c["problems"]}
    assert {w["clue"] for w in puzzle["words"]} <= usable
    assert [c["word"] for c in predictions["clues"]] == [w["id"] for w in puzzle["words"]]


def test_the_same_seed_chooses_the_same_puzzle(clue_set):
    def choose():
        puzzle, predictions = choose_grid.choose_puzzle(clue_set, choose_grid.START_PLAYBOOK, 3, "T")
        predictions["search"].pop("seconds")
        return puzzle, predictions
    assert choose() == choose()


def test_the_choice_beats_an_average_option(clue_set):
    """The point of the search: the winner is better than options taken at random."""
    _, predictions = choose_grid.choose_puzzle(clue_set, choose_grid.START_PLAYBOOK, 1, "TEST")
    answers = {a["answer"]: a for a in clue_set["answers"]}
    kept = {}
    for clue in clue_set["clues"]:
        kept.setdefault(clue["answer"], []).append(clue)
    rng, chances = random.Random(9), []
    for grid in choose_grid.find_grids(kept, answers, 2)[0]:
        crossings = choose_grid.crossing_words(grid)
        table = choose_grid.chance_table(choose_grid.clue_choices(grid, kept, rng)[0], answers,
                                         crossings, W)
        chances.append(choose_grid.joint_chance(choose_grid.simulate(table, crossings, 300, rng)))
    assert predictions["chance_all_on_target"] > sum(chances) / len(chances)


def test_predictions_do_not_reach_the_player(clue_set):
    puzzle, _ = choose_grid.choose_puzzle(clue_set, choose_grid.START_PLAYBOOK, 1, "TEST")
    assert set(puzzle) == {"puzzle_id", "news_date", "grid", "words"}
    assert set(puzzle["words"][0]) == {"id", "direction", "row", "col", "answer", "clue", "topic",
                                       "source"}


def test_the_same_puzzle_whatever_the_computer(tmp_path, clue_set):
    """Text hashing differs in every Python process, and a slow clock stands in for a slow computer."""
    (tmp_path / "clues.json").write_text(json.dumps(clue_set), encoding="utf-8")
    code = """
import json, sys, time
from crossword import choose_grid, config
config.GRIDS_TO_BUILD, config.REPORT_GAMES = 15, 200
real, speed = time.monotonic, float(sys.argv[1])
time.monotonic = lambda: real() * speed
puzzle, p = choose_grid.choose_puzzle(json.load(open("clues.json", encoding="utf-8")),
                                      choose_grid.START_PLAYBOOK, 7, "T")
p["search"].pop("seconds")
print(json.dumps([puzzle, p], sort_keys=True))
"""
    results = [subprocess.run([sys.executable, "-c", code, speed], cwd=tmp_path, capture_output=True,
                              text=True, check=True, env={**os.environ, "PYTHONHASHSEED": seed}).stdout
               for seed, speed in (("1", "1"), ("2", "20"))]
    assert results[0] == results[1]


def test_the_untrained_choice_is_compared_before_play(clue_set):
    weights = {**W, "current_affairs_fan": 1.5}
    trained = {**choose_grid.START_PLAYBOOK, "weights": weights}
    _, predictions = choose_grid.choose_puzzle(clue_set, trained, 1, "T")
    compared = choose_grid.compare_with_start(clue_set, trained, 1, predictions)
    before, now = compared["expected_solved"]["current_affairs_fan"]
    assert now > before + 0.5  # it learned that this persona is stronger
    assert compared["counts"]["detail clues"][1] == sum(c["type"] == "detail" for c in predictions["clues"])
