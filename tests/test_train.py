"""The whole training loop, with fake players. Nothing here calls Claude."""
import json
from datetime import date, timedelta
from types import SimpleNamespace as Obj

import pytest

from crossword import ai, config, train
from crossword.fake_learning import SMALL_SEARCH, FakeWorld

DATES = [date(2000, 1, 1) + timedelta(days=n) for n in range(5)]


@pytest.fixture(autouse=True)
def small_search(monkeypatch):
    for name, value in SMALL_SEARCH.items():
        monkeypatch.setattr(config, name, value)
    monkeypatch.setattr(config, "GRIDS_TO_BUILD", 4)
    monkeypatch.setattr(config, "PLAYBOOK_CHANGES", True)


class CrashingWorld(FakeWorld):
    """Stops in the middle of one round, and counts the games it played."""

    def __init__(self, crash_at=None):
        super().__init__({"current_affairs_fan": 1.5}, seed=3)
        self.crash_at, self.games = crash_at, 0

    def play(self, *args):
        self.games += 1
        if self.games == self.crash_at:
            raise KeyboardInterrupt
        return super().play(*args)


def contents(folder):
    return {f.name: f.read_bytes() for f in folder.iterdir()}


def quiet(*_):
    pass


def without_times(folder):
    """Round results without the search time, which is never the same twice."""
    rounds = []
    for number in range(1, 6):
        done = json.loads((folder / f"round-{number}.json").read_text(encoding="utf-8"))
        done["predictions"]["search"].pop("seconds")
        rounds.append(done)
    return rounds


def test_five_rounds_then_a_crash_and_a_resume_give_the_same_result(tmp_path):
    straight, crashed = tmp_path / "straight", tmp_path / "crashed"
    train.run_rounds("fake", DATES, straight, CrashingWorld(), quiet)

    with pytest.raises(KeyboardInterrupt):  # round 3, second persona
        train.run_rounds("fake", DATES, crashed, CrashingWorld(crash_at=8), quiet)
    before = contents(crashed)
    assert "round-2.json" in before and "round-3.json" not in before
    assert "round-3-predictions.json" in before

    world = CrashingWorld()
    train.run_rounds("fake", DATES, crashed, world, quiet)
    after = contents(crashed)
    assert world.games == 9  # rounds 3, 4 and 5 only
    for name in before.keys() - {"log.md"}:
        assert after[name] == before[name], name  # finished files and saved predictions untouched
    assert without_times(crashed) == without_times(straight)

    again = CrashingWorld()
    train.run_rounds("fake", DATES, crashed, again, quiet)
    assert again.games == 0 and contents(crashed) == after


def test_the_log_tells_the_story(tmp_path):
    rounds = train.run_rounds("fake", DATES, tmp_path, CrashingWorld(), quiet)
    log = (tmp_path / "log.md").read_text(encoding="utf-8")
    for number, done in enumerate(rounds, start=1):
        assert f"## Round {number}: {done['news_date']}" in log
        change = done["learned"]["change"]
        if change:
            assert change["evidence"] in log and change["why"] in log
    assert log.count("**What surprised the creator**") == 5
    assert log.count("**What it changes next, and why**") == 5
    assert "worked" not in log


def test_the_log_says_in_plain_words_what_learning_changed():
    compared = {"expected_solved": {"sports_fan": [5.4, 5.5], "entertainment_fan": [5.2, 5.2],
                                    "current_affairs_fan": [5.6, 6.8]},
                "counts": {"detail clues": [2, 4], "answers in a headline": [3, 3]}, "clues_changed": 5}
    text = "\n".join(train._learning_effect({"compared_with_start": compared}))
    assert ("It now expects the current affairs fan to solve more: 6.8 words instead of 5.6" in text)
    assert "So it chose 4 detail clues instead of 2." in text
    assert "sports fan" not in text and "headline" not in text  # unchanged things are left out


def test_each_round_starts_from_the_playbook_of_the_round_before(tmp_path):
    rounds = train.run_rounds("fake", DATES, tmp_path, CrashingWorld(), quiet)
    for earlier, later in zip(rounds, rounds[1:]):
        assert later["playbook_before"] == earlier["playbook_after"] == later["predictions"]["playbook"]
    assert [r["playbook_after"]["version"] for r in rounds] == [1, 2, 3, 4, 5]


def test_an_edited_round_file_is_noticed(tmp_path):
    train.run_rounds("fake", DATES[:2], tmp_path, CrashingWorld(), quiet)
    path = tmp_path / "round-1.json"
    done = json.loads(path.read_text(encoding="utf-8"))
    done["playbook_after"]["shifts"]["sports"] = 2
    path.write_text(json.dumps(done), encoding="utf-8")
    with pytest.raises(train.TrainingError, match="does not follow"):
        train.run_rounds("fake", DATES[:2], tmp_path, CrashingWorld(), quiet)


def test_official_training_stops_if_the_code_changed(tmp_path, monkeypatch):
    folder = tmp_path / "training"
    train.open_run("official", folder)
    train.open_run("official", folder)  # unchanged, so it may carry on
    monkeypatch.setattr(train, "code_fingerprint", lambda: "different")
    with pytest.raises(train.TrainingError, match="code changed"):
        train.open_run("official", folder)

    train.discard_run(folder, "fixed a bug")
    train.open_run("official", folder)
    assert "fixed a bug" in train.log_text("official", [], folder)
    assert (tmp_path / "training-discarded-1" / "run.json").exists()


def test_the_official_run_has_its_own_spending_limit(monkeypatch):
    limits = []
    monkeypatch.setattr(train, "Claude", lambda d, tag, limit: limits.append(limit))
    monkeypatch.setattr(train, "load_day", lambda d: {"articles": []})
    monkeypatch.setattr(train, "load_clue_set", lambda day, claude: {})
    monkeypatch.setattr(train, "usage_of", lambda tag: {"cost_usd": 0.1})
    monkeypatch.setattr(train, "spent_under", lambda prefix: 2.0)  # 1.9 earlier, 0.1 in this round
    train.RealWorld("official").start_round(5, DATES[0])
    train.RealWorld("rehearsal").start_round(1, DATES[0])
    assert limits == [pytest.approx(0.3), config.RUN_LIMIT]


def test_a_frozen_creator_cannot_change(tmp_path):
    train.freeze_creator("before", train.START_PLAYBOOK, tmp_path)
    train.freeze_creator("before", train.START_PLAYBOOK, tmp_path)  # the same again is fine
    with pytest.raises(train.TrainingError, match="already frozen"):
        train.freeze_creator("before", {**train.START_PLAYBOOK, "version": 9}, tmp_path)


def test_the_log_says_that_the_weights_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PLAYBOOK_CHANGES", False)
    train.run_rounds("fake", DATES[:2], tmp_path, CrashingWorld(), quiet)
    log = (tmp_path / "log.md").read_text(encoding="utf-8")
    assert log.count("prediction weights, most of all") == 2
    assert log.count("The next puzzle is chosen with the new weights.") == 2
    assert "No new change" not in log


def test_a_round_remembers_its_cost_after_a_crash(tmp_path):
    entry = {"tag": "official, round 1", "input_tokens": 5, "cache_write_tokens": 0,
             "cache_read_tokens": 10, "output_tokens": 2, "seconds": 1.5, "cost_usd": 0.4}
    (tmp_path / "ai_log.jsonl").write_text(
        json.dumps(entry) + "\n" + json.dumps({**entry, "tag": "official, round 2"}) + "\n")
    assert ai.Claude("2026-12-23", tmp_path, tag="official, round 1").spent == 0.4
    assert ai.Claude("2026-12-23", tmp_path).spent == 0
    assert ai.usage_of("official, round 1", tmp_path)["calls"] == 1


def test_with_playbook_changes_off_only_the_weights_learn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PLAYBOOK_CHANGES", False)
    world = CrashingWorld()
    world.choose = lambda *_: pytest.fail("nobody should be asked to choose a change")
    last = train.run_rounds("fake", DATES, tmp_path, world, quiet)[-1]["playbook_after"]
    assert last["shifts"] == train.START_PLAYBOOK["shifts"]
    assert last["weights"] != train.START_PLAYBOOK["weights"]


def test_no_training_date_is_held_out():
    dates = {date.fromisoformat(d) for d in config.REHEARSAL_DATES + config.TRAINING_DATES}
    assert not dates & config.LOCKED_DATES and len(dates) == 7


def test_the_real_path_with_mocked_replies(tmp_path, clue_set, monkeypatch):
    """The same code as a paid run, except that Claude's replies are made up."""
    class Client:
        def __init__(self):
            self.labels, self.messages = 0, self

        def create(self, **request):
            self.labels += 1
            text = request["messages"][0]["content"][-1]["text"]
            if "Menu (0 means no change)" in text:
                reply = {"why": "the evidence is clear", "choice": 1}
            else:  # solve familiar clues only, by looking the clue up
                line = next(l for l in text.splitlines() if "letters: 1:" in l)
                word = next((c["answer"] for c in clue_set["clues"] if line.endswith(c["clue"])
                             and c["type"] == "familiar"), None)
                reply = {"clue_id": line.split(" ")[0], "reason": "x", "answers": [word] if word else []}
            usage = Obj(input_tokens=10, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                        output_tokens=5)
            return Obj(content=[Obj(type="text", text=json.dumps(reply))], usage=usage,
                       stop_reason="end_turn")

    client = Client()
    clue_set["corpus_id"] = "test"
    monkeypatch.setattr(train, "Claude", lambda d, tag, limit: ai.Claude(d, tmp_path / "data", client, tag=tag))
    monkeypatch.setattr(train, "usage_of", lambda tag: ai.usage_of(tag, tmp_path / "data"))
    monkeypatch.setattr(train, "load_day", lambda d: {"articles": []})
    monkeypatch.setattr(train, "load_clue_set", lambda day, claude: clue_set)
    dates = [date(2026, 12, 20), date(2026, 12, 21)]
    rounds = train.run_rounds("rehearsal", dates, tmp_path / "out", train.RealWorld("rehearsal"), quiet)
    assert sum(r["usage"]["calls"] for r in rounds) == client.labels
    assert all(r["usage"]["cost_usd"] > 0 for r in rounds)
    assert "AI calls" in (tmp_path / "out" / "log.md").read_text(encoding="utf-8")
