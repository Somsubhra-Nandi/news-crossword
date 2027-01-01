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
from crossword.show import changed, page, replay, saved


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
    data = read_page(text)
    for puzzle in [*data["puzzles"], *data["training"], *data["changed"]["puzzles"].values()]:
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


def test_the_agents_replay_holds_every_official_game():
    """Each game's real guesses, in order, with the recorded reasons, miss limit and stop reason."""
    data = read_page(page.build())
    files = [saved.OUTPUTS / "final" / f"final-{n}.json" for n, p in enumerate(data["puzzles"], 1) if "coming" not in p]
    files += [saved.OUTPUTS / "training" / f"puzzle-{n}.json" for n in range(1, 6)]
    shown = [p for p in data["puzzles"] if "coming" not in p] + data["training"]
    gave_up = 0
    for path, puzzle in zip(files, shown, strict=True):
        for play in saved.read(path)["plays"]:
            fan = unseal(puzzle)["fans"][play["persona"]]
            assert [a[:2] for a in fan["attempts"]] == [[a["word"], a["guess"]] for a in play["attempts"]]
            assert (fan["stopped"] == "miss limit reached") == play["gave_up"]
            assert fan["stopped"] in ("miss limit reached", "all solved", "no clue left to try")
            gave_up += play["gave_up"]
    assert gave_up  # at least one game shows giving up
    assert {f["id"]: f["limit"] for f in data["fans"]} == config.MISS_LIMITS


def test_only_recorded_reasons_are_shown():
    games = saved.read(saved.OUTPUTS / "training" / "round-5.json")["games"]
    shown = unseal(read_page(page.build())["training"][4])["fans"]
    for game in games:
        assert [a[2:] for a in shown[game["persona"]]["attempts"]] == [[a["reason"], a["answers"]] for a in game["attempts"]]


def test_a_record_that_does_not_match_the_play_is_refused(outputs):
    path = outputs / "training" / "round-5.json"
    record = saved.read(path)
    record["games"][0]["attempts"][0]["guess"] = "INVENTED"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(saved.MissingResults, match="does not match the plays"):
        page.build(outputs)


def test_29_december_is_explained_from_the_saved_games():
    day = saved.read(saved.OUTPUTS / "evaluation" / "2026-12-29.json")
    assert day["puzzles"]["before"]["grid"] == day["puzzles"]["after"]["grid"]
    told = changed.almost_the_same()
    assert told["same"] == "The grid, all 8 answers and 6 of the 8 clues." and len(told["different"]) == 2
    solved = {v: [g["words_solved"] for g in day["games"] if g["puzzle"] == v] for v in ("before", "after")}
    assert f"{sum(solved['before'])} words" in told["why"][0] and f"and {sum(solved['after'])} in" in told["why"][0]
    assert all(n >= 5 for some in solved.values() for n in some)  # "all of them above it"
    assert f"{sum(max(n - 6, 0) for n in solved['before'])} words from the target" in told["why"][1]


def test_what_learning_changed_comes_from_the_saved_files():
    day = saved.read(saved.OUTPUTS / "evaluation" / f"{changed.NEWS_DATE}.json")
    weights = {v: saved.read(saved.OUTPUTS / "creators" / f"{v}.json")["playbook"]["weights"] for v in ("before", "after")}
    for version in weights:  # the chances worked out again are the ones saved before play
        for clue in day["predictions"][version]["clues"]:
            for fan, known in clue["personas"].items():
                assert round(changed.first_chance(weights[version], clue, fan), 3) == known["chance_by_letters_shown"][0]
    result = changed.what_changed()
    for version, shown in result["puzzles"].items():
        assert shown["words"] == day["puzzles"][version]["words"]
        assert sum(map(sum, shown["scores"].values())) == sum(
            g["words_solved"] for g in day["games"] if g["puzzle"] == version)
    moves = [abs(c["after"] - c["before"]) for c in result["clues"]]
    assert len(moves) == 3 and moves == sorted(moves, reverse=True)
    assert all(c["cause"] in weights["after"] for c in result["clues"])


def test_a_missing_puzzle_says_coming_and_a_new_one_appears(outputs):
    third = outputs / "final" / "final-3.json"
    third.unlink(missing_ok=True)
    assert page.page_data(outputs)["puzzles"][2] == {
        "day": "31 December", "date": "31 December 2026", "coming": "Coming soon"}
    shutil.copy(outputs / "final" / "final-1.json", third)
    shutil.copy(outputs / "evaluation" / "2026-12-28.json", outputs / "evaluation" / "2026-12-31.json")
    assert "coming" not in page.page_data(outputs)["puzzles"][2]


def test_every_second_clue_is_a_sound_one():
    words = [{"id": "1A", "answer": "ROOT", "clue": "used"}, {"id": "2D", "answer": "LEACH", "clue": "used"},
             {"id": "3A", "answer": "WHIP", "clue": "used"}, {"id": "4D", "answer": "GST", "clue": "used"}]
    def clue(answer, text, *problems):
        return {"answer": answer, "clue": text, "problems": dict.fromkeys(problems, "why")}
    assert page.second_clues(words, [
        clue("ROOT", "used"), clue("ROOT", "easy but true", "no_news"),
        clue("LEACH", "used"), clue("LEACH", "not in the article", "facts"),
        clue("WHIP", "used"), clue("WHIP", "Said by Root"),  # would give 1A away
        clue("GST", "used"),
    ]) == {"1A": "easy but true"}


def test_second_clues_are_copied_and_kept_without_the_private_clue_sets(outputs, tmp_path):
    path = outputs / "final" / page.SECOND_CLUES
    before = saved.read(path)
    page.save_second_clues(outputs, tmp_path / "no-data")
    assert saved.read(path) == before
    word = saved.read(outputs / "final" / "final-1.json")["words"][0]
    folder = tmp_path / "data" / "2026-12-28"
    folder.mkdir(parents=True)
    (folder / "clues.json").write_text(json.dumps(
        {"clues": [{"answer": word["answer"], "clue": "A new one", "problems": {}}]}), encoding="utf-8")
    page.save_second_clues(outputs, tmp_path / "data")
    assert saved.read(path) == {**before, "2026-12-28": {word["id"]: "A new one"}}
    assert unseal(page.page_data(outputs)["puzzles"][0])["second"] == {word["id"]: "A new one"}


def test_second_clues_are_sealed_and_do_not_contain_their_answer():
    text = page.build()
    for puzzle in read_page(text)["puzzles"]:
        if "coming" in puzzle:
            continue
        hidden = unseal(puzzle)
        assert hidden["second"]
        for word, clue in hidden["second"].items():
            assert clue not in json.dumps(puzzle["words"], ensure_ascii=False)
            assert hidden["answers"][word] not in "".join(c for c in clue.upper() if c.isalpha())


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
