"""News fetching, tested with made-up API answers. No test uses the network."""
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import pytest

from crossword import config, news

DAY = date(2026, 12, 20)
LATER = datetime(2027, 1, 10, tzinfo=timezone.utc)  # a "now" when every day is over
_next_id = iter(range(1, 1_000_000))


SITES = config.NEWS_SITES
SECTION = {"sports": "sports", "entertainment": "entertainment", "politics": "politics",
           "business": "business", "technology": "technology"}


def raw_article(published="2026-12-20T06:00:00Z", section="sports", site=None, words=300,
                **changes):
    """One article in the shape Free News API documents. Every headline is unique."""
    n = next(_next_id)
    site = site or SITES[n % len(SITES)]
    article = {
        "id": f"id-{n}",
        "url": f"https://{site}/{section}/story-{n}/",
        "title": f"Headline{n} alpha{n} bravo{n} charlie{n}",
        "description": "A made-up summary",
        "text": "word " * words + "end.",
        "published_at": published,
        "date_source": "jsonld",
        "crawled_at": "2026-12-22T00:00:00Z",
        "host": site,
        "lang": "en",
        "country": "IN",
    }
    return {**article, **changes}


class FakeApi(news.FreeNewsApi):
    """The real client, with only the network call replaced."""

    def __init__(self, articles, left=3000):
        super().__init__("fake-key")
        self.articles, self.left, self.requests = articles, left, []

    def _send(self, params):
        self.requests.append(params)
        self.left -= 1
        found = [a for a in self.articles if a["host"] == params["host"]]
        page = found[params["offset"]:params["offset"] + params["size"]]
        return {"total": len(found), "results": page}, {"X-Quota-Remaining": str(self.left)}


def full_day(published="2026-12-20T06:00:00Z"):
    """Enough good articles for every topic."""
    return [raw_article(published, section) for section in SECTION.values() for _ in range(26)]


def load(api, folder, day=DAY, **options):
    return news.load_day(day, api, data_dir=folder, now=LATER, **options)


def pooled(*raws):
    return [news.FreeNewsApi.tidy(raw) for raw in raws]


# ----- IST dates -----

@pytest.mark.parametrize("utc, on_the_day", [
    ("2026-12-19T18:29:59Z", False),  # 23:59:59 IST on the 19th
    ("2026-12-19T18:30:01Z", True),   # 00:00:01 IST on the 20th
    ("2026-12-20T18:29:59Z", True),   # 23:59:59 IST on the 20th
    ("2026-12-20T18:30:01Z", False),  # 00:00:01 IST on the 21st
])
def test_the_day_is_decided_at_midnight_ist(tmp_path, utc, on_the_day):
    edge = raw_article(utc)
    pool = news.fetch_pool(DAY, FakeApi(full_day() + [edge]), tmp_path)
    assert (edge["id"] in {a["id"] for a in pool["articles"]}) is on_the_day
    assert pool["skipped"].get("published on another IST day", 0) == (0 if on_the_day else 1)


def test_asks_for_exactly_one_ist_day_in_utc(tmp_path):
    api = FakeApi(full_day())
    news.fetch_pool(DAY, api, tmp_path)
    assert [r["host"] for r in api.requests] == config.NEWS_SITES
    request = api.requests[0]
    assert (request["from"], request["to"]) == ("2026-12-19T18:30:00Z", "2026-12-20T18:30:00Z")
    assert (request["lang"], request["full_text"]) == ("en", "true")


@pytest.mark.parametrize("changes, problem", [
    ({}, None),
    ({"published_at": None}, "no reliable publication time"),
    ({"published_at": "not a time"}, "no reliable publication time"),
    ({"date_source": "crawled"}, "no reliable publication time"),
    ({"date_source": "extracted"}, "no reliable publication time"),
    ({"date_source": None}, None),  # what the live API really sends
    # Guessed times: the moment the article was found, or midnight (UTC or IST) for "that day".
    ({"crawled_at": "2026-12-20T06:00:00Z"}, "no reliable publication time"),
    ({"published_at": "2026-12-20T00:00:00Z"}, "no reliable publication time"),
    ({"published_at": "2026-12-19T18:30:00Z"}, "no reliable publication time"),
    # Indian time wrongly labelled UTC: "published" 5.5 hours ahead, after it was found.
    ({"crawled_at": "2026-12-20T00:31:00Z"}, "publication time in the future"),
])
def test_bad_times_are_rejected(tmp_path, changes, problem):
    odd = raw_article(**changes)
    assert news.read_time(odd)[1] == problem
    pool = news.fetch_pool(DAY, FakeApi(full_day() + [odd]), tmp_path)
    assert (odd["id"] in {a["id"] for a in pool["articles"]}) is (problem is None)
    assert pool["skipped"] == ({problem: 1} if problem else {})


def test_sites_with_wrong_times_are_not_used():
    assert not {"www.thehindu.com", "www.indiatoday.in", "www.crictracker.com"} & set(config.NEWS_SITES)


def test_other_days_are_never_saved(tmp_path):
    tomorrow = raw_article("2026-12-20T20:00:00Z", title="Secret headline from tomorrow")
    load(FakeApi(full_day() + [tomorrow]), tmp_path)
    for file in tmp_path.rglob("*.json*"):
        assert "Secret headline" not in file.read_text(encoding="utf-8")


# ----- Lock -----

@pytest.mark.parametrize("locked", [
    date(2026, 12, 28), date(2026, 12, 29), date(2026, 12, 30), date(2026, 12, 31),
    date(2027, 1, 2)])
def test_held_out_days_are_refused(tmp_path, locked):
    api = FakeApi(full_day())
    with pytest.raises(news.LockedDateError):
        load(api, tmp_path, locked)
    with pytest.raises(news.LockedDateError):
        load(api, tmp_path, locked, refetch=True)
    assert api.requests == []
    assert list(tmp_path.iterdir()) == []


def test_final_evaluation_option_unlocks_a_held_out_day(tmp_path):
    articles = [{**a, "crawled_at": "2026-12-30T00:00:00Z"}
                for a in full_day("2026-12-28T06:00:00Z")]
    day = load(FakeApi(articles), tmp_path, date(2026, 12, 28), final_evaluation=True)
    assert day["news_date"] == "2026-12-28"


def test_a_saved_held_out_day_stays_locked(tmp_path):
    folder = tmp_path / "2026-12-28"
    folder.mkdir()
    (folder / "articles.json").write_text("{}", encoding="utf-8")
    with pytest.raises(news.LockedDateError):
        load(None, tmp_path, date(2026, 12, 28))


def test_learning_and_debugging_days_are_not_locked():
    for day in range(20, 28):
        news.check_date_allowed(date(2026, 12, day), now=LATER)


def test_a_day_must_be_fully_visible_on_the_free_plan():
    # The 20th ends at 18:30 UTC, and its last article appears 24 hours after that.
    with pytest.raises(news.NewsError, match="from 22 December 2026, 00:00 IST"):
        news.check_date_allowed(DAY, now=datetime(2026, 12, 21, 18, 29, tzinfo=timezone.utc))
    news.check_date_allowed(DAY, now=datetime(2026, 12, 21, 18, 30, tzinfo=timezone.utc))


def test_2_january_can_be_fetched_on_the_evening_of_3_january():
    day = date(2027, 1, 2)
    evening = datetime(2027, 1, 3, 12, 30, tzinfo=timezone.utc)  # 18:00 IST
    news.check_date_allowed(day, final_evaluation=True, now=evening)
    with pytest.raises(news.NewsError, match="from 03 January 2027, 18:00 IST"):
        news.check_date_allowed(day, final_evaluation=True, now=evening - timedelta(minutes=1))
    with pytest.raises(news.LockedDateError):
        news.check_date_allowed(day, now=evening)


def test_latest_article_time_is_recorded(tmp_path):
    late = raw_article("2026-12-20T17:00:00Z")
    day = load(FakeApi(full_day() + [late]), tmp_path)
    assert day["latest_article_ist"] == "2026-12-20T22:30:00+05:30"


# ----- Saving and points -----

def test_a_saved_day_never_calls_the_api_again(tmp_path):
    api = FakeApi(full_day())
    first = load(api, tmp_path)
    calls = len(api.requests)
    assert load(api, tmp_path) == first
    assert load(api, tmp_path, rechoose=True) == first
    assert len(api.requests) == calls
    load(api, tmp_path, refetch=True)
    assert len(api.requests) == 2 * calls


def test_every_request_is_logged(tmp_path):
    big_site = [raw_article(site=SITES[0]) for _ in range(250)]
    api = FakeApi(big_site)
    pool = news.fetch_pool(DAY, api, tmp_path)
    assert [r["offset"] for r in api.requests[:4]] == [0, 100, 200, 0]
    assert len(pool["articles"]) == 250
    assert news.requests_used(tmp_path) == len(api.requests) == len(SITES) + 2
    assert news.requests_left(tmp_path) == api.left
    assert "fake-key" not in (tmp_path / "request_log.jsonl").read_text(encoding="utf-8")


def test_articles_beyond_the_page_limit_are_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MAX_PAGES_PER_SITE", 2)
    pool = news.fetch_pool(DAY, FakeApi([raw_article(site=SITES[0]) for _ in range(250)]), tmp_path)
    assert pool["skipped"] == {"beyond the page limit": 50}


def test_stops_before_starting_a_day_it_cannot_afford(tmp_path):
    news.log_request(tmp_path, DAY, "earlier", 1, 100)
    api = FakeApi(full_day())
    worst_case = len(SITES) * config.MAX_PAGES_PER_SITE
    with pytest.raises(news.NewsError, match=f"could need {worst_case} API requests but only 100"):
        load(api, tmp_path)
    assert api.requests == []


def test_stops_midway_if_requests_were_used_elsewhere(tmp_path):
    api = FakeApi(full_day(), left=2)  # we expect 3,000; the API knows better
    with pytest.raises(news.NewsError, match="only 0 are left"):
        load(api, tmp_path)
    assert len(api.requests) == 2


def test_requests_renew_each_month(tmp_path):
    news.log_request(tmp_path, DAY, "a site", 1, 0)
    assert news.requests_left(tmp_path) == 0
    assert news.requests_left(tmp_path, now=datetime(2099, 1, 1, tzinfo=timezone.utc)) == 3000


def test_missing_request_count_is_not_invented(tmp_path):
    news.log_request(tmp_path, DAY, "a site", 1, None)
    entry = json.loads((tmp_path / "request_log.jsonl").read_text(encoding="utf-8"))
    assert entry["requests_left"] is None
    assert news.requests_left(tmp_path) == 2999


def test_too_little_news_fails_clearly(tmp_path):
    few = [raw_article(section=section) for section in SECTION.values()]
    with pytest.raises(news.NewsError, match="only 1 usable sports"):
        load(FakeApi(few), tmp_path)


# ----- Choosing -----

@pytest.mark.parametrize("changes, reason", [
    ({"title": "India vs Australia live updates: day two"}, "live blog"),
    ({"url": "https://a.example/live-blog/final"}, "live blog"),
    ({"title": "Horoscope today: what the stars say"}, "horoscope"),
    ({"title": "Dream11 team for tonight"}, "betting or odds"),
    ({"title": "Final: best odds and betting tips"}, "betting or odds"),
    ({"url": "https://a.example/fantasy-cricket-tips/final/"}, "betting or odds"),
    ({"title": "Stars at the awards, in pics"}, "photo gallery"),
    ({"url": "https://a.example/photos/awards"}, "photo gallery"),
    ({"url": "https://a.example/press-release/new-phone"}, "press release"),
    ({"text": "(ANI Press Release) " + "word " * 300 + "end."}, "press release"),
    ({"text": None}, "no text from the API"),
    ({"text": "word " * 300 + "and then the"}, "text cut off"),
    ({"text": "word " * 300 + "and then..."}, "text cut off"),
    ({"text": "word " * 300 + "Subscribe to continue reading."}, "text cut off"),
    ({"url": "https://a.example/hindi/sports/story"}, "not in English"),
    ({"url": "https://a.example/india/story"}, "topic unclear from the web address"),
    ({"title": "5 thoughtful secret Santa gifts I have given"}, "shopping guide or gift list"),
    ({"title": "Best phones to buy this month"}, "shopping guide or gift list"),
    ({"url": "https://a.example/opinion/columnists/story"}, "opinion piece"),
    ({"title": "Opinion | Why cricket needs a rest"}, "opinion piece"),
    ({"text": "word " * 300 + "The views expressed are personal"}, "opinion piece"),
    ({"title": "Captain praises gifted young bowler"}, None),
    ({"title": "Government to edit its opinion on tax"}, None),
    ({"words": 50}, "too short"),
    ({"words": 5000}, "too long"),
    ({"title": "Side wins against all odds as lives change"}, None),
    ({}, None),
])
def test_unwanted_articles(changes, reason):
    assert news.reject_reason(pooled(raw_article(**changes))[0]) == reason


@pytest.mark.parametrize("raw, cleaned", [
    ("It ended.\ufffd\ufffd", "It ended."),
    ("It ended.\u200b \n", "It ended."),
    ("It ended.\nAlso read: Another story\nA third story", "It ended."),
    ("It ended.\nALSO READ:", "It ended."),
    # A link in the middle of an article must not remove what follows it.
    ("Start.\nAlso read: Another story\n" + "word " * 60 + "end.",
     "Start.\nAlso read: Another story\n" + "word " * 60 + "end."),
    ("It stops in the mid", "It stops in the mid"),
])
def test_article_endings_are_cleaned(raw, cleaned):
    assert news.clean_text(raw) == cleaned
    assert news.is_cut_off(news.clean_text(raw)) is cleaned.endswith("mid")


def test_html_codes_are_decoded_in_new_and_saved_headlines(tmp_path):
    assert pooled(raw_article(title="Kapoor&#8217;s A &amp; B"))[0]["title"] == "Kapoor\u2019s A & B"
    api = FakeApi(full_day())
    load(api, tmp_path)
    pool_file = tmp_path / "2026-12-20" / "pool.json"  # a day saved before codes were decoded
    pool_file.write_text(pool_file.read_text(encoding="utf-8").replace("Headline", "It&#8217;s "),
                         encoding="utf-8")
    day = load(api, tmp_path, rechoose=True)
    assert all(a["title"].startswith("It\u2019s ") for a in day["articles"])


def test_html_is_removed_from_headlines():
    title = "Bank returns <span class='webrupee'>\u20b9</span>3 crore"
    assert pooled(raw_article(title=title))[0]["title"] == "Bank returns \u20b93 crore"


@pytest.mark.parametrize("path, kind", [
    ("article/sports/cricket/a-story/", "sports"),
    ("entertainment/box-office/a-story", "entertainment"),
    ("article/political-pulse/a-story/", "politics"),
    ("market/stock-market-news/a-story.html", "business"),
    ("technology/a-story", "technology"),
    ("cities/mumbai/a-story", None),
    ("sports", None),            # only the headline part, not a section
    ("india/sports-day-held", None),
])
def test_topic_comes_from_the_url_section(path, kind):
    assert news.section_kind(f"https://a.example/{path}") == kind


def test_full_text_is_counted_per_site(tmp_path):
    raws = [raw_article(site=SITES[0]), raw_article(site=SITES[0], text=None),
            raw_article(site=SITES[0], text="It stops in the mid")]
    pool = news.fetch_pool(DAY, FakeApi(raws), tmp_path)
    assert pool["sites"]["indianexpress.com"] == {"articles": 3, "full_text": 1}


def test_full_day_has_ten_per_topic_with_a_mix_of_current_affairs(tmp_path):
    chosen = load(FakeApi(full_day()), tmp_path)["articles"]
    assert Counter(a["topic"] for a in chosen) == {
        "sports": 10, "entertainment": 10, "current_affairs": 10}
    mix = Counter(a["category"] for a in chosen if a["topic"] == "current_affairs")
    assert sorted(mix.values()) == [3, 3, 4]


def test_same_story_is_chosen_once():
    chosen, skipped = news.choose(pooled(
        raw_article(title="Mumbai bowler takes seven wickets in final"),
        raw_article(title="Bowler takes seven wickets as Mumbai win final"),
        raw_article(),
    ))
    assert len(chosen) == 2
    assert skipped == {"same story as a chosen article": 1}


def test_one_source_cannot_dominate():
    chosen, skipped = news.choose(pooled(*[raw_article(site=SITES[0]) for _ in range(5)]))
    assert len(chosen) == config.MAX_PER_SOURCE
    assert skipped == {"source limit reached": 5 - config.MAX_PER_SOURCE}


def test_widely_covered_stories_come_first():
    # The other sites count as coverage even when the API gives no text for them.
    pool = pooled(
        raw_article(site=SITES[0]),
        raw_article(site=SITES[5], title="Mumbai bowler takes seven wickets in final"),
        *[raw_article(site=site, title="Bowler takes seven wickets as Mumbai win final", text=None)
          for site in SITES[1:4]],
    )
    chosen, _ = news.choose(pool)
    assert (chosen[0]["source"], chosen[0]["outlets"]) == (
        SITES[5].removeprefix("www."), 4)


def test_bigger_site_wins_a_tie():
    chosen, _ = news.choose(pooled(raw_article(site=SITES[4]), raw_article(site=SITES[0])))
    assert chosen[0]["source"] == "indianexpress.com"
