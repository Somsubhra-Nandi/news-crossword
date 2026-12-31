"""The project's settings, kept in one place."""
from datetime import date

GRID_SIZE = 9
WORD_COUNT = 8
MIN_LETTERS = 3

# Persona ID -> how many misses in a row before they give up.
MISS_LIMITS = {
    "sports_fan": 3,
    "entertainment_fan": 4,
    "current_affairs_fan": 6,
}

# ----- News -----

# Sites to fetch, most widely read first. An article is used only if its text is complete.
# Each site's times matched the time readers see on its own pages (checked 31 December 2026).
# Left out: The Hindu and India Today (5.5 hours ahead) and CricTracker (often 2 hours ahead).
NEWS_SITES = [
    "indianexpress.com",
    "www.hindustantimes.com",
    "www.livemint.com",
    "www.indiatvnews.com",
    "www.republicworld.com",
    "www.rediff.com",
    "www.cnbctv18.com",
    "news.abplive.com",
    "news24online.com",
    "theprint.in",
    "www.deccanchronicle.com",
    "www.asianage.com",
    "www.thehansindia.com",
    "www.onmanorama.com",
    "www.millenniumpost.in",
    "www.koimoi.com",
    "www.pinkvilla.com",
    "www.bollywoodhungama.com",
]

# Our topic -> the kinds of section it takes articles from.
NEWS_CATEGORIES = {
    "sports": ["sports"],
    "entertainment": ["entertainment"],
    "current_affairs": ["politics", "business", "technology"],
}
# Kind of section -> its names in article web addresses, such as /sports/ or /box-office/.
URL_SECTIONS = {
    "sports": {"sports", "sport", "cricket", "cricket-news", "football", "tennis", "ipl"},
    "entertainment": {"entertainment", "entertainment-news", "cinema", "movies", "bollywood",
                      "hollywood", "box-office", "television", "music", "celebrity"},
    "politics": {"politics", "political-pulse", "elections"},
    "business": {"business", "economy", "market", "markets", "companies", "industry", "money"},
    "technology": {"technology", "tech", "tech-news", "gadgets"},
}

MAX_PAGES_PER_SITE = 15  # 100 articles and 1 request per page
NEWS_REQUESTS_PER_MONTH = 3000  # free plan; renews on the 1st at midnight UTC

# The free plan shows an article 24 hours after it was published. Normally we wait until the
# whole day is visible. These days may be fetched from 18:00 IST the next day instead.
EARLY_FETCH_DATES = {date(2027, 1, 2)}

ARTICLES_PER_TOPIC = 10
MIN_ARTICLES_PER_TOPIC = 6  # fewer than this and the day is refused
MAX_PER_SOURCE = 3  # within one topic
MIN_WORDS = 200
MAX_WORDS = 1500

# Held-out days: fetched only for the final evaluation, after the creator is frozen.
LOCKED_DATES = {
    date(2026, 12, 28),
    date(2026, 12, 29),
    date(2026, 12, 30),
    date(2026, 12, 31),
    date(2027, 1, 2),
}
