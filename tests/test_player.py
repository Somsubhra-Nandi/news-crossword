"""The AI player, tested with made-up replies on the official sample puzzle. Nothing is paid for.

Its crossings used below: ALBUM (3A) crosses TRAILER (1D), BUDGET (4D) and MEDAL (5D).
"""
import hashlib
import inspect
import json
import re
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from crossword import ai, config, player, player_trial, saved_run
from crossword.config import INTERESTS, MISS_LIMITS
from crossword.evaluation import key_check  # one exception to the key check

ARTICLES = [{"topic": topic, "title": f"{topic} headline {n}", "body": f"{topic} full story {n}",
             "url": f"https://a.example/{topic}/{n}"}
            for topic in config.NEWS_CATEGORIES for n in (1, 2)]


class Script:
    """Stands in for Anthropic. Each reply is (clue ID, answers...); it keeps every request."""

    def __init__(self, *moves):
        self.moves, self.requests = list(moves), []
        self.messages = Obj(create=self.create)

    def create(self, **request):
        self.requests.append(request)
        clue_id, *answers = self.moves.pop(0)
        text = json.dumps({"clue_id": clue_id, "reason": "read it", "answers": answers})
        usage = Obj(input_tokens=10, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                    output_tokens=10)
        return Obj(content=[Obj(type="text", text=text)], usage=usage, stop_reason="end_turn")


def play(sample, tmp_path, *moves, persona="sports_fan", articles=ARTICLES, game="g1"):
    script = Script(*moves)
    claude = ai.Claude("2026-12-20", tmp_path, script)
    record, official = player.play_ai_game(claude, sample, persona, articles, game)
    return script, record, official


def solve_all(sample):
    return [(w["id"], w["answer"]) for w in sample["words"]]


def text_of(request):
    return request["system"] + "\n".join(p["text"] for p in request["messages"][0]["content"])


# ----- What the player is sent -----

@pytest.mark.parametrize("persona", INTERESTS)
def test_full_articles_for_its_own_topic_and_headlines_for_the_rest(persona):
    text = player.news_for(persona, ARTICLES)
    for article in ARTICLES:
        assert article["title"] in text
        assert (article["body"] in text) == (article["topic"] == INTERESTS[persona])


def test_no_news_means_no_headlines_either():
    text = player.news_for("sports_fan", [])
    assert "have not read any news" in text and "headline" not in text


@pytest.mark.parametrize("persona", INTERESTS)
def test_nothing_secret_reaches_the_player(sample, tmp_path, persona):
    for number, word in enumerate(sample["words"]):  # hide things a leak would carry along
        word.update(story_id=f"SECRET-story-{number}", type="SECRET-detail", ranks="SECRET-rank",
                    prediction="SECRET-chance")
        word["source"]["title"] = word["source"]["url"] = "SECRET-source"
    sample.update(target="SECRET-target", puzzle_id="SECRET-puzzle", plays="SECRET-plays")
    moves = [("2D", ""), *[m for m in solve_all(sample) if m[0] != "2D"],
             ("2D", "WICKET")]  # a crossing letter opened it again
    script, _, _ = play(sample, tmp_path, *moves, persona=persona)
    solved = set()
    for request, (clue_id, guess) in zip(script.requests, moves, strict=True):
        text = text_of(request)
        assert "SECRET" not in text
        for word in sample["words"]:
            if word["id"] not in solved:
                assert word["answer"] not in text.upper()
        if guess:
            solved.add(clue_id)


def test_the_player_is_not_told_about_our_aims():
    fixed = player.SYSTEM + "".join(player.news_for(p, []) for p in INTERESTS)
    assert not re.search(r"\b[5-8]\b|five|six|seven|eight|target|difficult|probab|predict|familiar|detail|story_id|rank"
                         r"|score|evaluat", fixed.lower())


def test_one_fixed_prompt_and_cached_news(sample, tmp_path):
    requests = []
    for persona in INTERESTS:
        script, _, _ = play(sample, tmp_path, *solve_all(sample), persona=persona)
        news = {r["messages"][0]["content"][0]["text"] for r in script.requests}
        assert len(news) == 1  # identical every turn, so the cache works
        assert all("cache_control" in r["messages"][0]["content"][0] for r in script.requests)
        requests += script.requests
    assert {(r["system"], r["model"], str(r["thinking"])) for r in requests} == {
        (player.SYSTEM, "claude-haiku-5-5", "{'type': 'disabled'}")}


def test_nothing_is_remembered_between_games(sample, tmp_path):
    first, _, _ = play(sample, tmp_path, *solve_all(sample), game="g1")
    second, _, _ = play(sample, tmp_path, *solve_all(sample), game="g2")
    assert len(second.requests) == 8  # a new game never reuses another game's replies
    assert text_of(first.requests[0]) == text_of(second.requests[0])


def test_an_interrupted_game_continues_from_its_saved_replies(sample, tmp_path):
    play(sample, tmp_path, *solve_all(sample))
    again, record, _ = play(sample, tmp_path)  # no replies left to give
    assert again.requests == [] and record["words_solved"] == 8


# ----- Choosing the guess from the player's list -----

def test_letters_are_numbered(sample, tmp_path):
    assert player.numbered(".R..") == "1:_ 2:R 3:_ 4:_"
    script, _, _ = play(sample, tmp_path, ("3A", "ALBUM"), ("4D",), ("2D",), ("6D",))
    assert "6 letters: 1:B 2:_ 3:_ 4:_ 5:_ 6:_)" in text_of(script.requests[1])


@pytest.mark.parametrize("answers, guess", [
    (["Iran", "Iraq"], "IRAN"),  # both fit, so the player's own order decides
    (["PERU", "TEHRAN", "IRAQ"], "IRAQ"),  # wrong letter, wrong length, fits
    (["PERU", "OMAN", "CUBA", "IRAN"], ""),  # only the first three count
    (["", "PERU"], ""),
    ([], ""),
    (["Republic of Iran"], "IRAN"),  # one word of a longer answer
    (["Ira N."], "IRAN"),  # the whole answer comes first
    (["Arun Iran"], "IRAN"),  # both words fit: the last one is used
    (["Arun-Smith", "Iran"], "ARUN"),  # the best answer's words come before the next answer
])
def test_the_first_answer_that_fits_is_used(answers, guess):
    assert player.first_that_fits(answers, {"letters": ".R.."}) == guess


def test_the_code_that_picks_the_guess_never_sees_the_answer(sample, tmp_path, monkeypatch):
    seen = []
    real = player.first_that_fits
    monkeypatch.setattr(player, "first_that_fits",
                        lambda answers, clue: seen.append(dict(clue)) or real(answers, clue))
    # QUEEN fits what is showing (nothing) but is wrong. ALBUM is right but listed second.
    _, record, _ = play(sample, tmp_path, ("3A", "QUEEN", "ALBUM"), ("2D",), ("6D",))
    assert record["attempts"][0]["guess"] == "QUEEN" and not record["attempts"][0]["correct"]
    assert set(seen[0]) == {"id", "direction", "row", "col", "length", "clue", "letters",
                            "solved", "can_play"}
    assert all("ALBUM" not in json.dumps(clue).upper() for clue in seen)


def test_no_fitting_answer_is_a_blank_without_a_second_request(sample, tmp_path):
    script, record, official = play(sample, tmp_path, ("3A", "ALBUM"), ("4D", "CRICKE", "BAT"),
                                    ("2D",), ("6D",))
    assert [a["guess"] for a in official["attempts"]] == ["ALBUM", "", "", ""]
    assert len(script.requests) == 4 and official["gave_up"] is True
    assert record["attempts"][1]["answers"] == ["CRICKE", "BAT"]


def test_choosing_a_closed_clue_costs_a_miss(sample, tmp_path):
    script, _, official = play(sample, tmp_path, ("99Z", "ALBUM"), ("2D",), ("6D",))
    assert len(script.requests) == 3 and official["gave_up"] is True
    assert official["attempts"][0]["guess"] == ""


def test_counting_misses_where_the_player_named_the_answer(sample, tmp_path):
    _, record, _ = play(sample, tmp_path, ("3A", "QUEEN", "ALBUM"), ("2D",), ("6D",))
    record["attempts"][1]["reason"] = "Maybe wicket, but too long"
    misses, in_reason, in_list = player_trial.named_but_missed([record], sample)
    assert (len(misses), [m[1] for m in in_reason], [m[1] for m in in_list]) == (
        3, ["WICKET"], ["ALBUM"])


@pytest.mark.parametrize("persona, limit", MISS_LIMITS.items())
def test_blanks_end_the_game_at_the_persona_limit(sample, tmp_path, persona, limit):
    moves = [(w["id"], "") for w in sample["words"]][:limit]
    _, _, official = play(sample, tmp_path, *moves, persona=persona)
    assert len(official["attempts"]) == limit and official["gave_up"] is True


# ----- Frozen -----

def test_the_player_is_frozen(sample, tmp_path):
    """Fails if the prompt, model, settings, persona rules or guess-picking code change.

    Frozen on 31 December 2026, before the first official round. Do not update the value to
    make this pass: a changed player means every official round has to be run again.
    """
    parts = [str(player.MAX_ANSWERS), json.dumps(MISS_LIMITS)]
    parts += [inspect.getsource(part) for part in (
        player.AiPlayer, player.news_for, player.turn_text, player.numbered,
        player.first_that_fits)]
    for persona in INTERESTS:
        script, _, _ = play(sample, tmp_path, *solve_all(sample), persona=persona)
        parts.append(json.dumps(script.requests, sort_keys=True))  # all that Claude is sent
    fingerprint = hashlib.sha256("".join(parts).encode()).hexdigest()[:16]
    assert fingerprint == "e1067ee4edf1c793"


# ----- The test puzzle -----

def made_up_clue_set():
    words = {"sports": ["TROPHY", "WICKET", "MEDAL", "KEEPER", "RELAY", "STADIUM"],
             "entertainment": ["ALBUM", "ACTOR", "SINGER", "TRAILER", "CONCERT"],
             "current_affairs": ["BUDGET", "MERGER", "ELECTION", "TARIFF", "SENATE", "TREATY"]}
    pairs = [(t, w) for t, group in words.items() for w in group]
    # The entertainment words come from only two stories, as on 20 December.
    story = {w: (n % 2 + 100 if t == "entertainment" else n) for n, (t, w) in enumerate(pairs)}
    return {"news_date": "2026-12-20",
            "articles": {"A1": {"title": "Made up", "url": "https://a.example/1"}},
            "answers": [{"answer": w, "topic": t} for t, w in pairs],
            "clues": [{"answer": w, "article_id": "A1", "story_id": story[w], "type": kind,
                       "clue": f"Made-up {kind} hint {n}",
                       "problems": {"facts": "bad"} if kind == "detail" else {}}
                      for n, (_, w) in enumerate(pairs) for kind in ("familiar", "detail")]}, story


def test_the_test_puzzle_follows_the_rules(official_check):
    clue_set, story = made_up_clue_set()
    puzzle = player_trial.build_test_puzzle(clue_set)
    answers = [w["answer"] for w in puzzle["words"]]
    assert len({story[a] for a in answers}) == 8
    topics = [w["topic"] for w in puzzle["words"]]
    assert sorted(topics.count(t) for t in config.NEWS_CATEGORIES) == [2, 3, 3]
    assert all("familiar" in w["clue"] for w in puzzle["words"])  # dropped clues are not used
    assert puzzle["puzzle_id"].startswith("TEST-DATA")
    plays = [{"persona": p, "attempts": [], "gave_up": False, "words_solved": 0} for p in INTERESTS]
    assert official_check({**puzzle, "plays": plays}) == []


# ----- Public files -----

LONG_ARTICLE = [{"body": " ".join(f"word{n}" for n in range(200))}]


@pytest.mark.parametrize("secret, found", [
    ("C:\\projects\\news", "path"), ("D:/projects/news", "path"), ("/home/someone/news", "path"),
    (str(Path.home()), "path"), ("sk-ant-abc", "key"), (player.SYSTEM, "prompt"),
    (LONG_ARTICLE[0]["body"], "article"),
    (" ".join(LONG_ARTICLE[0]["body"].split()[33:70]), "article"),
])
def test_private_content_is_never_saved(tmp_path, secret, found):
    path = tmp_path / "run.json"
    with pytest.raises(saved_run.PrivateDataError, match=found):
        saved_run.save_run(path, {"games": [{"reason": secret}]}, LONG_ARTICLE)
    assert not path.exists()


def test_links_and_short_quotes_can_be_saved(tmp_path):
    quote = " ".join(LONG_ARTICLE[0]["body"].split()[:25])
    saved_run.save_run(tmp_path / "run.json", {"url": "https://a.example/home/x", "quote": quote},
                       LONG_ARTICLE)


def test_every_file_in_outputs_is_safe_to_publish():
    files = [f for f in (Path(__file__).parents[1] / "outputs").rglob("*") if f.is_file()]
    assert files
    for file in files:
        assert saved_run.private_problem(file.read_text(encoding="utf-8")) is None, file.name
