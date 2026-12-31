"""Predicts the chance that a persona solves a clue when trying it.

This is logistic regression: multiply each input by its weight, add them up, then squash the
total into a chance between 0 and 1. A total of 0 means 50%, +1 is 73%, +2 is 88%, -1 is 27%.
"""
import math

from crossword import config

# Common-sense round numbers, chosen before any official game. They were not fitted to results,
# but they were chosen after seeing the player trials.
# Each input runs from about 0 to 1, so a weight is the most that input can add.
START_WEIGHTS = {
    "always": -1.0,
    "detail_clue": -0.5,
    "own_topic": 2.0,
    "in_headline": 0.5,
    "no_news_rank": 1.0,
    "headlines_rank": 1.0,
    "article_rank": 0.0,
    "length": 0.0,
    "letters_shown": 3.0,
    "sports_fan": 0.0,
    "entertainment_fan": 0.0,
    "current_affairs_fan": 0.0,
}
REASONS = {
    "always": "With nothing in its favour, a clue is more likely missed than solved (27%).",
    "detail_clue": "It asks for one fact from the day, so it is a little harder than a familiar one.",
    "own_topic": "The biggest help: this fan read the whole article. Not certain, as it read about ten.",
    "in_headline": "Every fan sees every headline, so the word itself is in view.",
    "no_news_rank": "If a solver with no news guesses it, general knowledge is enough for anyone.",
    "headlines_rank": "If a solver with only headlines guesses it, every fan has what is needed.",
    "article_rank": "Zero: every clue we keep has rank 1 here, so it cannot separate clues.",
    "length": "Zero: long words are harder to recall but have fewer alternatives. No clear direction.",
    "letters_shown": "Letters rule out wrong words. Half the letters turn a 50% clue into about 80%.",
    **dict.fromkeys(config.INTERESTS, "Zero: no persona is assumed stronger. Real games can change this."),
}


def features(clue, answer, persona):
    """The inputs that do not change during a game. clue and answer come from the clue set."""
    return {
        "always": 1.0,
        "detail_clue": float(clue["type"] == "detail"),
        "own_topic": float(answer["topic"] == config.INTERESTS[persona]),
        "in_headline": float(answer["in_headline"]),
        "no_news_rank": closeness(clue["ranks"]["no_news"]),
        "headlines_rank": closeness(clue["ranks"]["headlines"]),
        "article_rank": closeness(clue["ranks"]["article"]),
        "length": (len(answer["answer"]) - 6) / 3,  # 3 letters is -1, 6 is 0, 9 is +1
        **{name: float(name == persona) for name in config.INTERESTS},  # 1 for this persona only
    }


def closeness(rank):
    """First guess 1, second 0.5, third 0.33..., not guessed 0."""
    return 1 / rank if rank else 0.0


def chance(weights, inputs, letters_shown, length):
    """The chance of a correct guess with this many of the answer's letters showing."""
    return squash(weights, {**inputs, "letters_shown": letters_shown / length})


def squash(weights, inputs):
    """Add up every input times its weight, then turn the total into a chance."""
    return 1 / (1 + math.exp(-sum(weights[name] * value for name, value in inputs.items())))
