"""Extra checks on the finished before/after test, from saved files only. No AI, no news.

Run with:  python -m crossword.evaluation.evidence

They were thought of after the results of 28 and 29 December were known, so on those days they are
exploratory. The same checks run unchanged on 31 December, by itself. Nothing here learns, and no
other round's weights are ever chosen because of them: the submitted creator is always round 5's.
"""
import json
import sys
from pathlib import Path

from crossword import config, learn
from crossword.evaluation.measures import VERSIONS, day_scores, games_of

OUTPUTS = Path(__file__).resolve().parents[3] / "outputs"
SEEN_DATES = ("2026-12-28", "2026-12-29")  # their results were known before these checks were written
EXPLORATORY = "exploratory: checked after seeing the results"
REPEAT = "repeat: the checks were fixed before this day's news was seen"
STAGES = ["Start", *(f"Round {n}" for n in range(1, len(config.TRAINING_DATES) + 1))]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stage_weights(outputs=OUTPUTS, read=read):
    """The starting weights, then the saved weights after each official round."""
    playbooks = [read(outputs / "creators" / "before.json")["playbook"]]
    playbooks += [read(outputs / "training" / f"playbook-after-round-{n}.json") for n in range(1, len(STAGES))]
    return [playbook["weights"] for playbook in playbooks]


def training_tries(outputs=OUTPUTS, read=read):
    """Every try of the five official training rounds together."""
    rounds = [read(outputs / "training" / f"round-{n}.json") for n in range(1, len(STAGES))]
    return [t for r in rounds for t in learn.tries_of(r["predictions"], r["games"])]


def groups(days):
    """(label, its days) for the days seen before these checks were written, then each later day alone."""
    seen = [day for day in days if day["news_date"] in SEEN_DATES]
    later = [day for day in days if day["news_date"] not in SEEN_DATES]
    return ([(EXPLORATORY, seen)] if seen else []) + [(REPEAT, [day]) for day in later]


def tries_in(days, first_games_only=False):
    """Every try, as in the main measure, with "first_try" added. A shared puzzle counts once."""
    rows = []
    for day in days:
        for version in ("after",) if day["same_puzzle"] else VERSIONS:
            for game in games_of(day, version):
                if first_games_only and game["number"] != 1:
                    continue
                tried = set()
                for row in learn.tries_of(day["predictions"][version], [game]):
                    rows.append({**row, "first_try": row["answer"] not in tried})
                    tried.add(row["answer"])
    return rows


# ----- The checks -----

def learning_curve(tries, stages):
    """The prediction error of each stage's weights on the same tries."""
    return [learn.error(tries, weights) for weights in stages]


def undo_each(tries, start, trained):
    """(weight, trained error, error with only that weight back at its start), most harmful undo first."""
    full = learn.error(tries, trained)
    undone = [(name, full, learn.error(tries, {**trained, name: start[name]})) for name in start]
    return sorted(undone, key=lambda row: -row[2])


def splits(tries):
    """(what, its tries) for each pair of groups.

    In each half a clue still counts once per game: a first try has weight 1, and retries share 1.
    """
    firsts = [{**t, "weight": 1} for t in tries if t["first_try"]]
    # A clue tried n times has weight 1/n on each try, so its n - 1 retries get 1 / (n - 1).
    retries = [{**t, "weight": 1 / (1 / t["weight"] - 1)} for t in tries if not t["first_try"]]
    return [
        ("First tries", firsts), ("Retries", retries),
        ("Own topic", [t for t in tries if t["inputs"]["own_topic"]]),
        ("Other topics", [t for t in tries if not t["inputs"]["own_topic"]]),
        ("Headlines rank 1", [t for t in tries if t["inputs"]["headlines_rank"] == 1]),
        ("Headlines rank 2 or lower, or not guessed", [t for t in tries if t["inputs"]["headlines_rank"] != 1]),
    ]


RULES = {  # a simple rule -> how it sorts tries into groups
    "One fixed chance": lambda t: (),
    "Own topic only": lambda t: (t["inputs"]["own_topic"] == 1,),
    "Headlines rank only (first or not)": lambda t: (t["inputs"]["headlines_rank"] == 1,),
    "Own topic and headlines rank": lambda t: (t["inputs"]["own_topic"] == 1, t["inputs"]["headlines_rank"] == 1),
}


def fit_rule(group_of, training):
    """group -> (the share solved in training, how many tries). That share is the rule's predicted chance."""
    found = {}
    for t in training:
        found.setdefault(group_of(t), []).append(t)
    return {group: (sum(t["weight"] * t["correct"] for t in some) / sum(t["weight"] for t in some), len(some))
            for group, some in found.items()}


def rule_error(group_of, chances, tries, fallback):
    """The same Brier score as learn.error(), for a simple rule.

    fallback: the chance for a group that never came up in training. It is the one fixed chance.
    """
    gaps = sum(t["weight"] * (chances.get(group_of(t), (fallback,))[0] - t["correct"]) ** 2 for t in tries)
    return gaps / sum(t["weight"] for t in tries)


def against_simple_rules(tries, training, stages):
    """(what, its error) for the creator and every simple rule, best first. All score the same tries."""
    rows = [("**The creator after training**", learn.error(tries, stages[-1])),
            ("The creator before training", learn.error(tries, stages[0]))]
    fallback = fit_rule(RULES["One fixed chance"], training)[()][0]
    rows += [(name, rule_error(group_of, fit_rule(group_of, training), tries, fallback))
             for name, group_of in RULES.items()]
    return sorted(rows, key=lambda row: row[1])


def slices(days):
    """(what, days, first games only) for first games and for each day separately."""
    found = [("First games only", days, True)]
    if len(days) > 1:
        for day in days:
            found += [(f"{day['news_date']}, all games", [day], False),
                      (f"{day['news_date']}, first games only", [day], True)]
    return found


# ----- The report -----

def evidence_text(days, stages, training):
    start, trained = stages[0], stages[-1]
    lines = ["# Extra checks on the before/after test", "",
             "Written automatically from saved files. Prediction error is the Brier score: lower is better. "
             "\"Before\" is the starting weights and \"after\" is the weights after round 5.", "",
             "The submitted creator is always the one after round 5. No other round is chosen because of "
             "anything here.", "",
             "The simple rules further down were fitted only on the five training rounds. Each predicts the share "
             "of training tries that were solved in the same group, and nothing else. As in the creator's own training, "
             "a clue tried n times counts as one try. A group that never came up in training would get the one fixed "
             "chance, but every possible group did come up, so this is never needed:", ""]
    lines += _table(["Rule", "Group", "Predicted chance", "Training tries"],
                    [[name, _group_name(name, group), f"{chance:.0%}", str(number)]
                     for name, group_of in RULES.items()
                     for group, (chance, number) in sorted(fit_rule(group_of, training).items(), reverse=True)])
    for label, some in groups(days):
        tries = tries_in(some)
        lines += [f"## {' and '.join(day['news_date'] for day in some)}", "", f"**{label}**", ""]

        lines += ["### Prediction error after each round", ""]
        columns = [("Together", tries)] if len(some) > 1 else []
        columns += [(day["news_date"], tries_in([day])) for day in some]
        curves = [learning_curve(t, stages) for _, t in columns]
        lines += _table(["Weights", *(name for name, _ in columns)],
                        [[stage, *(f"{curve[n]:.4f}" for curve in curves)] for n, stage in enumerate(STAGES)])

        lines += ["### Against simple rules", "",
                  "Prediction error on the same tries, best first. If a simple rule is above the trained creator, "
                  "the rule predicted better.", ""]
        scored = [dict(against_simple_rules(t, training, stages)) for _, t in columns]
        lines += _table(["Who predicts", *(name for name, _ in columns)],
                        [[who, *(f"{errors[who]:.4f}" for errors in scored)] for who in scored[0]])

        lines += ["### Undoing one learned weight at a time", "",
                  "Each row puts one weight back to its starting value and keeps the others as trained. "
                  "Weights work together, so the changes do not add up to the whole improvement.", ""]
        lines += _table(["Weight put back", "Start", "Trained", "Error", "Change in error"],
                        [[name, f"{start[name]:.2f}", f"{trained[name]:.2f}", f"{error:.4f}", _gap(full, error)]
                         for name, full, error in undo_each(tries, start, trained)])

        lines += ["### Where the predictions got better or worse", ""]
        lines += _table(["Tries", "Number", "Solved", "Before", "After", "Change in error"],
                        [[name, str(len(part)), *_errors(part, start, trained)] for name, part in splits(tries)])

        lines += ["### First games only, and each day", "",
                  "Game 1 is the official game, so it leaves out the repeats.", ""]
        lines += _table(["Games", "Error before", "after", "On 5-6 before", "after",
                         "Distance before", "after", "All three on 5-6 before", "after"],
                        [_slice_row(*one, start, trained) for one in slices(some)])
    return "\n".join(lines)


def _group_name(rule, group):
    if not group:
        return "every try"
    topic, rank = ("own topic", "other topic"), ("guessed first from headlines", "not guessed first from headlines")
    names = {"Own topic only": [topic], "Headlines rank only (first or not)": [rank]}.get(rule, [topic, rank])
    return ", ".join(name[0 if yes else 1] for name, yes in zip(names, group))


def _errors(tries, start, trained):
    if not tries:
        return ["-"] * 4
    before, after = learn.error(tries, start), learn.error(tries, trained)
    solved = sum(t["correct"] for t in tries) / len(tries)
    return [f"{solved:.0%}", f"{before:.4f}", f"{after:.4f}", _gap(before, after)]


def _slice_row(name, days, first_only, start, trained):
    tries = tries_in(days, first_only)
    scores = [day_scores(days, version, first_only) for version in VERSIONS]
    return [name, f"{learn.error(tries, start):.4f}", f"{learn.error(tries, trained):.4f}",
            *(f"{s['on_target']} of {s['games']}" for s in scores),
            *(f"{s['average_distance']:.2f}" for s in scores),
            *(f"{s['hits']} of {s['sets']}" for s in scores)]


def _gap(before, after):
    if abs(after - before) < 0.00005:
        return "same"
    return f"{'worse' if after > before else 'better'} by {abs(after - before):.4f}"


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(row) + " |" for row in rows), ""]


def build(outputs=OUTPUTS):
    """The report for every finished final date."""
    folder = outputs / "evaluation"
    days = [read(folder / f"{d}.json") for d in read(folder / "results.json")["dates"]]
    return evidence_text(days, stage_weights(outputs), training_tries(outputs))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    text = build()
    (OUTPUTS / "evaluation" / "evidence.md").write_text(text, encoding="utf-8")
    print(text + "\nSaved as outputs/evaluation/evidence.md. Nothing was spent.")


if __name__ == "__main__":
    main()
