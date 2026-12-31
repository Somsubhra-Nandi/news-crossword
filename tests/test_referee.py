"""Game rules, tested on the official sample puzzle.

Its crossings used below: ALBUM (3A) crosses TRAILER (1D), BUDGET (4D) and MEDAL (5D).
"""
import json
import random

import pytest

from crossword.config import MISS_LIMITS
from crossword.fake_player import FakePlayer
from crossword.referee import InvalidMove, PlayerError, Referee, normalise, play_game


def answers_of(puzzle):
    return {w["id"]: w["answer"] for w in puzzle["words"]}


def clue(referee, word_id):
    return next(c for c in referee.view()["clues"] if c["id"] == word_id)


class SpyPlayer(FakePlayer):
    """A fake player that keeps a copy of everything it is given."""

    def __init__(self, *args):
        super().__init__(*args)
        self.received = []

    def choose_move(self, view):
        self.received.append(json.loads(json.dumps(view)))  # also proves it is plain data
        return super().choose_move(view)


# ----- Secrecy -----

@pytest.mark.parametrize("persona", MISS_LIMITS)
@pytest.mark.parametrize("seed", range(20))
def test_unsolved_answers_never_reach_the_player(sample, persona, seed):
    answers = answers_of(sample)
    spy = SpyPlayer(answers, 0.6, random.Random(seed))
    play_game(Referee(sample, persona, MISS_LIMITS[persona]), spy)
    assert spy.received
    for view in spy.received:
        text = json.dumps(view).upper()
        solved = {a["word"] for a in view["attempts"] if a["correct"]}
        for word_id, answer in answers.items():
            if word_id not in solved:
                assert answer not in text


def test_view_has_only_the_allowed_fields(sample):
    view = Referee(sample, "sports_fan", 3).view()
    assert set(view) == {"persona", "miss_limit", "misses_in_a_row", "grid", "clues", "attempts"}
    assert set(view["clues"][0]) == {
        "id", "direction", "row", "col", "length", "clue", "letters", "solved", "can_play"}
    assert set("".join(view["grid"])) == {"#", "."}  # no letters at the start


def test_only_solved_letters_are_shown(sample):
    referee = Referee(sample, "sports_fan", 3)
    referee.submit("3A", "ALBUM")
    assert referee.view()["grid"][2] == "ALBUM#.##"
    assert clue(referee, "4D")["letters"] == "B....."


def test_changing_the_view_does_not_change_the_game(sample):
    referee = Referee(sample, "sports_fan", 3)
    referee.view()["clues"].clear()
    assert len(referee.view()["clues"]) == 8


def test_each_game_starts_fresh(sample):
    Referee(sample, "sports_fan", 3).submit("3A", "ALBUM")
    assert Referee(sample, "sports_fan", 3).view()["attempts"] == []


# ----- Miss limits -----

@pytest.mark.parametrize("persona, limit", [
    ("sports_fan", 3), ("entertainment_fan", 4), ("current_affairs_fan", 6)])
def test_each_persona_stops_at_exactly_its_own_limit(sample, persona, limit):
    assert MISS_LIMITS[persona] == limit
    referee = Referee(sample, persona, limit)
    ids = list(answers_of(sample))
    for word_id in ids[:limit]:
        assert referee.stop_reason() is None
        referee.submit(word_id, "")
    assert referee.stop_reason() == "miss limit reached"
    assert referee.official_play()["gave_up"] is True
    with pytest.raises(InvalidMove):
        referee.submit(ids[limit], "")

    game = Referee(sample, persona, limit)
    play_game(game, FakePlayer(answers_of(sample), 0.0, random.Random(1)))
    assert len(game.official_play()["attempts"]) == limit


def test_correct_guess_resets_the_miss_count(sample):
    referee = Referee(sample, "sports_fan", 3)
    referee.submit("2D", "")
    referee.submit("6D", "WRONG")
    assert referee.view()["misses_in_a_row"] == 2
    referee.submit("3A", "ALBUM")
    assert referee.view()["misses_in_a_row"] == 0


# ----- Retry rule -----

def test_retry_only_after_a_new_crossing_letter(sample):
    referee = Referee(sample, "current_affairs_fan", 6)
    referee.submit("4D", "WRONG")
    assert not clue(referee, "4D")["can_play"]
    with pytest.raises(InvalidMove):
        referee.submit("4D", "BUDGET")

    referee.submit("2D", "WICKET")  # does not cross 4D, so still not allowed
    assert not clue(referee, "4D")["can_play"]

    referee.submit("3A", "ALBUM")  # reveals the B of BUDGET
    assert clue(referee, "4D")["can_play"]
    referee.submit("4D", "")
    assert not clue(referee, "4D")["can_play"]  # that letter is used up
    assert referee.play_record()["status"]["4D"] == "missed"


def test_solved_clue_cannot_be_played_again(sample):
    referee = Referee(sample, "sports_fan", 3)
    referee.submit("3A", "ALBUM")
    with pytest.raises(InvalidMove):
        referee.submit("3A", "ALBUM")
    assert referee.official_play()["words_solved"] == 1


# ----- Ending and recording -----

def test_all_solved(sample):
    referee = Referee(sample, "sports_fan", 3)
    play_game(referee, FakePlayer(answers_of(sample), 1.0, random.Random(1)))
    assert referee.stop_reason() == "all solved"
    play = referee.official_play()
    assert (play["words_solved"], play["gave_up"]) == (8, False)


def test_stops_when_no_clue_is_left_without_giving_up(sample):
    referee = Referee(sample, "current_affairs_fan", 6)
    for word_id, answer in answers_of(sample).items():
        if word_id not in ("6D", "8A"):
            referee.submit(word_id, answer)
    referee.submit("6D", "")
    assert referee.stop_reason() is None  # 8A is still untried
    referee.submit("8A", "")
    assert referee.stop_reason() == "no clue left to try"
    assert referee.official_play()["gave_up"] is False


def test_unreached_clues_are_only_in_our_own_record(sample):
    referee = Referee(sample, "sports_fan", 3)
    for word_id in ("1D", "2D", "3A"):
        referee.submit(word_id, "")
    status = referee.play_record()["status"]
    assert [w for w, s in status.items() if s == "not attempted"] == ["4D", "5D", "6D", "7A", "8A"]
    play = referee.official_play()
    assert [a["word"] for a in play["attempts"]] == ["1D", "2D", "3A"]
    assert "not attempted" not in json.dumps(play)


def test_guess_formatting_is_tidied():
    assert normalise(" Pelé ") == "PELE"
    assert normalise("t-20 cup!") == "TCUP"
    assert normalise("  ") == ""


def test_endless_invalid_moves_end_in_an_error(sample):
    class StuckPlayer:
        def choose_move(self, view):
            return "99Z", "ANYTHING"

    referee = Referee(sample, "sports_fan", 3)
    with pytest.raises(PlayerError):
        play_game(referee, StuckPlayer())
    assert referee.official_play()["attempts"] == []
