"""The prediction model."""
import pytest

from crossword import predict
from crossword.config import INTERESTS

W = predict.START_WEIGHTS


def chance(clue_type="familiar", topic="sports", persona="sports_fan", headline=False,
           ranks=(None, None, 1), shown=0, weights=W):
    clue = {"type": clue_type, "ranks": dict(zip(("no_news", "headlines", "article"), ranks))}
    answer = {"answer": "WICKET", "topic": topic, "in_headline": headline}
    return predict.chance(weights, predict.features(clue, answer, persona), shown, 6)


def test_the_starting_weights_point_the_right_way():
    base = chance(topic="entertainment")
    assert base == pytest.approx(0.269, abs=0.001)  # a total of -1
    assert chance() > base  # own topic
    assert chance(topic="entertainment", headline=True) > base
    assert chance(topic="entertainment", ranks=(1, None, 1)) > base
    assert chance(topic="entertainment", ranks=(None, 1, 1)) > chance(
        topic="entertainment", ranks=(None, 2, 1)) > base
    assert chance(clue_type="detail", topic="entertainment") < base
    assert chance(shown=3) > chance(shown=1) > chance()


def test_every_weight_has_a_reason():
    clue = {"type": "detail", "ranks": {"no_news": None, "headlines": None, "article": 1}}
    inputs = predict.features(clue, {"answer": "CAT", "topic": "sports", "in_headline": False},
                              "sports_fan")
    assert set(W) == set(predict.REASONS) == {*inputs, "letters_shown"}


def test_each_persona_has_its_own_adjustment_starting_at_zero():
    assert all(W[persona] == 0 for persona in INTERESTS)
    stronger = {**W, "current_affairs_fan": 1.0}
    for persona in INTERESTS:
        before, after = chance(persona=persona), chance(persona=persona, weights=stronger)
        assert (after > before) if persona == "current_affairs_fan" else (after == before)
