"""Fetches one day of Indian news, chooses about 10 articles per topic, and saves it.

Run with:  python -m crossword.news 2026-12-20

A saved day is always reused. Only --refetch spends API requests on it again.
Field names follow https://freenewsapi.ai/docs/search and /docs/fields
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, time as clock, timedelta, timezone
from pathlib import Path

from crossword import config

PROJECT = Path(__file__).resolve().parents[2]
DATA = PROJECT / "data"
API_URL = "https://freenewsapi.ai/v1/search"
PAGE_SIZE = 100
IST = timezone(timedelta(hours=5, minutes=30), "IST")  # India has no clock changes

# Article types we do not want, spotted from the headline and web address.
UNWANTED = {
    "live blog": r"live[- ]?blog|live[- ](updates?|scores?|streaming|coverage)|\blive:|\| live\b"
                 r"|as it happened",
    "horoscope": r"horoscope|zodiac|astrolog|numerolog|\btarot\b|panchang|rashifal",
    "betting or odds": r"\bbetting\b|\bbookmakers?\b|sportsbook|dream ?11|promo code"
                       r"|fantasy[- ](tips|team|picks|cricket)|match-predictions?|(best|match|latest|winning) odds",
    "photo gallery": r"photo-?gallery|/photos?/|/pictures/|web-?stor(y|ies)|slideshow"
                     r"|\bin (pics|pictures|photos)\b|^photos?:|\[?photos\]?$",
    "shopping guide or gift list": r"\bgifts? (ideas?|guides?|lists?|for|to|under)\b|gifting"
                                   r"|secret santa|(buying|shopping)[- ]guide|/shopping/"
                                   r"|best .{0,60}\b(to buy|under (rs|\u20b9))"
                                   r"|\b(deals|discounts?|offers) on\b",
    "opinion piece": r"/(opinions?|columnists?|columns?|edit|editorials?|blogs?|ht-insight)/"
                     r"|^(opinion|column|editorial)\b ?[:|]|\| ?(opinion|column|editorial)\b",
    "press release": r"press[- ]release|prnewswire|pr-newswire|businesswire|business-wire"
                     r"|newsvoir|sponsored|advertorial|brand-?(post|connect|spotlight)",
}
# Wording that marks an opinion piece inside the article text.
OPINION_TEXT = r"(views|opinions) expressed (here |above |in this \w+ )?(are|is) (personal|those of|the author)"
# Wording that marks a press release inside the article text.
PRESS_RELEASE_TEXT = r"/PRNewswire/|\(ANI Press Release|\bVMPL\b|\bNewsVoir\b|Business Wire India" \
                     r"|(above|following) press release|\bpress release is provided by\b"
# Wording near the end of a text that stops early.
CUT_OFF_TEXT = r"(subscribe|sign in|log ?in|register) to (continue|read)|continue reading" \
               r"|read (the )?full (story|article)|\[\+?\d+ chars\]"


class NewsError(Exception):
    """The news could not be fetched, or there was not enough of it."""


class LockedDateError(NewsError):
    """A held-out day was requested without the final evaluation option."""


# ----- Dates -----

def check_date_allowed(news_date, final_evaluation=False, now=None):
    if news_date in config.LOCKED_DATES and not final_evaluation:
        raise LockedDateError(
            f"{news_date} is held out for the final evaluation. "
            "Freeze the creator first, then pass --final-evaluation."
        )
    now = now or datetime.now(timezone.utc)
    _, end = ist_day(news_date)
    ready = end + timedelta(hours=18 if news_date in config.EARLY_FETCH_DATES else 24)
    if now < ready:
        raise NewsError(f"{news_date} can be fetched from {ready:%d %B %Y, %H:%M} IST, "
                        "because the free plan shows articles 24 hours late")


def ist_day(news_date):
    """The start of an IST day and the start of the next one."""
    start = datetime.combine(news_date, clock.min, IST)
    return start, start + timedelta(days=1)


# ----- Free News API -----

class FreeNewsApi:
    """The only part that knows Free News API. Another source needs the same search()."""

    def __init__(self, api_key):
        self._api_key = api_key

    def search(self, site, start, end, page):
        """Get one page of a site's articles published from start up to end.

        Returns (articles, how many exist in total, requests left this month).
        """
        answer, headers = self._send({
            "host": site,
            "lang": "en",
            "from": _utc_text(start),
            "to": _utc_text(end),  # not included
            "sort": "date_asc",
            "size": PAGE_SIZE,
            "offset": (page - 1) * PAGE_SIZE,
            "full_text": "true",
        })
        left = headers.get("X-Quota-Remaining")
        articles = [self.tidy(raw) for raw in answer["results"]]
        return articles, answer["total"], None if left is None else int(left)

    @staticmethod
    def tidy(raw):
        """Keep only the fields we use, under our own names."""
        body = clean_text(raw.get("text") or "")  # some leading papers come without text
        published, time_problem = read_time(raw)
        return {
            "id": raw["id"],
            "title": clean_title(raw.get("title") or ""),
            "body": body,
            "url": raw["url"],
            "source": raw["host"].removeprefix("www."),
            "category": section_kind(raw["url"]),
            "published_ist": published.isoformat() if published else None,
            "time_problem": time_problem,
            "word_count": len(body.split()),
        }

    def _send(self, params):
        request = urllib.request.Request(
            f"{API_URL}?{urllib.parse.urlencode(params)}",
            # The key goes in a header, so it never appears in a web address or log.
            headers={"Authorization": f"Bearer {self._api_key}", "User-Agent": "Mozilla/5.0"},
        )
        time.sleep(0.6)  # the free plan allows 2 requests per second
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response), response.headers
        except urllib.error.HTTPError as error:
            if error.code == 402:
                raise NewsError("this month's API requests are used up; "
                                "they renew on the 1st at 05:30 IST") from None
            message = error.read().decode(errors="replace")[:200]
            raise NewsError(f"Free News API answered {error.code}: {message}") from None
        except urllib.error.URLError as error:
            raise NewsError(f"could not reach Free News API: {error.reason}") from None


def read_time(raw):
    """Return (publication time in IST, None), or (None, what is wrong with it)."""
    # Other values mean the time was guessed or is only right to the day. The docs promise
    # this field, but the live API leaves it empty, so guesses are also spotted below.
    if raw.get("date_source") not in ("jsonld", "meta", None):
        return None, "no reliable publication time"
    try:
        published = datetime.fromisoformat(raw["published_at"])
        found = datetime.fromisoformat(raw["crawled_at"])
        if published > found + timedelta(minutes=10):
            return None, "publication time in the future"
        copied = abs(published - found) < timedelta(seconds=2)  # the time it was found
        day_only = {published.time(), published.astimezone(IST).time()} & {clock.min}
        if copied or day_only:
            return None, "no reliable publication time"
        return published.astimezone(IST), None
    except (KeyError, TypeError, ValueError):
        return None, "no reliable publication time"


def section_kind(url):
    """What kind of section an article web address names, or None if that is unclear."""
    for part in urllib.parse.urlsplit(url.lower()).path.split("/")[:-1]:
        for kind, names in config.URL_SECTIONS.items():
            if part in names:
                return kind
    return None


def _utc_text(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_api_key(wanted="FREENEWSAPI_AI_KEY"):
    """Get the key from the environment, or else from .env. It is never printed."""
    key = os.environ.get(wanted)
    env_file = PROJECT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == wanted:
                key = value.strip().strip("\"'")
    if not key:
        raise NewsError(f"{wanted} is missing: copy .env.example to .env and fill it in")
    return key


# ----- Fetching one day -----

def fetch_pool(news_date, provider, data_dir):
    """Fetch every article we can choose from on one IST day.

    Articles from outside the IST day are counted, then dropped without being saved.
    """
    # Check the largest possible cost first, so requests are not wasted on half a day.
    check_requests(data_dir, len(config.NEWS_SITES) * config.MAX_PAGES_PER_SITE)
    start, end = ist_day(news_date)
    articles, skipped, sites = {}, Counter(), {}
    for site in config.NEWS_SITES:
        found = full = 0
        for page in range(1, config.MAX_PAGES_PER_SITE + 1):
            check_requests(data_dir, 1)
            results, total, left = provider.search(site, start, end, page)
            log_request(data_dir, news_date, site, page, left)
            for article in results:
                if article["time_problem"]:
                    skipped[article["time_problem"]] += 1
                elif article["published_ist"][:10] != news_date.isoformat():
                    skipped["published on another IST day"] += 1
                elif article["id"] in articles:
                    skipped["same article found twice"] += 1
                else:
                    articles[article["id"]] = article
                    found += 1
                    full += has_full_text(article)
            if not results or total <= page * PAGE_SIZE:
                break
        else:
            skipped["beyond the page limit"] += total - config.MAX_PAGES_PER_SITE * PAGE_SIZE
        sites[site.removeprefix("www.")] = {"articles": found, "full_text": full}
    return {
        "articles": list(articles.values()),
        "skipped": dict(skipped),
        "sites": sites,
        "latest_article_ist": max((a["published_ist"] for a in articles.values()), default=None),
    }


def clean_title(title):
    """Remove HTML tags and turn codes such as &#8217; into the characters they stand for."""
    return html.unescape(re.sub(r"<[^>]+>", "", title)).strip()


def clean_text(text):
    """Remove stray characters and an "Also read" list of links from the end of an article."""
    text = _strip_end(text)
    for match in re.finditer(r"\n[ \t]*(also|must) read\b", text, re.IGNORECASE):
        rest = text[match.start():].strip().split("\n")
        # Only short lines follow: a list of links, not more of the article.
        if len(rest) <= 8 and all(len(line) <= 200 for line in rest):
            return _strip_end(text[:match.start()])
    return text


def _strip_end(text):
    """Drop spaces, broken characters and invisible characters from the end."""
    while text and (text[-1].isspace() or unicodedata.category(text[-1])[0] == "C"
                    or text[-1] == "\ufffd"):
        text = text[:-1]
    return text


def is_cut_off(text):
    if text.endswith(("...", "\u2026")) or text[-1:] not in tuple(".!?)]\"'\u201d\u2019"):
        return True
    return re.search(CUT_OFF_TEXT, text[-300:], re.IGNORECASE) is not None


def has_full_text(article):
    return bool(article["body"].strip()) and not is_cut_off(article["body"])


# ----- Choosing -----

def reject_reason(article):
    """Why an article is unsuitable, or None if it is fine."""
    if not article["title"] or not article["url"].startswith("http"):
        return "no headline or web address"
    if not article["body"].strip():
        return "no text from the API"
    if "/hindi/" in article["url"]:
        return "not in English"
    label = article["title"] + "\n" + article["url"]
    for reason, pattern in UNWANTED.items():
        if re.search(pattern, label, re.IGNORECASE | re.MULTILINE):
            return reason
    if re.search(PRESS_RELEASE_TEXT, article["body"], re.IGNORECASE):
        return "press release"
    if re.search(OPINION_TEXT, article["body"], re.IGNORECASE):
        return "opinion piece"
    if is_cut_off(article["body"]):
        return "text cut off"
    if article["category"] is None:
        return "topic unclear from the web address"
    if article["word_count"] < config.MIN_WORDS:
        return "too short"
    if article["word_count"] > config.MAX_WORDS:
        return "too long"
    return None


def choose(pool):
    """Choose the day's articles from the pool. Returns (articles, skip counts)."""
    skipped = Counter()
    by_category = {}
    for article in pool:
        reason = reject_reason(article)
        if reason:
            skipped[reason] += 1
            continue
        by_category.setdefault(article["category"], []).append(article)
    # Stories covered by more news sites are the ones more people would recognise.
    rank = {site.removeprefix("www."): n for n, site in enumerate(config.NEWS_SITES)}
    outlets = count_outlets(pool)
    for articles in by_category.values():
        for article in articles:
            article["outlets"] = outlets[article["id"]]
        articles.sort(key=lambda a: (-a["outlets"], rank.get(a["source"], len(rank)), a["id"]))

    chosen = []
    for topic, categories in config.NEWS_CATEGORIES.items():
        queues = [by_category.pop(category, []) for category in categories]
        chosen += _choose_topic(topic, queues, chosen, skipped)
    return chosen, {reason: count for reason, count in skipped.items() if count}


def _choose_topic(topic, queues, already_chosen, skipped):
    """Take the best article from each category in turn until the topic is full."""
    chosen, per_source = [], Counter()
    while any(queues):
        for queue in queues:
            while queue:
                article = queue.pop(0)
                if len(chosen) == config.ARTICLES_PER_TOPIC:
                    skipped["good, but the topic was already full"] += 1
                elif any(same_story(article, other) for other in already_chosen + chosen):
                    skipped["same story as a chosen article"] += 1
                elif per_source[article["source"]] == config.MAX_PER_SOURCE:
                    skipped["source limit reached"] += 1
                else:
                    per_source[article["source"]] += 1
                    chosen.append({"topic": topic, **article})
                    break  # this category's turn is over
    return chosen


def count_outlets(pool):
    """For each article, how many sites have a very similar headline (itself included)."""
    words = [(a, title_words(a)) for a in pool]
    return {
        a["id"]: len({b["source"] for b, other in words if similar(mine, other)} | {a["source"]})
        for a, mine in words
    }


def same_story(a, b):
    return similar(title_words(a), title_words(b))


def title_words(article):
    """The longer words of a headline."""
    return set(re.findall(r"\w{4,}", article["title"].lower()))


def similar(words_a, words_b):
    """True if two headlines share most of their longer words."""
    shortest = min(len(words_a), len(words_b))
    return shortest >= 3 and len(words_a & words_b) / shortest >= 0.6


# ----- Saving and reusing -----

def load_day(news_date, provider=None, final_evaluation=False, refetch=False, rechoose=False,
             data_dir=DATA, now=None):
    """Get one day's chosen articles, using the API only if the day is not saved yet.

    refetch: call the API again (spends requests). rechoose: choose again from the saved pool.
    """
    check_date_allowed(news_date, final_evaluation, now)
    folder = data_dir / news_date.isoformat()
    pool_file, day_file = folder / "pool.json", folder / "articles.json"

    if day_file.exists() and not refetch and not rechoose:
        return _read(day_file)
    if refetch or not pool_file.exists():
        provider = provider or FreeNewsApi(read_api_key())
        _write(pool_file, fetch_pool(news_date, provider, data_dir))
    pool = _read(pool_file)
    for article in pool["articles"]:  # days saved before clean_title existed
        article["title"] = clean_title(article["title"])

    articles, skipped = choose(pool["articles"])
    counts = Counter(a["topic"] for a in articles)
    for topic in config.NEWS_CATEGORIES:
        if counts[topic] < config.MIN_ARTICLES_PER_TOPIC:
            raise NewsError(f"only {counts[topic]} usable {topic} articles on {news_date}")
    text = json.dumps(articles, sort_keys=True)
    day = {
        "news_date": news_date.isoformat(),
        "corpus_id": hashlib.sha256(text.encode()).hexdigest()[:12],  # fingerprint of the set
        "latest_article_ist": pool["latest_article_ist"],
        "sites": pool["sites"],
        "articles": articles,
        "skipped": {**pool["skipped"], **skipped},
    }
    _write(day_file, day)
    return day


def log_request(data_dir, news_date, site, page, left):
    """Add one line per API request. left is as reported by the API, or None."""
    data_dir.mkdir(parents=True, exist_ok=True)
    entry = {
        "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "news_date": news_date.isoformat(),
        "site": site,
        "page": page,
        "requests_left": left,
    }
    with (data_dir / "request_log.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")


def _read_request_log(data_dir):
    log = data_dir / "request_log.jsonl"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def requests_used(data_dir):
    """Requests logged so far, over all months."""
    return len(_read_request_log(data_dir))


def requests_left(data_dir, now=None):
    """Requests left this month: what the API last told us, or the full allowance."""
    month = (now or datetime.now(timezone.utc)).strftime("%Y-%m")
    left = config.NEWS_REQUESTS_PER_MONTH
    for entry in _read_request_log(data_dir):
        if entry["time_utc"].startswith(month):
            reported = entry["requests_left"]
            left = left - 1 if reported is None else reported
    return left


def check_requests(data_dir, needed):
    left = requests_left(data_dir)
    if needed > left:
        raise NewsError(f"this could need {needed} API requests but only {left} are left; "
                        "they renew on the 1st at midnight UTC (05:30 IST)")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")


# ----- Command -----

def print_day(day):
    print(f"\n=== {day['news_date']}  corpus {day['corpus_id']}  "
          f"{len(day['articles'])} articles ===")
    for a in day["articles"]:
        print(f"{a['topic']:<15} {a['source']:<28} {a['published_ist'][11:16]} "
              f"{a['word_count']:>5}w  {a['title']}")
    print(f"Latest article available: {day['latest_article_ist'][:16].replace('T', ' ')} IST")
    print("Articles found, and how many had full text:")
    for site, count in day["sites"].items():
        print(f"  {site:<24} {count['articles']:>5} {count['full_text']:>5}")
    print(f"  {'total':<24} {sum(c['articles'] for c in day['sites'].values()):>5} "
          f"{sum(c['full_text'] for c in day['sites'].values()):>5}")
    print(f"Skipped {sum(day['skipped'].values())}:")
    for reason, count in sorted(day["skipped"].items(), key=lambda item: -item[1]):
        print(f"  {count:>4}  {reason}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dates", nargs="+", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--refetch", action="store_true", help="call the API again (uses requests)")
    parser.add_argument("--rechoose", action="store_true", help="choose again from saved articles")
    parser.add_argument("--final-evaluation", action="store_true", help="unlock held-out days")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # headlines may contain any character
    try:
        for news_date in args.dates:
            before = requests_used(DATA)
            day = load_day(news_date, final_evaluation=args.final_evaluation,
                           refetch=args.refetch, rechoose=args.rechoose)
            print_day(day)
            print(f"API requests: {requests_used(DATA) - before} for this day, "
                  f"{requests_left(DATA)} of {config.NEWS_REQUESTS_PER_MONTH} left this month")
    except NewsError as error:
        sys.exit(f"Stopped: {error}")


if __name__ == "__main__":
    main()
