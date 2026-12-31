"""What the creator learns from one round of real games.

Two separate things change: the prediction weights (a little, every round) and at most one
playbook setting. Clues that a persona never tried are not used for either.
"""
import math

from crossword import config, predict

SETTINGS = {  # playbook setting -> (its name in the log, which way "more of it" pushes scores)
    "headline_answers": ("answers that appear in a headline", "up"),
    "detail_clues": ("detail clues", "down"),
    "well_known_answers": ("well-known answers", "up"),
    **{topic: (f"{topic.replace('_', ' ')} answers", "up") for topic in config.NEWS_CATEGORIES},
}


def learn(playbook, predictions, games, past_tries, choose):
    """Returns (the next playbook, what happened and why, this round's tries).

    choose(menu, summary) picks one item of the menu, or none: (item number or None, why).
    """
    tries = tries_of(predictions, games)
    everything = past_tries + tries
    before = playbook["weights"]
    after = updated_weights(before, everything)
    scores = {g["persona"]: g["words_solved"] for g in games}
    rates = solve_rates(tries)

    shifts = dict(playbook["shifts"])
    check = check_change(playbook["last_change"], rates, predictions["preferences"])
    change, menu, note = None, [], ""
    pointers = possible_changes(scores, rates, everything, shifts)  # what this round points to
    if check and check["result"] == "undone":
        shifts[check["setting"]] -= check["step"]
        note = "The undo is this round's only change."
    else:
        last_time = [tuple(pointer) for pointer in playbook["pointed_to"]]
        menu = [item for item in pointers if (item["setting"], item["step"]) in last_time]
        note = "No change was supported by two rounds in a row."
        if not config.PLAYBOOK_CHANGES:
            menu, note = [], "Playbook changes are turned off; only the weights learn."
    if menu:
        number, why = choose(menu, {"scores": scores, "lessons": playbook["lessons"]})
        note = why
        if number is not None:
            change = {**menu[number], "why": why}
            shifts[change["setting"]] += change["step"]

    lesson = _lesson(scores, change, check)
    next_playbook = {"version": playbook["version"] + 1, "weights": after, "shifts": shifts,
                     "last_change": change,
                     "pointed_to": [[item["setting"], item["step"]] for item in pointers],
                     "lessons": [*playbook["lessons"], lesson][-5:]}
    return next_playbook, {
        "scores": scores,
        "solve_rates": {who: {"solved": s, "tried": t} for who, (s, t) in rates.items()},
        "prediction_error": round(error(tries, before), 4),
        "surprises": surprises(tries, before),
        "weight_changes": {name: [round(before[name], 3), round(after[name], 3)]
                           for name in before if abs(after[name] - before[name]) >= 0.005},
        "previous_change": check,
        "menu": menu,
        "change": change,
        "note": note,
    }, tries


# ----- What really happened -----

def tries_of(predictions, games):
    """One row per try, with what was known just before it. Untried clues have no row.

    A clue tried n times gives rows of weight 1/n, so together they count as a single try.
    """
    clues = {c["word"]: c for c in predictions["clues"]}
    rows = []
    for game in games:
        words = [a["word"] for a in game["attempts"]]
        for attempt in game["attempts"]:
            clue = clues[attempt["word"]]
            shown = sum(letter != "." for letter in attempt["letters_before"])
            rows.append({
                "persona": game["persona"], "answer": clue["answer"],
                "inputs": {**clue["personas"][game["persona"]]["inputs"],
                           "letters_shown": shown / len(clue["answer"])},
                "correct": int(attempt["correct"]),
                "weight": 1 / words.count(attempt["word"]),
                "last_try": attempt is [a for a in game["attempts"]
                                        if a["word"] == attempt["word"]][-1],
                "headline_answers": clue["in_headline"],
                "detail_clues": clue["type"] == "detail",
                "well_known_answers": clue["well_known"],
                **{topic: clue["topic"] == topic for topic in config.NEWS_CATEGORIES},
            })
    return rows


def solve_rates(tries):
    """"all" and each persona -> (clues solved, clues tried). A retried clue counts once."""
    rates = {}
    for who in ["all", *config.MISS_LIMITS]:
        final = [t for t in tries if t["last_try"] and who in ("all", t["persona"])]
        rates[who] = (sum(t["correct"] for t in final), len(final))
    return rates


def error(tries, weights):
    """Brier score: the average squared gap between the predicted chance and the result."""
    gaps = sum(t["weight"] * (predict.squash(weights, t["inputs"]) - t["correct"]) ** 2 for t in tries)
    return gaps / sum(t["weight"] for t in tries)


def surprises(tries, weights):
    """The three results furthest from the prediction, if they really were unexpected."""
    found = []
    for t in tries:
        chance = predict.squash(weights, t["inputs"])
        if t["last_try"] and abs(chance - t["correct"]) > 0.6:
            found.append({"persona": t["persona"], "answer": t["answer"],
                          "chance": round(chance, 2), "solved": bool(t["correct"])})
    return sorted(found, key=lambda s: -abs(s["chance"] - s["solved"]))[:3]


# ----- Prediction weights -----

def updated_weights(now, tries):
    """Refit on every official try so far, held close to the starting weights.

    Gradient descent: repeatedly nudge each weight in the direction that lowers the error. The
    pull towards the starting weights stops a few results from moving them far, and no weight
    may move more than MAX_WEIGHT_STEP in one round.
    """
    start = predict.START_WEIGHTS
    names = [name for name in start if name != "article_rank"]  # always 1, so nothing to learn
    pull = config.LEARNING_PULL
    size = sum(t["weight"] * sum(x * x for x in t["inputs"].values()) for t in tries)
    step = 1 / (pull + size / 4)  # small enough that the error always falls
    weights = dict(now)
    for _ in range(400):
        slope = {name: pull * (weights[name] - start[name]) for name in names}
        for t in tries:
            gap = t["weight"] * (predict.squash(weights, t["inputs"]) - t["correct"])
            for name in names:
                slope[name] += gap * t["inputs"][name]
        for name in names:
            weights[name] -= step * slope[name]
    limit = config.MAX_WEIGHT_STEP
    return {name: now[name] + max(-limit, min(limit, weights[name] - now[name])) for name in start}


# ----- Playbook changes -----

def possible_changes(scores, rates, tries, shifts):
    """Every allowed change that this round points to, with its evidence and expected effect.

    tries: all official rounds so far. A change is only made if the round before pointed to the
    same one, so a single odd round is not enough.
    """
    low, high = config.TARGET_SOLVED
    wanted = {who: "down" if score > high else "up" for who, score in scores.items()
              if not low <= score <= high}
    if not wanted:
        return []
    same_way = len(set(wanted.values())) == 1
    menu = []
    if same_way:  # these settings push all three personas, so they must all need the same push
        who = next(iter(wanted)) if len(wanted) == 1 else "all"
        for setting in ("headline_answers", "detail_clues", "well_known_answers"):
            _offer(menu, setting, who, next(iter(wanted.values())), rates, tries, shifts)
    for persona, direction in wanted.items():
        _offer(menu, config.INTERESTS[persona], persona, direction, rates, tries, shifts)
    return menu


def _offer(menu, setting, who, direction, rates, tries, shifts):
    name, more_pushes = SETTINGS[setting]
    step = 1 if more_pushes == direction else -1
    if abs(shifts[setting] + step) > config.MAX_SHIFT:
        return
    final = [t for t in tries if t["last_try"] and who in ("all", t["persona"])]
    with_it = [t["correct"] for t in final if t[setting]]
    without = [t["correct"] for t in final if not t[setting]]
    if min(len(with_it), len(without)) < config.MIN_GROUP:
        return  # too few results to compare
    gap = 100 * (sum(with_it) / len(with_it) - sum(without) / len(without))
    if gap * (1 if more_pushes == "up" else -1) < config.CHANGE_POINTS:
        return  # the results do not show that this setting matters
    solved, tried = rates[who]
    menu.append({
        "setting": setting, "step": step,
        "what": f"one {'more' if step > 0 else 'fewer'} of the {name}",
        "evidence": f"{'all personas' if who == 'all' else who} solved {sum(with_it)} of "
                    f"{len(with_it)} {name} and {sum(without)} of {len(without)} others",
        "gap": round(abs(gap)),
        "metric": who, "direction": direction, "before": round(100 * solved / tried),
    })


def check_change(change, rates, preferences):
    """Did the metric named by the last change move the way it was expected to?

    If the day's stories did not allow the change, it cannot have caused anything. "Went as
    expected" is not proof either: an unusual round is often followed by a normal one.
    """
    if change is None:
        return None
    solved, tried = rates[change["metric"]]
    after = round(100 * solved / tried) if tried else None
    result = "inconclusive"
    used = preferences.get(change["setting"])  # missing if the setting is back at 0
    happened = used is None or used["got"] != used["without_it"]
    if happened and tried >= config.MIN_TRIED:
        moved = (after - change["before"]) * (1 if change["direction"] == "up" else -1)
        if moved >= config.CHANGE_POINTS:
            result = "went as expected"
        elif moved <= -config.CHANGE_POINTS:
            result = "undone"
    return {**{k: change[k] for k in ("setting", "step", "what", "metric", "direction", "before")},
            "after": after, "tried": tried, "result": result}


def _lesson(scores, change, check):
    text = "Scores " + ", ".join(f"{who} {n}" for who, n in scores.items()) + "."
    if check:
        text += f" Earlier change ({check['what']}): {check['result']}."
    if change:
        text += f" Changed: {change['what']}."
    return text


# ----- Choosing from the menu -----

SYSTEM = """You help a crossword creator learn from real games. Three players each solved some of \
8 words, and the aim is for each of them to solve 5 or 6.
You get a menu of possible changes for the next puzzle, each with its evidence. Pick the one \
change best supported by its evidence, or none if the evidence is weak or mixed. Prefer larger \
gaps based on more clues, and do not repeat a change that an earlier lesson says was undone.
In "why", give your reason in under 30 plain words. Use only numbers from the menu."""

SCHEMA = {
    "type": "object",
    "properties": {"why": {"type": "string"}, "choice": {"type": "integer"}},
    "required": ["why", "choice"], "additionalProperties": False,
}


def ask_claude(claude, menu, summary):
    """Let the model pick. Anything that is not on the menu counts as no change."""
    lines = [f"{n}. {item['what']}. Evidence: {item['evidence']}. Expected: the share of tried "
             f"clues solved by {item['metric']} goes {item['direction']} from {item['before']}%."
             for n, item in enumerate(menu, start=1)]
    prompt = "\n".join(["Scores out of 8: " + ", ".join(f"{w} {s}" for w, s in summary["scores"].items()),
                        "Earlier lessons:", *(summary["lessons"] or ["none"]),
                        "Menu (0 means no change):", *lines])
    reply = claude.ask("choose change", config.POLICY_MODEL, SYSTEM, prompt, SCHEMA,
                       config.POLICY_MAX_TOKENS)
    if 1 <= reply["choice"] <= len(menu):
        return reply["choice"] - 1, reply["why"]
    if reply["choice"] == 0:
        return None, reply["why"]
    return None, "The model chose something that is not on the menu, so nothing was changed."


def biggest_gap(menu, summary):
    """The free stand-in for ask_claude, for fake players and tests."""
    number = max(range(len(menu)), key=lambda n: menu[n]["gap"])
    return number, "It has the biggest gap."
