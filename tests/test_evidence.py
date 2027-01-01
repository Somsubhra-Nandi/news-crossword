"""The extra checks on the before/after test. They only read saved results."""
import pytest

from crossword import learn
from crossword.evaluation import evidence, run

EVALUATION = evidence.OUTPUTS / "evaluation"


@pytest.fixture(scope="module")
def days():
    return [evidence.read(EVALUATION / f"{d}.json") for d in evidence.SEEN_DATES]


@pytest.fixture(scope="module")
def stages():
    return evidence.stage_weights()


def test_the_curve_starts_and_ends_at_the_frozen_creators(days, stages):
    creators = run.frozen_creators()
    assert len(stages) == 6
    assert stages[0] == creators["before"]["weights"] and stages[-1] == creators["after"]["weights"]
    curve = evidence.learning_curve(evidence.tries_in(days), stages)
    assert [round(curve[0], 4), round(curve[-1], 4)] == [0.0979, 0.0743]  # the main measure for these days


def test_undoing_a_weight_changes_only_that_weight():
    tries = [{"correct": 1, "weight": 1, "inputs": {"a": 1.0, "b": 0.0}}]
    start, trained = {"a": 0.0, "b": 0.0}, {"a": 2.0, "b": 3.0}
    rows = {name: (full, undone) for name, full, undone in evidence.undo_each(tries, start, trained)}
    assert rows["a"][1] == 0.25 and rows["a"][0] < 0.25  # without "a" the chance is 50%
    assert rows["b"][0] == rows["b"][1]  # "b" plays no part in this try
    assert trained == {"a": 2.0, "b": 3.0}


def test_each_split_holds_every_try_once(days):
    tries = evidence.tries_in(days)
    parts = [part for _, part in evidence.splits(tries)]
    for one, other in zip(parts[::2], parts[1::2], strict=True):
        assert len(one) + len(other) == len(tries)


def test_first_tries_and_retries_count_a_clue_once_per_game(days):
    tries = evidence.tries_in(days)
    (_, firsts), (_, retries), *_ = evidence.splits(tries)
    games = [g for day in days for g in day["games"]]
    assert len(firsts) == sum(len({a["word"] for a in g["attempts"]}) for g in games)
    assert all(t["weight"] == 1 for t in firsts)
    retried = sum(len({a["word"] for i, a in enumerate(g["attempts"])
                       if a["word"] in [b["word"] for b in g["attempts"][:i]]}) for g in games)
    assert sum(t["weight"] for t in retries) == pytest.approx(retried)


def test_first_games_only_uses_game_1(days):
    first = [g for day in days for g in day["games"] if g["number"] == 1]
    assert len(evidence.tries_in(days, first_games_only=True)) == sum(len(g["attempts"]) for g in first)


def test_a_later_day_is_repeated_alone_with_the_same_checks(days, stages):
    later = {**days[1], "news_date": "2027-01-02"}
    found = evidence.groups([*days, later])
    assert found == [(evidence.EXPLORATORY, days), (evidence.REPEAT, [later])]
    text = evidence.evidence_text([*days, later], stages)
    old, new = text.split("## 2027-01-02\n")
    assert evidence.EXPLORATORY in old and evidence.EXPLORATORY not in new and evidence.REPEAT in new
    headings = [[line for line in part.splitlines() if line.startswith("### ")] for part in (old, new)]
    assert headings[0] == headings[1] and len(headings[0]) == 4


def test_nothing_learns(monkeypatch):
    for name in ("learn", "updated_weights"):
        monkeypatch.setattr(learn, name, lambda *_: pytest.fail("nothing may learn here"))
    evidence.build()


def test_the_saved_checks_are_up_to_date():
    assert (EVALUATION / "evidence.md").read_text(encoding="utf-8") == evidence.build()
