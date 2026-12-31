"""Chooses one puzzle from a day's clue set.

Build many valid grids, try several clue choices for each, play pretend games on every option,
and take the one most likely to leave all three personas with 5 or 6 solved words.
The real player is never used here.
"""
import itertools
import random
import time
from collections import Counter

from crossword import config, predict
from crossword.grid import STEP, GridError, build_grids
from crossword.puzzle_writer import make_puzzle

# The creator's starting settings. Topics are as even as the stories allow. There is no
# preference for a clue type or for words that appear in headlines.
START_PLAYBOOK = {
    "version": predict.VERSION,
    "topics": "even",
    "clue_type_preference": "none",
    "headline_preference": "none",
    "weights": predict.START_WEIGHTS,
}


def choose_puzzle(clue_set, playbook, seed, puzzle_id):
    """Returns (the puzzle, everything predicted about it before anyone plays)."""
    started = time.monotonic()
    rng = random.Random(seed)
    answers = {a["answer"]: a for a in clue_set["answers"]}
    kept = {}  # answer -> its usable clues
    for clue in clue_set["clues"]:
        if not clue["problems"]:
            kept.setdefault(clue["answer"], []).append(clue)

    grids, split = find_grids(kept, answers, rng.random())
    options = []
    for grid in grids:
        crossings = crossing_words(grid)
        for clues in clue_choices(grid, kept, rng):
            options.append((grid, clues, chance_table(clues, answers, crossings, playbook["weights"]),
                            crossings))

    # A quick look at every option, then a careful look at the best ones.
    def best_first(some, games):
        scored = [(score(simulate(table, crossings, games, rng), crossings), n)
                  for n, (_, _, table, crossings) in some]
        return [n for _, n in sorted(scored, key=lambda pair: (pair[0], -pair[1]), reverse=True)]

    shortlist = best_first(enumerate(options), config.QUICK_GAMES)[:config.SHORTLIST]
    winner = best_first([(n, options[n]) for n in shortlist], config.CAREFUL_GAMES)[0]
    grid, clues, table, crossings = options[winner]
    # Fresh games for the figures we report: the winner's own score is partly luck.
    forecast = simulate(table, crossings, config.REPORT_GAMES, rng)

    predictions = {
        "puzzle_id": puzzle_id,
        "playbook": playbook,
        "seed": seed,
        "search": {"grids": len(grids), "options": len(options), "topics": split,
                   "seconds": round(time.monotonic() - started, 1)},
        "chance_all_on_target": round(joint_chance(forecast), 3),
        "personas": {persona: {
            "chance_on_target": round(on_target(result["scores"]), 3),
            "average_solved": round(average(result["scores"]), 2),
            "score_chances": {str(n): round(share, 3) for n, share in enumerate(result["scores"])},
        } for persona, result in forecast.items()},
        "clues": [{
            "word": word.id, "answer": word.answer, "type": clue["type"],
            "topic": answers[word.answer]["topic"], "story_id": clue["story_id"],
            "in_headline": answers[word.answer]["in_headline"], "ranks": clue["ranks"],
            "personas": {persona: {
                "inputs": predict.features(clue, answers[word.answer], persona),
                # Entry 0 is the chance with no letters showing, entry 1 with one letter...
                "chance_by_letters_shown": [round(p, 3) for p in table[persona][n]],
                "chance_solved_by_the_end": round(forecast[persona]["solved"][n], 3),
            } for persona in config.MISS_LIMITS},
        } for n, (word, clue) in enumerate(zip(grid.words, clues, strict=True))],
    }
    return puzzle_from(grid, clues, clue_set, puzzle_id), predictions


def puzzle_from(grid, clues, clue_set, puzzle_id):
    topics = {a["answer"]: a["topic"] for a in clue_set["answers"]}
    ready = {}
    for clue in clues:
        article = clue_set["articles"][clue["article_id"]]
        ready[clue["answer"]] = {
            "clue": clue["clue"], "topic": topics[clue["answer"]],
            "source": {"title": article["title"], "url": article["url"],
                       "published_date": clue_set["news_date"]}}
    return make_puzzle(puzzle_id, clue_set["news_date"], grid, ready)


# ----- Which grids to consider -----

def find_grids(kept, answers, seed):
    """Valid grids with one answer per story and the most even topic split that works."""
    stories = {word: answers[word]["story_id"] for word in kept}
    topics = {word: answers[word]["topic"] for word in kept}
    supply = Counter(topic for topic, _ in {(topics[w], stories[w]) for w in kept})
    for splits in even_splits(supply):
        def allowed(used, word, splits=splits):
            if stories[word] in {stories[w] for w in used}:
                return False
            counts = Counter(topics[w] for w in used)
            counts[topics[word]] += 1
            return any(all(counts[t] <= split[t] for t in counts) for split in splits)
        try:
            grids = build_grids(sorted(kept), seed, config.GRIDS_TO_BUILD, config.GRID_SECONDS,
                                allowed=allowed)
        except GridError:
            continue  # no grid with this split, so try the next most even one
        return grids, splits
    raise GridError("no grid has one answer per story")


def even_splits(supply):
    """Ways to share the eight words over the topics, the most even first.

    supply: topic -> how many stories it has. Equally even ways come together in one list.
    """
    names = list(config.NEWS_CATEGORIES)
    ways = [dict(zip(names, counts)) for counts in
            itertools.product(*(range(supply[name] + 1) for name in names))
            if sum(counts) == config.WORD_COUNT]
    ways.sort(key=_unevenness)
    return [list(group) for _, group in itertools.groupby(ways, key=_unevenness)]


def _unevenness(split):
    return sum(count * count for count in split.values())  # smallest when counts are equal


def clue_choices(grid, kept, rng):
    """Up to CLUE_CHOICES different ways to give each word one of its clues, picked at random."""
    ways = list(itertools.product(*(kept[word.answer] for word in grid.words)))
    return rng.sample(ways, min(len(ways), config.CLUE_CHOICES))


def crossing_words(grid):
    """For each word, a number whose bits mark the words that cross it."""
    cells = []
    for word in grid.words:
        dr, dc = STEP[word.direction]
        cells.append({(word.row + i * dr, word.col + i * dc) for i in range(len(word.answer))})
    return [sum(1 << other for other in range(len(cells)) if other != n and cells[n] & cells[other])
            for n in range(len(cells))]


# ----- Pretend games -----

def chance_table(clues, answers, crossings, weights):
    """persona -> for each word, the chance of solving it with 0, 1, 2... crossing letters."""
    table = {}
    for persona in config.MISS_LIMITS:
        table[persona] = []
        for clue, crossed_by in zip(clues, crossings, strict=True):
            inputs = predict.features(clue, answers[clue["answer"]], persona)
            table[persona].append([predict.chance(weights, inputs, shown, len(clue["answer"]))
                                   for shown in range(crossed_by.bit_count() + 1)])
    return table


def simulate(table, crossings, games, rng):
    """Play pretend games. persona -> the share of games ending on each score, 0 to 8, and the
    share in which each word was solved."""
    results = {}
    for persona, limit in config.MISS_LIMITS.items():
        scores, solved = [0] * (len(crossings) + 1), [0] * len(crossings)
        for _ in range(games):
            done = pretend_game(table[persona], crossings, limit, rng)
            scores[done.bit_count()] += 1
            for n in range(len(crossings)):
                solved[n] += done >> n & 1
        results[persona] = {"scores": [s / games for s in scores],
                            "solved": [s / games for s in solved]}
    return results


def pretend_game(chances, crossings, limit, rng):
    """One game under the referee's rules. Returns a number whose bits mark the solved words.

    Simplifications: the player always tries the likeliest clue next. How well it knows each
    answer is drawn once per game, so a retry succeeds only if the new letters make the
    difference. Each persona's luck is separate.
    """
    needed = [rng.random() for _ in crossings]  # solved once the chance is above this
    last_try = [-1] * len(crossings)  # letters showing when last tried
    solved = misses = 0
    while True:
        best, best_chance, best_shown = None, -1.0, 0
        for n, crossed_by in enumerate(crossings):
            shown = (solved & crossed_by).bit_count()
            if not solved >> n & 1 and shown > last_try[n] and chances[n][shown] > best_chance:
                best, best_chance, best_shown = n, chances[n][shown], shown
        if best is None:
            return solved
        if best_chance > needed[best]:
            solved |= 1 << best
            misses = 0
        else:
            last_try[best] = best_shown
            misses += 1
            if misses == limit:
                return solved


# ----- Comparing options -----

def on_target(scores):
    low, high = config.TARGET_SOLVED
    return sum(scores[low:high + 1])


def average(scores):
    return sum(n * share for n, share in enumerate(scores))


def joint_chance(results):
    """The chance that all three are on target. Their luck is separate, so multiply."""
    total = 1.0
    for result in results.values():
        total *= on_target(result["scores"])
    return total


def score(results, crossings):
    """Bigger is better. Near ties are settled by the later entries, in this order."""
    low, high = config.TARGET_SOLVED
    distance = sum(share * max(low - n, n - high, 0) for result in results.values()
                   for n, share in enumerate(result["scores"]))
    return (
        round(joint_chance(results), 2),
        round(min(on_target(result["scores"]) for result in results.values()), 2),  # weakest one
        -round(distance, 2),  # average distance outside 5-6
        sum(crossed_by.bit_count() for crossed_by in crossings),  # more crossings
    )
