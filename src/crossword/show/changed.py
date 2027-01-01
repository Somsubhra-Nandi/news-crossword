"""What learning changed on 28 and 29 December, in plain facts from the saved before/after test.

The chances here are for a first try with no crossing letters showing. They are worked out again
with the saved weights, so both creators can be compared on the same clue.
"""
import statistics

from crossword import predict
from crossword.evaluation import evidence
from crossword.evaluation.measures import VERSIONS, distance, games_of
from crossword.show.saved import FANS, LESSONS, OUTPUTS, day_name, read

NEWS_DATE = "2026-12-28"
SAME_DATE = "2026-12-29"  # the day both creators built almost the same puzzle
CLUES_SHOWN = 3


def what_changed(outputs=OUTPUTS):
    day = read(outputs / "evaluation" / f"{NEWS_DATE}.json")
    stages = evidence.stage_weights(outputs, read)
    start, trained = stages[0], stages[-1]
    clues = {v: day["predictions"][v]["clues"] for v in VERSIONS}
    details = {v: sum(c["type"] == "detail" for c in clues[v]) for v in VERSIONS}
    shared = len({c["answer"] for c in clues["before"]} & {c["answer"] for c in clues["after"]})
    first, now = (statistics.mean(first_chance(w, clue, fan) for clue in clues["before"] for fan in FANS)
                  for w in (start, trained))
    return {
        "day": day_name(NEWS_DATE),
        "facts": [
            f"Both creators chose from the same clues, but only {shared} of their 8 answers "
            f"{'is' if shared == 1 else 'are'} the same.",
            f"Before training, the creator gave the clues in its own puzzle an average {first:.0%} chance of being "
            f"solved before any crossing letters show. After training, it gives those same clues {now:.0%}.",
            f"The trained creator used {details['after']} clues about a small detail of the day's news. "
            f"The untrained one used {details['before']}.",
        ],
        "puzzles": {v: {"words": day["puzzles"][v]["words"], **_scores(day, v)} for v in VERSIONS},
        "clues": biggest_changes(day, start, trained),
    }


def almost_the_same(outputs=OUTPUTS):
    """29 December: what was the same, what differed, and what the files say about the scores."""
    day = read(outputs / "evaluation" / f"{SAME_DATE}.json")
    words = {v: {w["answer"]: w for w in day["puzzles"][v]["words"]} for v in VERSIONS}
    kinds = {v: {c["answer"]: c["type"] for c in day["predictions"][v]["clues"]} for v in VERSIONS}
    results = {v: _scores(day, v) for v in VERSIONS}

    def solved(version, answer, fan=None):
        return sum(g["status"][words[version][answer]["id"]] == "solved" for g in games_of(day, version)
                   if fan in (None, g["persona"]))

    same = [a for a in words["before"] if words["before"][a]["clue"] == words["after"][a]["clue"]]
    changed = [a for a in words["before"] if a not in same]
    games = results["before"]["games"]
    total = {v: sum(map(sum, results[v]["scores"].values())) for v in VERSIONS}
    away = {v: sum(distance(s) for scores in results[v]["scores"].values() for s in scores) for v in VERSIONS}
    affairs = [s for v in VERSIONS for s in results[v]["scores"]["current_affairs_fan"]]
    expected = [f"{day['predictions'][v]['personas']['current_affairs_fan']['average_solved']:.1f}" for v in VERSIONS]
    # The unchanged clue whose result moved up most for one fan.
    luck = max(((a, fan) for a in same for fan in FANS),
               key=lambda pair: solved("after", *pair) - solved("before", *pair))
    clue = words["after"][luck[0]]["clue"]
    each = games // len(FANS)
    return {
        "day": day_name(SAME_DATE),
        "same": f"The grid, all {len(words['before'])} answers and {len(same)} of the {len(words['before'])} clues.",
        "different": [{v: {"clue": words[v][a]["clue"], "detail": kinds[v][a] == "detail", "solved": solved(v, a),
                           "games": games} for v in VERSIONS} for a in changed],
        "why": [
            f"There was little left to differ. Over {games} games each, the fans solved {total['before']} words in the "
            f"untrained creator's puzzle and {total['after']} in the trained creator's.",
            f"Those extra words landed on fans who already had enough. Added up, the scores were {away['before']} words "
            f"from the target before and {away['after']} after, all of them above it.",
            f"The current affairs fan solved at least {min(affairs)} words in all {len(affairs)} games. The untrained "
            f"creator expected {expected[0]} and the trained one {expected[1]}, so both underestimated this fan.",
        ],
        "unclear": f"Something else moved the scores too. \u201c{clue}\u201d was the same in both puzzles, yet the "
                   f"{FANS[luck[1]]} solved it in {solved('before', *luck)} of {each} games in one and "
                   f"{solved('after', *luck)} of {each} in the other. The wording of that clue cannot be "
                   "the reason. With so few games, the saved files cannot show how much came from the two new clues "
                   "and how much was chance.",
    }


def first_chance(weights, clue, fan):
    return predict.chance(weights, clue["personas"][fan]["inputs"], 0, len(clue["answer"]))


def biggest_changes(day, start, trained):
    """The clues whose chance moved most for any one fan, and the weight that moved it most."""
    found = {}
    for version in VERSIONS:
        text = {w["id"]: w["clue"] for w in day["puzzles"][version]["words"]}
        for clue in day["predictions"][version]["clues"]:
            for fan, name in FANS.items():
                before, after = (first_chance(w, clue, fan) for w in (start, trained))
                inputs = clue["personas"][fan]["inputs"]
                way = 1 if after > before else -1
                cause = max(inputs, key=lambda n: way * inputs[n] * (trained[n] - start[n]))
                results = [g["status"][clue["word"]] for g in games_of(day, version) if g["persona"] == fan]
                entry = {"clue": text[clue["word"]], "puzzle": version, "fan": name, "before": before, "after": after,
                         "cause": cause, "lesson": LESSONS[cause][0 if trained[cause] > start[cause] else 1],
                         "solved": results.count("solved"), "games": len(results)}
                best = found.get(entry["clue"])  # each clue once, with the fan it changed most for
                if best is None or abs(after - before) > abs(best["after"] - best["before"]):
                    found[entry["clue"]] = entry
    return sorted(found.values(), key=lambda e: -abs(e["after"] - e["before"]))[:CLUES_SHOWN]


def _scores(day, version):
    games = games_of(day, version)
    return {"scores": {fan: [g["words_solved"] for g in games if g["persona"] == fan] for fan in FANS},
            "average": f"{statistics.mean(g['words_solved'] for g in games):.1f}",
            "on_target": sum(distance(g["words_solved"]) == 0 for g in games), "games": len(games)}
