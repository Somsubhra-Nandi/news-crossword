import pytest

from crossword.demo_data import TEST_CLUES
from crossword.grid import GridError, GridTimeout, _fits, _place, build_grids, number_words

WORDS = list(TEST_CLUES)


def test_numbering_matches_the_official_sample(sample):
    ours = [(w.id, w.direction, w.row, w.col, w.answer) for w in number_words(sample["grid"])]
    official = [(w["id"], w["direction"], w["row"], w["col"], w["answer"]) for w in sample["words"]]
    assert sorted(ours) == sorted(official)


def test_across_and_down_from_one_cell_share_a_number():
    assert [w.id for w in number_words(["CAT", "O##", "W##"])] == ["1A", "1D"]


def test_returns_many_different_grids():
    grids = build_grids(WORDS, seed=1, max_grids=20)
    assert len(grids) == 20
    assert len({g.rows for g in grids}) == 20
    assert len({frozenset(w.answer for w in g.words) for g in grids}) > 1


def test_every_grid_has_eight_unique_candidate_words():
    for grid in build_grids(WORDS, seed=2):
        answers = [w.answer for w in grid.words]
        assert len(answers) == len(set(answers)) == 8
        assert set(answers) <= set(WORDS)


def test_same_seed_gives_same_grids():
    # A long time limit, so a slow computer cannot cut one of the lists short.
    first = build_grids(WORDS, seed=3)
    assert len(first) == 20
    assert first == build_grids(WORDS, seed=3)


@pytest.mark.parametrize("move, allowed", [
    (("TAR", 0, 2, "down"), True),       # crosses the T of CAT
    (("TAR", 0, 1, "down"), False),      # letters do not match
    (("CATS", 0, 0, "across"), False),   # lies on top of CAT
    (("SO", 0, 3, "across"), False),     # would run on from CAT
    (("DOG", 1, 0, "across"), False),    # touches CAT sideways
    (("TAR", 7, 2, "down"), False),      # runs off the grid
])
def test_placement_rules(move, allowed):
    cells, used_directions, _ = _place(("CAT", 0, 0, "across"), {}, {}, frozenset())
    assert _fits(move, cells, used_directions, 9) is allowed


def test_impossible_words_fail_clearly_within_the_time_limit():
    no_shared_letters = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH"]
    with pytest.raises(GridError):
        build_grids(no_shared_letters, seed=1, max_attempts=20)


@pytest.mark.parametrize("bad", ["AB", "TENLETTERS", "lower", "TWO WORDS", WORDS[0]])
def test_unsuitable_or_duplicate_words_are_refused(bad):
    with pytest.raises(ValueError):
        build_grids(WORDS + [bad], seed=1)


def test_running_out_of_time_is_an_error_not_a_shorter_list():
    with pytest.raises(GridTimeout):
        build_grids(WORDS, seed=1, max_grids=10_000, max_attempts=10_000, time_limit=0.05)
