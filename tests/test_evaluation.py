"""The before/after test, with fake players and made-up replies. No final date is opened."""
import copy
import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as Obj

import pytest

from crossword import ai, config, learn, saved_run, train
from crossword.choose_grid import START_PLAYBOOK
from crossword.evaluation import measures, run
from crossword.evaluation.report import days_that_got_worse, report_text
from crossword.fake_learning import SMALL_SEARCH, FakeWorld
from crossword.news import LockedDateError, NewsError, check_date_allowed

DAY = date(2000, 1, 1)
TRAINED = {**START_PLAYBOOK, "version": 5,
           "weights": {**START_PLAYBOOK["weights"], "own_topic": 4.0, "detail_clue": 1.0, "always": -2.5}}
CREATORS = {"before": START_PLAYBOOK, "after": TRAINED}
WEIGHTS = {v: c["weights"] for v, c in CREATORS.items()}


@pytest.fixture(autouse=True)
def small_search(monkeypatch):
    for name, value in SMALL_SEARCH.items():
        monkeypatch.setattr(config, name, value)


class World:
    """One made-up day and fake players. It can stop before any one game."""

    def __init__(self, clue_set, crash_at=None):
        clue_set["corpus_id"] = "test"
        self.clue_set, self.crash_at, self.played = clue_set, crash_at, []
        self.fake = FakeWorld({}, seed=1)

    def start(self, news_date):
        self.fake.set_day(self.clue_set)
        return self.clue_set, []

    def play(self, puzzle, predictions, persona, game):
        if len(self.played) + 1 == self.crash_at:
            raise KeyboardInterrupt
        self.played.append((game, persona))
        return self.fake.play(puzzle, predictions, persona)

    def usage(self):
        return self.fake.usage()


def run_one(folder, world, creators=CREATORS):
    return run.run_date(1, DAY, folder / "evaluation", folder / "final", creators, world, lambda *_: None)


def test_both_puzzles_are_played_five_times_and_game_1_is_submitted(tmp_path, clue_set, official_check):
    day = run_one(tmp_path, World(clue_set))
    assert not day["same_puzzle"] and len(day["games"]) == 30
    for version in measures.VERSIONS:
        for persona in config.MISS_LIMITS:
            assert [g["number"] for g in day["games"]
                    if (g["puzzle"], g["persona"]) == (version, persona)] == [1, 2, 3, 4, 5]
    submitted = json.loads((tmp_path / "final" / "final-1.json").read_text(encoding="utf-8"))
    assert not official_check(submitted)
    assert submitted["words"] == day["puzzles"]["after"]["words"]
    first = {g["persona"]: g["words_solved"] for g in day["games"] if (g["puzzle"], g["number"]) == ("after", 1)}
    assert {p["persona"]: p["words_solved"] for p in submitted["plays"]} == first


def test_the_same_puzzle_is_played_once_and_counts_for_both(tmp_path, clue_set):
    day = run_one(tmp_path, World(clue_set), {"before": START_PLAYBOOK, "after": START_PLAYBOOK})
    assert day["same_puzzle"] and len(day["games"]) == 15
    results = measures.measure([day], WEIGHTS, [START_PLAYBOOK["weights"]])
    assert results["targets"]["before"] == results["targets"]["after"]
    assert results["prediction_error"]["all"]["tries"] == len(measures.tries_by_puzzle(day)["after"])
    assert "Both creators chose the same puzzle on 2000-01-01" in report_text([day], results, 1)


def test_a_finished_game_is_never_played_again(tmp_path, clue_set):
    with pytest.raises(KeyboardInterrupt):
        run_one(tmp_path, World(clue_set, crash_at=9))
    path = tmp_path / "evaluation" / "2000-01-01.json"
    half = json.loads(path.read_text(encoding="utf-8"))
    assert len(half["games"]) == 8 and not run.finished(path)
    world = World(clue_set)
    day = run_one(tmp_path, world)
    assert len(world.played) == 22 and day["games"][:8] == half["games"]
    again = World(clue_set)
    assert run_one(tmp_path, again) == day and not again.played


def test_an_unfinished_date_is_not_measured(tmp_path, clue_set):
    run_one(tmp_path, World(clue_set))
    path = tmp_path / "evaluation" / "2000-01-02.json"
    path.write_text(json.dumps({"finished": False}), encoding="utf-8")
    results = run.write_report(path.parent, ["2000-01-01", "2000-01-02"], CREATORS, [WEIGHTS["before"]])
    assert results["dates"] == ["2000-01-01"]
    assert "Not finished: 1 of 2 dates" in (path.parent / "report.md").read_text(encoding="utf-8")


def test_nothing_learns_and_the_creators_do_not_change(tmp_path, clue_set, monkeypatch):
    monkeypatch.setattr(learn, "learn", lambda *_: pytest.fail("nothing may learn here"))
    before = copy.deepcopy(CREATORS)
    day = run_one(tmp_path, World(clue_set))
    run.write_report(tmp_path / "evaluation", ["2000-01-01"], CREATORS, [WEIGHTS["before"]])
    assert CREATORS == before
    assert all(day["predictions"][v]["playbook"] == CREATORS[v] for v in CREATORS)


def test_both_weights_are_scored_on_the_same_tries(tmp_path, clue_set):
    day = run_one(tmp_path, World(clue_set))
    tries = [t for some in measures.tries_by_puzzle(day).values() for t in some]
    results = measures.measure([day], WEIGHTS, [WEIGHTS["before"]])
    for version in measures.VERSIONS:
        assert results["prediction_error"]["all"][version] == round(learn.error(tries, WEIGHTS[version]), 4)


def made_up_day(before, after):
    """Scores for one persona set per game, without real attempts."""
    return {"news_date": "d", "same_puzzle": False, "games": [
        {"puzzle": v, "number": n, "persona": p, "words_solved": s}
        for v, sets in (("before", before), ("after", after))
        for n, scores in enumerate(sets, start=1) for p, s in zip(config.MISS_LIMITS, scores)]}


def test_targets_distance_and_all_three(monkeypatch):
    fixed = [{"answer": "A", "correct": 1, "weight": 1, "inputs": {"always": 1.0}, "persona": "sports_fan"}]
    monkeypatch.setattr(measures, "tries_by_puzzle", lambda day: {"after": fixed})
    results = measures.measure([made_up_day([(5, 6, 5), (5, 7, 2)], [(4, 8, 6), (6, 6, 6)])], WEIGHTS,
                               [WEIGHTS["before"]])
    assert [measures.distance(n) for n in range(9)] == [5, 4, 3, 2, 1, 0, 0, 1, 2]
    assert results["all_three"] == {"before": {"hits": 1, "sets": 2}, "after": {"hits": 1, "sets": 2}}
    assert results["targets"]["before"]["all"]["on_target"] == 4
    assert results["targets"]["before"]["all"]["average_distance"] == round(4 / 6, 2)
    assert results["targets"]["after"]["entertainment_fan"]["average_distance"] == 1


@pytest.mark.parametrize("overall, dates, rank, expected", [
    ((0.2, 0.1), [(0.2, 0.1), (0.2, 0.1)], 10, "clearly better"),
    ((0.2, 0.1), [(0.2, 0.1), (0.2, 0.1)], 11, "slightly better"),
    ((0.2, 0.1), [(0.2, 0.1), (0.1, 0.2)], 1, "slightly better"),
    ((0.1, 0.2), [(0.2, 0.1), (0.1, 0.4)], 1, "not better"),
    ((0.1, 0.1), [(0.1, 0.1)], 1, "not better")])
def test_the_verdict_follows_the_written_rule(overall, dates, rank, expected):
    def error(pair):
        return dict(zip(measures.VERSIONS, pair))
    results = {"prediction_error": {"all": error(overall), "by_date": {n: error(d) for n, d in enumerate(dates)}},
               "fake_feedback": {"real_training_rank": rank, "shuffles": 200}}
    assert measures.verdict(results) == expected


# ----- Fake feedback, on the saved official training -----

def test_retraining_on_the_real_results_gives_the_frozen_creator():
    assert measures.same_weights(measures.retrain(run.training_tries()), run.frozen_creators()["after"]["weights"])


def test_a_shuffle_only_moves_results_within_a_persona():
    rounds = run.training_tries()
    original = copy.deepcopy(rounds)
    mixed = measures.shuffled(rounds, seed=0)
    assert rounds == original and mixed == measures.shuffled(rounds, seed=0)
    assert mixed != measures.shuffled(rounds, seed=1)
    for persona in config.MISS_LIMITS:
        real, fake = ([t for tries in r for t in tries if t["persona"] == persona] for r in (rounds, mixed))
        assert sorted((t["correct"], t["weight"]) for t in real) == sorted((t["correct"], t["weight"]) for t in fake)
        assert [t["inputs"] for t in real] == [t["inputs"] for t in fake]
        assert [t["correct"] for t in real] != [t["correct"] for t in fake]


def test_the_saved_shuffles_are_complete_and_can_be_made_again():
    saved = run.saved_shuffles(run.OUTPUTS / "evaluation" / "shuffled-weights.json")
    assert len(saved) == 200
    assert measures.same_weights(measures.shuffled_weights(7, run.training_tries()), saved[7])


def test_the_ranking_counts_better_shuffles():
    tries = [{"correct": 1, "weight": 1, "inputs": {"always": 1.0}}]
    ranking = measures._ranking(tries, {"before": {"always": 0.0}, "after": {"always": 2.0}},
                                [{"always": x} for x in (3.0, 1.0, -1.0)])
    assert (ranking["real_training_rank"], ranking["start_rank"]) == (2, 3)


def test_the_report_lists_what_got_worse(tmp_path, clue_set):
    day = run_one(tmp_path, World(clue_set))
    results = measures.measure([day], WEIGHTS, [WEIGHTS["before"]])
    results["prediction_error"]["all"].update(before=0.1, after=0.2)
    text = report_text([day], results, 1)
    worse = text.split("## 5. What got worse")[1].split("## 6.")[0]
    assert "- Prediction error overall: 0.1000 to 0.2000." in worse


def test_retrained_weights_may_differ_only_by_a_tiny_rounding_gap():
    assert measures.same_weights({"a": 1.0, "b": 2.0}, {"a": 1.0 + 5e-10, "b": 2.0})
    assert not measures.same_weights({"a": 1.0}, {"a": 1.0 + 2e-9})
    assert not measures.same_weights({"a": 1.0}, {"a": 1.0, "b": 2.0})


def test_the_report_says_when_a_single_day_got_worse():
    """The average over both days is better, but the second day alone is worse."""
    better, worse = made_up_day([(8, 8, 8)], [(5, 5, 5)]), made_up_day([(5, 5, 5)], [(5, 5, 7)])
    better["news_date"], worse["news_date"] = "day 1", "day 2"
    results = {"prediction_error": {"by_date": {d: {"before": 0.2, "after": 0.1} for d in ("day 1", "day 2")}}}
    [(news_date, what)] = days_that_got_worse([better, worse], results)
    assert news_date == "day 2"
    assert "share of games on 5-6 (100% to 67%)" in what and "average distance from 5-6 (0.00 to 0.33)" in what
    assert "prediction error" not in what
    assert days_that_got_worse([better], results) == []


def test_the_saved_report_names_the_day_that_got_worse():
    text = (run.OUTPUTS / "evaluation" / "report.md").read_text(encoding="utf-8")
    assert "One day got worse: on 2026-12-29" in text
    worse = text.split("## 5. What got worse")[1].split("## 6.")[0]
    assert "On 2026-12-29 alone, average distance from 5-6: 0.40 to 0.53" in worse


# ----- Guards -----

def test_it_refuses_if_the_frozen_code_changed(monkeypatch):
    run.frozen_creators()
    monkeypatch.setattr(train, "code_fingerprint", lambda: "different")
    with pytest.raises(train.TrainingError, match="code changed"):
        run.frozen_creators()


def test_the_plan_opens_no_news(monkeypatch, capsys):
    for name in ("load_day", "load_clue_set", "Claude", "run_date"):
        monkeypatch.setattr(run, name, lambda *_, **__: pytest.fail("the plan must not open anything"))
    monkeypatch.setattr("sys.argv", ["run", "2026-12-28", "2026-12-29"])
    monkeypatch.setattr("sys.stdout.reconfigure", lambda **_: None, raising=False)
    run.main()
    assert "Nothing was fetched or spent" in capsys.readouterr().out


@pytest.mark.parametrize("arguments", [["2026-12-30"], ["2026-12-27"], ["2026-12-28", "--run"]])
def test_only_final_dates_and_only_with_a_spending_cap(monkeypatch, arguments):
    monkeypatch.setattr("sys.argv", ["run", *arguments])
    with pytest.raises(SystemExit):
        run.main()


def test_final_dates_are_locked_days():
    assert {date.fromisoformat(d) for d in run.FINAL_DATES} <= config.LOCKED_DATES


def test_31_december_can_be_fetched_on_the_evening_of_1_january():
    evening = datetime(2027, 1, 1, 12, 30, tzinfo=timezone.utc)  # 18:00 IST
    check_date_allowed(date(2026, 12, 31), final_evaluation=True, now=evening)
    with pytest.raises(NewsError, match="from 01 January 2027, 18:00 IST"):
        check_date_allowed(date(2026, 12, 31), final_evaluation=True, now=evening - timedelta(minutes=1))
    with pytest.raises(LockedDateError):
        check_date_allowed(date(2026, 12, 31), now=evening)


@pytest.mark.parametrize("text, problem", [
    ("the flag bearer of nepotism", None), ("Flag bearer named", None),
    ("the standard bearer of hope", "an API key"), ("a pallbearer said", "an API key"),
    ("unflag bearer x", "an API key"), ("Authorization: Bearer abc123", "an API key"),
    ("flag bearer, then Bearer abc123", "an API key"), ("flag bearer sk-ant-abc", "an API key"),
    ("flag bearer API_KEY", "an API key")])
def test_only_the_phrase_flag_bearer_passes_the_key_check(text, problem):
    assert saved_run.private_problem(text) == problem


def test_all_final_dates_share_one_spending_cap(monkeypatch):
    limits = []
    monkeypatch.setattr(run, "Claude", lambda d, tag, limit: limits.append(limit))
    monkeypatch.setattr(run, "usage_of", lambda tag: {"cost_usd": 0.1})
    monkeypatch.setattr(run, "spent_under", lambda prefix: 0.9)  # 0.1 of it under this tag
    run.FinalWorld(1.2).claude_for(DAY, "final x, clues", 0.5)
    run.FinalWorld(5).claude_for(DAY, "final x, clues", 0.5)
    assert limits == [pytest.approx(0.4), 0.5]
    with pytest.raises(ai.BudgetError):
        run.FinalWorld(0.7).claude_for(DAY, "final x, clues", 0.5)


def test_the_real_path_with_mocked_replies(tmp_path, clue_set, monkeypatch):
    """The same code as a paid run, except that the news and Claude's replies are made up."""
    class Client:
        def __init__(self):
            self.calls, self.messages = 0, self

        def create(self, **request):
            self.calls += 1
            line = next(l for l in request["messages"][0]["content"][-1]["text"].splitlines() if "letters: 1:" in l)
            word = next((c["answer"] for c in clue_set["clues"]
                         if line.endswith(c["clue"]) and c["type"] == "familiar"), None)
            reply = {"clue_id": line.split(" ")[0], "reason": "x", "answers": [word] if word else []}
            usage = Obj(input_tokens=10, cache_creation_input_tokens=0, cache_read_input_tokens=0, output_tokens=5)
            return Obj(content=[Obj(type="text", text=json.dumps(reply))], usage=usage, stop_reason="end_turn")

    client, data = Client(), tmp_path / "data"
    clue_set["corpus_id"] = "test"
    monkeypatch.setattr(run, "Claude", lambda d, tag, limit: ai.Claude(d, data, client, limit, tag))
    monkeypatch.setattr(run, "usage_of", lambda tag: ai.usage_of(tag, data))
    monkeypatch.setattr(run, "spent_under", lambda prefix: ai.spent_under(prefix, data))
    monkeypatch.setattr(run, "load_day", lambda d, final_evaluation: {"articles": [], "latest_article_ist": "2000-01-01T19:30:00+05:30"})
    monkeypatch.setattr(run, "load_clue_set", lambda day, claude: clue_set)
    day = run_one(tmp_path, run.FinalWorld(1.2))
    assert day["finished"] and day["usage"]["calls"] == client.calls == sum(len(g["attempts"]) for g in day["games"])
    assert day["usage"]["cost_usd"] > 0  # every game made its own calls: none shared saved replies
