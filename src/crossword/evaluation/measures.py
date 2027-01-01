"""The measures written down in docs/design.md before any final result. No AI calls."""
import math
import random
import statistics

from crossword import config, learn
from crossword.choose_grid import START_PLAYBOOK

VERSIONS = ("before", "after")
SHUFFLES = 200
BEST_SHARE = 0.05  # "clearly better" needs the real training in this best share of shuffles
TOLERANCE = 1e-9  # how far a retrained weight may be from the saved one


# ----- Fake feedback -----

def retrain(rounds):
    """Train from the starting weights. rounds: the tries of each official round, in order."""
    weights, so_far = START_PLAYBOOK["weights"], []
    for tries in rounds:
        so_far = so_far + tries
        weights = learn.updated_weights(weights, so_far)
    return weights


def same_weights(a, b):
    """Equal up to a tiny rounding gap, because other computers may round the last digits differently."""
    return a.keys() == b.keys() and all(math.isclose(a[n], b[n], rel_tol=0, abs_tol=TOLERANCE) for n in a)


def shuffled(rounds, seed):
    """The same tries, with each persona's results dealt out again at random.

    A result moves together with its weight, so each persona's solve rate stays the same.
    """
    rng = random.Random(seed)
    copies = [[dict(t) for t in tries] for tries in rounds]
    for persona in config.MISS_LIMITS:
        own = [t for tries in copies for t in tries if t["persona"] == persona]
        results = [(t["correct"], t["weight"]) for t in own]
        rng.shuffle(results)
        for t, (correct, weight) in zip(own, results, strict=True):
            t["correct"], t["weight"] = correct, weight
    return copies


def shuffled_weights(seed, rounds):
    return retrain(shuffled(rounds, seed))


# ----- Measuring -----

def distance(solved):
    """Words away from 5-6: 0 for 5 or 6, 1 for 4 or 7, and so on."""
    low, high = config.TARGET_SOLVED
    return max(low - solved, solved - high, 0)


def games_of(day, version):
    """This creator's games. If both chose the same puzzle, the shared games count for both."""
    return [g for g in day["games"] if g["puzzle"] == ("after" if day["same_puzzle"] else version)]


def tries_by_puzzle(day):
    """puzzle -> its tries. A puzzle that both creators chose appears once."""
    return {version: learn.tries_of(day["predictions"][version], games_of(day, version))
            for version in (("after",) if day["same_puzzle"] else VERSIONS)}


def measure(days, weights, shuffles):
    """days: the finished final dates. weights: "before"/"after" -> weights. Returns every figure."""
    tries = {day["news_date"]: tries_by_puzzle(day) for day in days}
    every = [t for puzzles in tries.values() for some in puzzles.values() for t in some]

    def errors(some):
        return {"tries": len(some), **{v: round(learn.error(some, weights[v]), 4) for v in VERSIONS}}

    by_puzzle = {v: [t for puzzles in tries.values() for t in puzzles.get(v, [])] for v in VERSIONS}
    targets, together = {}, {}
    for version in VERSIONS:
        games = [(day["news_date"], g) for day in days for g in games_of(day, version)]
        targets[version] = {who: _target([g["words_solved"] for _, g in games
                                          if who in ("all", g["persona"])])
                            for who in (*config.MISS_LIMITS, "all")}
        together[version] = _all_three(games)

    results = {
        "dates": [day["news_date"] for day in days],
        "same_puzzle": [day["news_date"] for day in days if day["same_puzzle"]],
        "prediction_error": {
            "all": errors(every),
            "by_date": {d: errors([t for some in puzzles.values() for t in some])
                        for d, puzzles in tries.items()},
            "by_puzzle": {v: errors(some) for v, some in by_puzzle.items() if some},
        },
        "different_clues": sum(len({t["answer"] for some in puzzles.values() for t in some})
                               for puzzles in tries.values()),
        "targets": targets,
        "all_three": together,
        "fake_feedback": _ranking(every, weights, shuffles),
    }
    results["verdict"] = verdict(results)
    return results


def day_scores(days, version, first_games_only=False):
    """How this creator's puzzles were solved on these days, over all personas."""
    games = [(day["news_date"], g) for day in days for g in games_of(day, version)
             if g["number"] == 1 or not first_games_only]
    return {**_target([g["words_solved"] for _, g in games]), **_all_three(games)}


def _all_three(games):
    """games: (news date, game). Game 1 of every persona is one set, game 2 the next, and so on."""
    sets = {}
    for news_date, g in games:
        sets.setdefault((news_date, g["number"]), []).append(distance(g["words_solved"]))
    return {"hits": sum(not any(s) for s in sets.values()), "sets": len(sets)}


def _target(scores):
    return {"games": len(scores), "on_target": sum(distance(s) == 0 for s in scores),
            "average_distance": round(statistics.mean(map(distance, scores)), 2), "scores": scores}


def _ranking(tries, weights, shuffles):
    """Where the real training and the start would stand among the shuffled ones. 1 is best."""
    fake = sorted(learn.error(tries, w) for w in shuffles)

    def rank(version):
        return 1 + sum(e <= learn.error(tries, weights[version]) for e in fake)
    return {"shuffles": len(fake), "real_training_rank": rank("after"), "start_rank": rank("before"),
            "best": round(fake[0], 4), "middle": round(statistics.median(fake), 4),
            "worst": round(fake[-1], 4)}


def verdict(results):
    """The rule from docs/design.md for what the report may say."""
    error, ranking = results["prediction_error"], results["fake_feedback"]
    if error["all"]["after"] >= error["all"]["before"]:
        return "not better"
    every_date = all(e["after"] < e["before"] for e in error["by_date"].values())
    best = ranking["real_training_rank"] <= BEST_SHARE * ranking["shuffles"]
    return "clearly better" if every_date and best else "slightly better"
