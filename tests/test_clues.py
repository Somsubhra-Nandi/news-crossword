"""Answers, clues and the clue check, tested with made-up Claude replies. Nothing is paid for."""
import json
from types import SimpleNamespace as Obj

import pytest

from crossword import ai, candidates, clues, config

DAY = {
    "news_date": "2026-12-20",
    "corpus_id": "test",
    "articles": [
        {"title": "Mumbai win the final", "topic": "sports", "url": "https://a.example/1",
         "body": "Captain Rohit lifted the trophy at Wankhede on Sunday night."},
        {"title": "Film crosses 100 crore", "topic": "entertainment", "url": "https://a.example/2",
         "body": "The film Toofan was shot in Jaipur over ninety days."},
        {"title": "Gold rates today", "topic": "current_affairs", "url": "https://a.example/3",
         "body": "Gold prices in Chennai rose a little on Sunday morning."},
    ],
}
ARTICLES = candidates.number_articles(DAY)
MARKS = {"A1": {"story_id": 1, "skip": "none"}, "A2": {"story_id": 2, "skip": "none"},
         "A3": {"story_id": 3, "skip": "weak"}}
ROHIT = {"answer": "ROHIT", "article_id": "A1", "quote": "Captain Rohit lifted the trophy",
         "full_name": "Rohit Sharma"}
JAIPUR = {"answer": "JAIPUR", "article_id": "A2", "quote": "Toofan was shot in Jaipur",
          "full_name": ""}


class FakeClient:
    """Stands in for Anthropic. It gives the prepared replies in order and keeps the requests."""

    def __init__(self, *replies, stop_reason="end_turn", output_tokens=100):
        self.replies, self.requests = list(replies), []
        self.stop_reason, self.output_tokens = stop_reason, output_tokens
        self.messages = Obj(create=self.create)

    def create(self, **request):
        self.requests.append(request)
        usage = Obj(input_tokens=1000, cache_creation_input_tokens=2000,
                    cache_read_input_tokens=None, output_tokens=self.output_tokens)
        return Obj(content=[Obj(type="thinking"), Obj(type="text", text=json.dumps(self.replies.pop(0)))],
                   usage=usage, stop_reason=self.stop_reason)


def ask(claude, prompt="hello", model=config.CREATOR_MODEL, **options):
    return claude.ask("test", model, "system", prompt, {}, 1000, **options)


# ----- Calling Claude -----

def test_a_repeated_question_is_free(tmp_path):
    client = FakeClient({"n": 1}, {"n": 2})
    first = ai.Claude("2026-12-20", tmp_path, client)
    assert ask(first) == {"n": 1}
    again = ai.Claude("2026-12-20", tmp_path, client)  # a new run
    assert ask(again) == {"n": 1}
    assert again.spent == 0 and len(client.requests) == 1
    assert ask(again, "something else") == {"n": 2}


def test_cost_and_tokens_are_logged(tmp_path):
    claude = ai.Claude("2026-12-20", tmp_path, FakeClient({}))
    ask(claude)
    expected = (1000 * 2 + 2000 * 2.5 + 100 * 10) / 1_000_000
    assert claude.spent == pytest.approx(expected)
    assert ai.project_total(tmp_path) == pytest.approx(expected)
    entry = json.loads((tmp_path / "ai_log.jsonl").read_text())
    assert (entry["input_tokens"], entry["cache_write_tokens"], entry["output_tokens"]) == (1000, 2000, 100)


def test_the_run_limit_stops_a_call_before_it_is_sent(tmp_path):
    client = FakeClient({}, {})
    claude = ai.Claude("2026-12-20", tmp_path, client)
    claude.spent = config.RUN_LIMIT - 0.001
    with pytest.raises(ai.BudgetError, match="this run"):
        ask(claude)
    assert client.requests == []


def test_the_project_limit_counts_earlier_runs(tmp_path):
    (tmp_path / "ai_log.jsonl").write_text(json.dumps({"cost_usd": config.PROJECT_LIMIT}) + "\n")
    client = FakeClient({})
    with pytest.raises(ai.BudgetError, match="the project"):
        ask(ai.Claude("2026-12-20", tmp_path, client))
    assert client.requests == []


def test_an_unfinished_reply_is_paid_for_but_not_saved(tmp_path):
    claude = ai.Claude("2026-12-20", tmp_path, FakeClient({}, stop_reason="max_tokens"))
    with pytest.raises(ai.AiError, match="max_tokens"):
        ask(claude)
    assert claude.spent > 0
    assert not (tmp_path / "2026-12-20").exists()


def test_thinking_settings_and_cached_text(tmp_path):
    client = FakeClient({}, {})
    claude = ai.Claude("2026-12-20", tmp_path, client)
    ask(claude, shared="long article text")
    ask(claude, model=config.CHECKER_MODEL)
    sonnet, haiku = client.requests
    assert sonnet["thinking"] == {"type": "adaptive"}
    assert sonnet["output_config"]["effort"] == "low"
    assert haiku["thinking"] == {"type": "disabled"}
    first = sonnet["messages"][0]["content"][0]
    assert first["text"] == "long article text" and first["cache_control"] == {"type": "ephemeral"}


# ----- Answers -----

def problem(answers=(), **changes):
    s = {**ROHIT, **changes}
    return candidates.problem_with(s["answer"], s["article_id"], s["quote"], ARTICLES, MARKS,
                                   list(answers))


@pytest.mark.parametrize("changes, reason", [
    ({}, None),
    ({"quote": "Captain  Rohit lifted\nthe trophy"}, None),  # spacing may differ
    ({"answer": "RO"}, "not 3-9 letters A-Z"),
    ({"answer": "ROHIT SHARMA"}, "not 3-9 letters A-Z"),
    ({"answer": "WANKHEDES"}, "answer is not in the article"),
    ({"answer": "TROPH"}, "answer is not in the article"),  # only part of a word
    ({"quote": "Captain Rohit raised the trophy"}, "quote is not in the article"),
    ({"quote": "trophy at Wankhede on Sunday"}, "quote does not contain the answer"),
    ({"article_id": "A9"}, "unknown article"),
    ({"answer": "CHENNAI", "article_id": "A3", "quote": "Gold prices in Chennai"},
     "article skipped: weak"),
])
def test_answers_are_checked_by_code(changes, reason):
    assert problem(**changes) == reason


def test_repeats_and_full_stories_are_refused():
    assert problem([{"answer": "ROHIT", "story_id": 5}]) == "same answer twice"
    two = [{"answer": "ONE", "story_id": 1}, {"answer": "TWO", "story_id": 1}]
    assert problem(two) == "story already has enough answers"


def pick_reply(*answers):
    return {"articles": [{"id": key, **mark} for key, mark in MARKS.items()],
            "answers": list(answers), "clues": []}


def test_too_few_answers_means_exactly_one_more_try(tmp_path):
    client = FakeClient(pick_reply(ROHIT), pick_reply(JAIPUR))
    found, _, _ = candidates.pick_answers(ai.Claude("2026-12-20", tmp_path, client), ARTICLES)
    assert [a["answer"] for a in found] == ["ROHIT", "JAIPUR"]
    assert "Do not repeat these words: ROHIT" in client.requests[1]["messages"][0]["content"][1]["text"]
    # The long article text is identical, so the second call reads it from the cache.
    texts = [r["messages"][0]["content"][0]["text"] for r in client.requests]
    assert texts[0] == texts[1]


def test_a_short_topic_asks_for_what_its_stories_can_still_give():
    assert candidates.short_topics(ARTICLES, MARKS, []) == {"sports": 2, "entertainment": 2}
    full = [{"topic": "sports", "story_id": 1}] * 2 + [{"topic": "entertainment", "story_id": 2}] * 2
    assert candidates.short_topics(ARTICLES, MARKS, full) == {}  # no story has room left


def test_one_topic_cannot_crowd_out_the_others():
    crowd = [{"answer": f"W{n}", "topic": "sports", "story_id": 50 + n}
             for n in range(config.MAX_ANSWERS_PER_TOPIC)]
    assert problem(crowd) == "topic already has enough answers"


def test_in_headline_looks_at_every_headline(tmp_path):
    mumbai = {"answer": "MUMBAI", "article_id": "A1", "quote": "Mumbai win the final",
              "full_name": ""}
    client = FakeClient(pick_reply(mumbai, JAIPUR), pick_reply())
    found, _, _ = candidates.pick_answers(ai.Claude("2026-12-20", tmp_path, client), ARTICLES)
    assert [a["in_headline"] for a in found] == [True, False]


# ----- Clues -----

def clue(text="He raised the cup at Wankhede", answer="ROHIT", key="A1", story=1, kind="familiar",
         quote="Captain Rohit lifted the trophy", full_name=""):
    return {"id": f"{answer}-{kind}", "type": kind, "answer": answer, "article_id": key,
            "story_id": story, "full_name": full_name, "clue": text, "quote": quote,
            "rewritten": False}


@pytest.mark.parametrize("text, answer, full_name, reason", [
    ("He raised the cup at Wankhede", "ROHIT", "Rohit Sharma", None),
    ("Rohit's big night", "ROHIT", "", "contains the answer"),
    ("Pro hit of the season", "ROHIT", "", "contains the answer"),  # hidden across words
    ("Bank with new branches", "BANKS", "", "gives away part"),
    ("Joe who passed Ponting", "ROOT", "Joe Root", "another part of the name (Joe)"),
    ("Deve, a former PM", "GOWDA", "H D Deve Gowda", "another part of the name (Deve)"),
    ("Joey's favourite captain", "ROOT", "Joe Root", "quote is not"),  # Joey is not Joe
    ("Group chaired by a tycoon", "VEDANTA", "Vedanta Group", "quote is not"),  # Group is allowed
    ("Boxer who changed weight class", "ZAREEN", "Nikhat Zareen", "Nikhat has as many letters"),
    ("Surname of a boxer who changed class", "ZAREEN", "Nikhat Zareen", "quote is not"),
    ("First name of a boxer in form", "NIKHAT", "Nikhat Zareen", "quote is not"),
    ("Dubai's towering Burj ___", "KHALIFA", "", "fill-in-the-blank"),
    ("Complete the name: Burj", "KHALIFA", "", "fill-in-the-blank"),
    (" ".join(["word"] * 14), "ROHIT", "", "14 words"),
    ("", "ROHIT", "", "0 words"),
])
def test_clue_faults_code_can_see(text, answer, full_name, reason):
    quote = "Captain Rohit lifted the trophy" if answer == "ROHIT" else "not in the article at all"
    found = clues.code_problem(clue(text, answer, quote=quote, full_name=full_name),
                               ARTICLES["A1"]["body"])
    assert found is None if reason is None else reason in found


def test_the_two_clues_must_use_different_facts():
    first = {**clue(), "problems": {}}
    same = clue("Wankhede saw him with the raised cup", kind="detail")
    other = clue("Sunday was his night", kind="detail")  # another fact from the same quote
    assert clues.same_fact_problem(same, first) == "uses the same fact as the other clue"
    assert clues.same_fact_problem(other, first) is None
    assert clues.same_fact_problem(same, {**first, "problems": {"code": "bad"}}) is None
    assert clues.same_fact_problem(same, None) is None


def test_clues_from_one_story_are_never_checked_together():
    many = [clue(story=n % 3) for n in range(9)]
    batches = clues.split_batches(many)
    assert sum(map(len, batches)) == 9
    assert all(len({c["story_id"] for c in batch}) == len(batch) for batch in batches)


def test_batches_have_a_size_limit():
    batches = clues.split_batches([clue(story=n) for n in range(25)])
    assert [len(b) for b in batches] == [10, 10, 5]


def test_ranks():
    guesses = clues.tidy_guesses(["Virat", "virat", "Dhoni!", "Hardik", "Rohit"], 5)
    assert guesses == ["VIRAT", "DHONI", "ROHIT"]
    assert clues.rank_of("ROHIT", guesses) == 3
    assert clues.rank_of("SMITH", guesses) is None


class Checker:
    """A made-up Claude. It answers by step and by clue text, whatever the batches are."""

    def __init__(self, wrong=(), known=(), unsupported=(), pick=None, written=(), rewritten=()):
        self.wrong, self.known, self.unsupported = wrong, known, unsupported
        self.replies = {"pick answers": pick, "pick more answers": pick_reply(),
                        "write clues": {"clues": list(written)},
                        "rewrite clues": {"clues": list(rewritten)}}
        self.answers = {c["clue"]: c["answer"] for c in [*written, *rewritten]}
        self.calls = []

    def ask(self, label, model, system, prompt, schema, max_tokens, shared=""):
        self.calls.append(Obj(label=label, model=model, everything=system + shared + prompt))
        if not label.startswith("check"):
            return self.replies[label]
        found = []
        for line in prompt.splitlines():
            text = next((t for t in self.answers if line.startswith("Q") and t in line), None)
            if text is None:
                continue
            item = {"id": line.split(".")[0]}
            if label == "check facts":
                item.update(check="compared", supported=text not in self.unsupported)
            else:
                right = text not in self.wrong if label.endswith("article") else text in self.known
                item["guesses"] = [self.answers[text]] if right else ["NOPE"]
            found.append(item)
        return {"clues": found}

    def count(self, label):
        return sum(call.label == label for call in self.calls)


def written(answer, kind, text, quote, hard=False):
    return {"answer": answer, "type": kind, "clue": text, "quote": quote, "hard": hard}


HERO = written("ROHIT", "familiar", "He raised the cup at Wankhede", ROHIT["quote"])
NIGHT = written("ROHIT", "detail", "Sunday was his night", "at Wankhede on Sunday night")
PINK = written("JAIPUR", "familiar", "Where a hit film was made", JAIPUR["quote"])
NINETY = written("JAIPUR", "detail", "Long shoot happened here", "over ninety days")


def run(**changes):
    fake = Checker(**{"pick": pick_reply(ROHIT, JAIPUR), "written": [HERO, NIGHT, PINK, NINETY],
                      **changes})
    result = clues.make_clues(fake, DAY)
    return fake, {c["id"]: c for c in result["clues"]}, result


def test_good_clues_are_kept_without_a_rewrite():
    fake, by_id, result = run()
    assert len(by_id) == 4 and not any(c["problems"] for c in by_id.values())
    assert fake.count("rewrite clues") == 0
    assert {a["answer"]: a["story_id"] for a in result["answers"]} == {"ROHIT": 1, "JAIPUR": 2}


def test_guessable_without_news_fails_only_detail_clues():
    _, by_id, _ = run(known=[HERO["clue"], NIGHT["clue"]])
    assert by_id["ROHIT-familiar"]["problems"] == {}
    assert list(by_id["ROHIT-detail"]["problems"]) == ["no_news"]


def test_the_headline_check_never_fails_a_clue():
    _, by_id, _ = run()  # nothing is guessed from the headlines
    assert all(c["ranks"]["headlines"] is None and not c["problems"] for c in by_id.values())


def test_a_clue_gets_one_rewrite_even_if_the_new_one_fails_another_check():
    new = written("JAIPUR", "detail", "Film crews spent three months here", "over ninety days")
    fake, by_id, result = run(wrong=[NINETY["clue"]], unsupported=[new["clue"]], rewritten=[new])
    item = by_id["JAIPUR-detail"]
    assert list(item["first_version"]["problems"]) == ["article"]
    assert item["clue"] == new["clue"] and list(item["problems"]) == ["facts"]
    assert fake.count("rewrite clues") == 1
    clues.print_table(result)


def test_all_problems_and_the_other_clue_are_sent_for_the_rewrite():
    fake, _, _ = run(wrong=[NIGHT["clue"]], unsupported=[NIGHT["clue"]])
    request = next(c for c in fake.calls if c.label == "rewrite clues").everything
    assert "had no answer; article does not support it" in request
    assert f"must not reuse: {HERO['clue']}" in request
    assert "never use: Sharma" in request


def test_a_clue_that_is_not_rewritten_stays_dropped():
    _, by_id, _ = run(unsupported=[PINK["clue"]])
    assert by_id["JAIPUR-familiar"]["problems"] and not by_id["JAIPUR-familiar"]["rewritten"]


def test_hard_clues_are_marked_and_shown(capsys):
    hard = {**NINETY, "hard": True}
    fake, by_id, result = run(written=[{**HERO, "hard": True}, NIGHT, PINK, hard])
    assert [name for name, c in by_id.items() if c["hard"]] == ["JAIPUR-detail"]  # never a familiar one
    clues.print_table(result)
    assert "detail, HARD | Long shoot happened here" in capsys.readouterr().out
    request = next(c for c in fake.calls if c.label == "write clues").everything
    assert "Never force it" in request and "not an obscure name" in request
    # The checker is not told which clues are meant to be hard.
    assert not any("hard" in c.everything.lower() for c in fake.calls if c.label.startswith("check"))


def test_a_rewrite_may_give_up_on_a_hard_clue():
    new = written("JAIPUR", "detail", "Film crews spent three months here", "over ninety days")
    fake, by_id, _ = run(written=[HERO, NIGHT, PINK, {**NINETY, "hard": True}], wrong=[NINETY["clue"]],
                         rewritten=[new])
    assert "- detail, hard | JAIPUR" in next(c for c in fake.calls if c.label == "rewrite clues").everything
    assert by_id["JAIPUR-detail"]["first_version"]["hard"] and not by_id["JAIPUR-detail"]["hard"]


def test_a_clue_set_is_made_once_then_reused(tmp_path):
    fake = Checker(pick=pick_reply(ROHIT, JAIPUR), written=[HERO, NIGHT, PINK, NINETY])
    assert clues.load_clue_set(DAY, data_dir=tmp_path) is None  # nothing saved, nothing spent
    made = clues.load_clue_set(DAY, fake, tmp_path)
    calls = len(fake.calls)
    assert clues.load_clue_set(DAY, fake, tmp_path) == made
    assert len(fake.calls) == calls


def test_a_clue_set_from_other_articles_is_refused(tmp_path):
    fake = Checker(pick=pick_reply(ROHIT, JAIPUR), written=[HERO, NIGHT, PINK, NINETY])
    clues.load_clue_set(DAY, fake, tmp_path)
    with pytest.raises(ai.AiError, match="different articles"):
        clues.load_clue_set({**DAY, "corpus_id": "changed"}, fake, tmp_path)


def test_a_missing_fact_verdict_counts_as_unsupported():
    item = clue()
    clues.check_facts(Obj(ask=lambda *a: {"clues": []}), [item], ARTICLES)
    assert item["fact_check"]["supported"] is False


def test_the_blind_check_never_sees_the_answer():
    fake, _, _ = run()
    checks = [c for c in fake.calls if c.label.startswith("check")]
    assert {c.model for c in checks} == {config.CHECKER_MODEL}
    for call in (c for c in checks if c.label.startswith("check clues")):
        text = call.everything
        if call.label.endswith("article"):  # only where the article itself has it
            assert text.lower().count("rohit") == text.count("Captain Rohit")
        else:
            assert "rohit" not in text.lower() and "jaipur" not in text.lower()
            assert ("Mumbai win the final" in text) == call.label.endswith("headlines")


def test_the_command_does_not_spend_without_run(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["clues", "2026-12-20"])
    monkeypatch.setattr(clues, "load_day", lambda day: DAY)
    monkeypatch.setattr(clues, "Claude", lambda *a: pytest.fail("Claude was used"))
    monkeypatch.setattr(clues, "project_total", lambda: 0.0)
    monkeypatch.setattr(clues, "load_clue_set", lambda day: None)
    monkeypatch.setattr("sys.stdout.reconfigure", lambda **k: None, raising=False)
    clues.main()
    assert "Add --run to start" in capsys.readouterr().out
