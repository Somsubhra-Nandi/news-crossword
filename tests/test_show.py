"""The replay and the playable page. Both only read saved files."""
import base64
import json
import re
import shutil
import socket
import subprocess
import sys

import pytest

from crossword import config
from crossword.evaluation import run
from crossword.saved_run import private_problem
from crossword.show import page, replay, saved


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_, **__: pytest.fail("nothing may use the internet"))


@pytest.fixture
def outputs(tmp_path):
    """A copy of the saved files, so a test can change them."""
    for name in ("training", "evaluation", "creators", "final"):
        shutil.copytree(saved.OUTPUTS / name, tmp_path / name)
    return tmp_path


def read_page(text):
    return json.loads(re.search(r'id="data">(.*?)</script>', text, re.DOTALL)[1])


def unseal(puzzle):
    return json.loads(base64.b64decode(puzzle["sealed"]))


# ----- Replay -----

def test_the_replay_shows_every_round_and_the_comparison():
    text = replay.replay_text()
    assert text.startswith("REPLAY of saved results") and text.endswith("REPLAY of saved results")
    for number, news_date in enumerate(config.TRAINING_DATES, start=1):
        learned = saved.read(saved.OUTPUTS / "training" / f"round-{number}.json")["learned"]
        line = next(l for l in text.splitlines() if l.startswith(f"{number}  ") and saved.day_name(news_date) in l)
        assert [int(n) for n in re.findall(r"(?<= )(\d)\*?(?= )", line)] == list(learned["scores"].values())
        assert f"{learned['prediction_error']:.3f}" in line
    assert "They match outputs/evaluation/results.json" in text
    assert "not proof" in text


def test_the_learning_curve_is_in_the_replay_and_the_page():
    curves = saved.before_after()["curves"]
    shown = read_page(page.build())["curve"]
    assert shown["stages"] == ["Start", "Round 1", "Round 2", "Round 3", "Round 4", "Round 5"]
    text = replay.replay_text()
    for curve, line in zip(curves, shown["lines"], strict=True):
        assert len(curve["errors"]) == 6
        assert line["errors"] == curve["errors"]  # rounding here could make the page and replay disagree
        assert curve["label"] in text and curve["summary"] in text
    assert curves[0]["label"] == "exploratory: checked after seeing the results"


def test_the_replay_never_loads_the_ai_library():
    code = "import sys; from crossword.show import replay; replay.replay_text(); sys.exit('anthropic' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_the_replay_notices_changed_results(outputs):
    path = outputs / "evaluation" / "results.json"
    results = saved.read(path)
    results["different_clues"] += 1
    path.write_text(json.dumps(results), encoding="utf-8")
    assert "DO NOT MATCH" in replay.replay_text(outputs)


def test_a_missing_file_is_named(outputs):
    (outputs / "training" / "round-3.json").unlink()
    with pytest.raises(saved.MissingResults, match="outputs/training/round-3.json is missing"):
        replay.replay_text(outputs)


def test_a_date_that_got_worse_is_said_openly(monkeypatch):
    result = saved.before_after()
    worse = [row[0] for row in result["rows"] if row[3] == "worse"]
    assert ("further from the target" in result["limits"]) == any("Average distance," in name for name in worse)
    assert result["limits"].count(".") == 1  # one sentence


def test_an_answer_used_on_two_days_is_counted_once():
    answers = {word["answer"] for path in (saved.OUTPUTS / "evaluation").glob("202*.json")
               for puzzle in saved.read(path)["puzzles"].values() for word in puzzle["words"]}
    assert f"{len(answers)} different answers" in saved.before_after()["limits"]


def test_better_and_worse_point_the_right_way():
    rows = []
    saved._row(rows, "error", {"before": 0.2, "after": 0.1}, "{}", lower_is_better=True)
    saved._row(rows, "error", {"before": 0.1, "after": 0.2}, "{}", lower_is_better=True)
    saved._row(rows, "share", {"before": 0.1, "after": 0.2}, "{}")
    saved._row(rows, "share", {"before": 0.2, "after": 0.2}, "{}")
    assert [row[3] for row in rows] == ["better", "worse", "better", "same"]


# ----- Page -----

def test_the_page_is_one_file_that_loads_nothing():
    text = page.build()
    assert "__DATA__" not in text
    assert "default-src 'none'" in text
    assert not re.search(r'<(link|img|iframe)\b|<script[^>]*\bsrc=|@import|url\(', text)


def test_answers_and_news_are_not_readable_in_the_page():
    text = page.build()
    for puzzle in read_page(text)["puzzles"]:
        if "coming" in puzzle:
            continue
        hidden = unseal(puzzle)
        for news in hidden["news"].values():
            assert news["title"] not in text and news["url"] not in text
        for answer in hidden["answers"].values():
            assert len(answer) < 5 or answer not in text


def test_the_page_holds_the_official_puzzles_and_plays():
    puzzles = [p for p in read_page(page.build())["puzzles"] if "coming" not in p]
    assert len(puzzles) >= 2
    for number, shown in enumerate(puzzles, start=1):
        official = saved.read(saved.OUTPUTS / "final" / f"final-{number}.json")
        hidden = unseal(shown)
        assert hidden["answers"] == {w["id"]: w["answer"] for w in official["words"]}
        for play in official["plays"]:
            fan = hidden["fans"][play["persona"]]
            assert fan["score"] == len(fan["solved"]) == play["words_solved"]


def test_a_missing_puzzle_says_coming_and_a_new_one_appears(outputs):
    third = outputs / "final" / "final-3.json"
    third.unlink(missing_ok=True)
    assert page.page_data(outputs)["puzzles"][2] == {
        "day": "2 January", "date": "2 January 2027", "coming": "Coming 3 January"}
    shutil.copy(outputs / "final" / "final-1.json", third)
    assert "coming" not in page.page_data(outputs)["puzzles"][2]


def test_text_from_the_news_cannot_break_the_page(outputs):
    path = outputs / "final" / "final-1.json"
    puzzle = saved.read(path)
    puzzle["words"][0]["clue"] = "</script><b>clue"
    path.write_text(json.dumps(puzzle), encoding="utf-8")
    assert read_page(page.build(outputs))["puzzles"][0]["words"][0]["clue"] == "</script><b>clue"


def test_the_saved_page_is_up_to_date_and_safe_to_publish():
    text = page.PAGE.read_text(encoding="utf-8")
    assert text == page.build()
    assert private_problem(text) is None


def test_the_final_dates_match_the_evaluation_and_the_freeze_still_holds():
    assert saved.FINAL_DATES == run.FINAL_DATES
    run.frozen_creators()  # fails if this folder had changed the creators' code fingerprint
