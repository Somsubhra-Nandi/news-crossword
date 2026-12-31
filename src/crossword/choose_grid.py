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
from crossword.grid import STEP, Grid, GridError, GridTimeout, build_grids, number_words
from crossword.puzzle_writer import make_puzzle

COUNTED = ("headline_answers", "detail_clues", "well_known_answers")

# The creator's starting settings. Every shift is 0: topics are as even as the stories allow, and
# there is no preference for a clue type, headline words or well-known answers.
# A shift of +1 asks for one more than the creator would otherwise choose, and -1 for one fewer.
START_PLAYBOOK = {
    "version": 0,
    "weights": predict.START_WEIGHTS,
    "shifts": {name: 0 for name in (*COUNTED, *config.NEWS_CATEGORIES)},
    "last_change": None,
    "pointed_to": [],  # the changes the last round pointed to; two rounds must agree
    "lessons": [],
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

    # Well known: a solver without any news guessed it first from one of its clues.
    known = {c["answer"] for c in clue_set["clues"] if c["ranks"]["no_news"] == 1}
    shifts = playbook["shifts"]
    grids, split = find_grids(kept, answers, rng.randrange(2**32), shifts)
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

    def careful_winner(numbers):
        return best_first([(n, options[n]) for n in numbers[:config.SHORTLIST]], config.CAREFUL_GAMES)[0]

    ranked = best_first(enumerate(options), config.QUICK_GAMES)
    winner = careful_winner(ranked)
    counts = [count_words(clues, answers, known) for _, clues, _, _ in options]
    without = counts[winner]  # what it would choose without these preferences
    if any(shifts[name] for name in COUNTED):
        def missing(n):
            """How many words this option is away from what the preferences ask for."""
            return sum(abs(counts[n][name] - without[name] - shifts[name])
                       for name in COUNTED if shifts[name])
        least = min(map(missing, ranked))
        winner = careful_winner([n for n in ranked if missing(n) == least])
    grid, clues, table, crossings = options[winner]
    even = even_splits(topic_supply(kept, answers))[0]
    preferences = {name: {"asked": shift, "without_it": without[name], "got": counts[winner][name]}
                   for name, shift in shifts.items() if shift and name in COUNTED}
    for name, shift in shifts.items():
        if shift and name in config.NEWS_CATEGORIES:
            usual = [way[name] for way in even]
            preferences[name] = {"asked": shift, "without_it": max(usual) if shift > 0 else min(usual),
                                 "got": sum(answers[w.answer]["topic"] == name for w in grid.words)}
    # Fresh games for the figures we report: the winner's own score is partly luck.
    forecast = simulate(table, crossings, config.REPORT_GAMES, rng)

    predictions = {
        "puzzle_id": puzzle_id,
        "playbook": playbook,
        "seed": seed,
        "search": {"grids": len(grids), "options": len(options), "topics": split,
                   "seconds": round(time.monotonic() - started, 1)},
        "preferences": preferences,
        "chance_all_on_target": round(joint_chance(forecast), 3),
        "personas": {persona: {
            "chance_on_target": round(on_target(result["scores"]), 3),
            "average_solved": round(average(result["scores"]), 2),
            "score_chances": {str(n): round(share, 3) for n, share in enumerate(result["scores"])},
        } for persona, result in forecast.items()},
        "clues": [{
            "word": word.id, "answer": word.answer, "type": clue["type"],
            "topic": answers[word.answer]["topic"], "story_id": clue["story_id"],
            "in_headline": answers[word.answer]["in_headline"],
            "well_known": word.answer in known, "ranks": clue["ranks"],
            "personas": {persona: {
                "inputs": predict.features(clue, answers[word.answer], persona),
                # Entry 0 is the chance with no letters showing, entry 1 with one letter...
                "chance_by_letters_shown": [round(p, 3) for p in table[persona][n]],
                "chance_solved_by_the_end": round(forecast[persona]["solved"][n], 3),
            } for persona in config.MISS_LIMITS},
        } for n, (word, clue) in enumerate(zip(grid.words, clues, strict=True))],
    }
    return puzzle_from(grid, clues, clue_set, puzzle_id), predictions


def compare_with_start(clue_set, playbook, seed, predictions):
    """What learning changed today: the untrained creator's choice against this one.

    Both use the same day and seed. It is worked out before play and affects nothing.
    """
    puzzle, untrained = choose_puzzle(clue_set, START_PLAYBOOK, seed, "untrained")
    rows = tuple(puzzle["grid"])
    crossings = crossing_words(Grid(rows, tuple(number_words(rows))))
    # The untrained choice again, but with the chances the trained creator would give it.
    table = {persona: [[predict.chance(playbook["weights"], clue["personas"][persona]["inputs"],
                                       shown, len(clue["answer"]))
                        for shown in range(len(clue["personas"][persona]["chance_by_letters_shown"]))]
                       for clue in untrained["clues"]] for persona in config.MISS_LIMITS}
    now = simulate(table, crossings, config.REPORT_GAMES, random.Random(seed))

    def counts(clues):
        return {"detail clues": sum(c["type"] == "detail" for c in clues),
                "answers in a headline": sum(c["in_headline"] for c in clues),
                "well-known answers": sum(c["well_known"] for c in clues),
                **{f"{topic.replace('_', ' ')} answers": sum(c["topic"] == topic for c in clues)
                   for topic in config.NEWS_CATEGORIES}}
    before, after = counts(untrained["clues"]), counts(predictions["clues"])
    old = {(c["answer"], c["type"]) for c in untrained["clues"]}
    new = {(c["answer"], c["type"]) for c in predictions["clues"]}
    return {
        "expected_solved": {p: [untrained["personas"][p]["average_solved"],
                                round(average(now[p]["scores"]), 2)] for p in config.MISS_LIMITS},
        "counts": {name: [before[name], after[name]] for name in before},
        "clues_changed": len(new - old),
    }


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

def count_words(clues, answers, known):
    """How many of the eight words each counted preference applies to."""
    return {"headline_answers": sum(answers[c["answer"]]["in_headline"] for c in clues),
            "detail_clues": sum(c["type"] == "detail" for c in clues),
            "well_known_answers": sum(c["answer"] in known for c in clues)}


def sign(number):
    return (number > 0) - (number < 0)


def topic_supply(kept, answers):
    """topic -> how many different stories it has."""
    return Counter(topic for topic, _ in {(answers[w]["topic"], answers[w]["story_id"]) for w in kept})


def find_grids(kept, answers, seed, shifts=START_PLAYBOOK["shifts"]):
    """Valid grids with one answer per story and the wanted topic split.

    That is the most even split that works, after moving words between topics as shifts ask.
    """
    stories = {word: answers[word]["story_id"] for word in kept}
    topics = {word: answers[word]["topic"] for word in kept}
    supply = topic_supply(kept, answers)
    ways = even_splits(supply)
    for splits in [shifted_splits(ways[0], supply, shifts), *ways]:
        def allowed(used, word, splits=splits):
            if stories[word] in {stories[w] for w in used}:
                return False
            counts = Counter(topics[w] for w in used)
            counts[topics[word]] += 1
            return any(all(counts[t] <= split[t] for t in counts) for split in splits)
        try:
            grids = build_grids(sorted(kept), seed, config.GRIDS_TO_BUILD, config.GRID_ATTEMPTS,
                                config.GRID_SECONDS, allowed=allowed)
        except GridTimeout:
            raise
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


def shifted_splits(splits, supply, shifts):
    """Move words between topics. +1 for a topic takes one from the largest other topic, and -1
    gives one to the smallest other topic with a story to spare. An impossible move is skipped."""
    for topic in config.NEWS_CATEGORIES:
        for _ in range(abs(shifts[topic])):
            step = sign(shifts[topic])
            moved = []
            for split in splits:
                if not 0 <= split[topic] + step <= supply[topic]:
                    continue
                others = [t for t in split if t != topic and 0 <= split[t] - step <= supply[t]]
                if others:
                    wanted = (max if step > 0 else min)(split[t] for t in others)
                    moved += [{**split, topic: split[topic] + step, t: split[t] - step}
                              for t in others if split[t] == wanted]
            if moved:  # of several equally even starting points, keep those that moved furthest
                furthest = (max if step > 0 else min)(split[topic] for split in moved)
                splits = [split for split in moved if split[topic] == furthest]
    return splits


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
            # Rounded, so tiny differences between computers cannot change the choice.
            table[persona].append([round(predict.chance(weights, inputs, shown, len(clue["answer"])), 6)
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
