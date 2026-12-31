"""The project's settings, kept in one place."""
from datetime import date

GRID_SIZE = 9
WORD_COUNT = 8
MIN_LETTERS = 3
TARGET_SOLVED = (5, 6)  # used by the creator only; the player is never told

# Persona ID -> how many misses in a row before they give up.
MISS_LIMITS = {
    "sports_fan": 3,
    "entertainment_fan": 4,
    "current_affairs_fan": 6,
}
# Persona ID -> the topic it reads in full. It sees only headlines for the others.
INTERESTS = {
    "sports_fan": "sports",
    "entertainment_fan": "entertainment",
    "current_affairs_fan": "current_affairs",
}
TOPIC_NAMES = {
    "sports": "sports",
    "entertainment": "entertainment",
    "current_affairs": "current affairs (politics, business and technology)",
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

# ----- Claude -----

CREATOR_MODEL = "claude-sonnet-5-6"  # only for picking answers and writing clues
CHECKER_MODEL = "claude-haiku-5-5"  # the clue check and the fact check
PLAYER_MODEL = "claude-haiku-5-5"  # fixed for every official game
POLICY_MODEL = "claude-haiku-5-5"  # picks one playbook change from a menu made by code
# Haiku's thinking is off. Sonnet 5.6 does not allow that, so it thinks at low effort.
THINKING = {CREATOR_MODEL: "adaptive", CHECKER_MODEL: "disabled"}

# Dollars per million tokens, from Anthropic's price list on 31 December 2026.
PRICES = {
    CREATOR_MODEL: {"input": 2.00, "cache_write": 2.50, "cache_read": 0.10, "output": 10.00},
    CHECKER_MODEL: {"input": 0.10, "cache_write": 0.125, "cache_read": 0.01, "output": 0.50},
}
RUN_LIMIT = 0.50  # dollars for one day's creator run
PLAYER_TRIAL_LIMIT = 0.05  # dollars for one trial of the player
CREATOR_TRIAL_LIMIT = 0.02  # dollars for one trial of grid selection
OFFICIAL_LIMIT = 2.20  # dollars for all official training rounds, restarts included
PROJECT_LIMIT = 5.00  # dollars for the whole project
CHARACTERS_PER_TOKEN = 2.7  # a little below the 2.8 measured; used before a call is sent

# The most a reply may use, thinking included.
PICK_MAX_TOKENS = 10_000
WRITE_MAX_TOKENS = 16_000  # real replies have used up to 9,200
REWRITE_MAX_TOKENS = 10_000  # and up to 5,900
CHECK_MAX_TOKENS = 2_000
PLAY_MAX_TOKENS = 400  # one move
POLICY_MAX_TOKENS = 300

# ----- Answers and clues -----

ANSWERS_WANTED = 30
MIN_ANSWERS = 25  # fewer than this and the creator is asked once more
MIN_ANSWERS_PER_TOPIC = 8  # where the stories allow it
MAX_ANSWERS_PER_TOPIC = 11
MAX_ANSWERS_PER_STORY = 2  # possible answers; a finished puzzle uses at most one per story
MAX_CLUE_WORDS = 13
CLUES_PER_CHECK = 10  # clues sent together in one check

# ----- Choosing the grid: the search budget, the same for every version of the creator -----

GRIDS_TO_BUILD = 300
GRID_ATTEMPTS = 10_000  # random starts for one topic split; 300 grids usually take 2,000-5,000
GRID_SECONDS = 600  # only a safety stop: reaching it is an error
CLUE_CHOICES = 8  # ways to pick clue types that are tried for each grid
QUICK_GAMES = 40  # pretend games per persona for every option
SHORTLIST = 40  # the best options, which then get...
CAREFUL_GAMES = 500  # ...this many pretend games per persona
REPORT_GAMES = 5000  # fresh pretend games behind the saved predictions

# ----- Learning -----

REHEARSAL_DATES = ["2026-12-20", "2026-12-21"]
TRAINING_DATES = ["2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27"]
LEARNING_PULL = 2.0  # how strongly weights are held near their start; chosen on fake players
PLAYBOOK_CHANGES = False  # tested on fake players and rejected; see docs/design.md
MAX_WEIGHT_STEP = 0.5  # the most one weight may move in one round
MAX_SHIFT = 2  # the furthest a playbook setting may go, in answers out of eight
CHANGE_POINTS = 20  # percentage points that count as a real difference
MIN_TRIED = 6  # tried clues needed to judge the previous change
MIN_GROUP = 4  # tried clues needed on each side to support a new change
CLUE_SET_COST = 0.36  # dollars, from the real run on 20 December; only for estimates
GAME_COST = 0.004  # dollars, from the real trial games; only for estimates
COMPARE_WITH_START = True  # work out what learning changed, for the log (doubles the search time)
