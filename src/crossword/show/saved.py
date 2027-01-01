"""Reads the saved training rounds and before/after results, and puts them in plain words."""
import json
import statistics
from datetime import date
from pathlib import Path

from crossword import config
from crossword.evaluation import evidence, measures
from crossword.evaluation.measures import VERSIONS

OUTPUTS = Path(__file__).resolve().parents[3] / "outputs"
FINAL_DATES = ["2026-12-28", "2026-12-29", "2027-01-02"]  # final-1, final-2, final-3
FANS = {p: p.replace("_", " ") for p in config.MISS_LIMITS}

# Prediction weight -> what a rise means, and what a fall means.
LESSONS = {
    "always": ("clues are easier than it thought", "clues are harder than it thought"),
    "detail_clue": ("detail clues are less hard than it thought", "detail clues are harder than it thought"),
    "own_topic": ("having read the full article helps more", "having read the full article helps less"),
    "in_headline": ("seeing the answer in a headline helps more", "seeing the answer in a headline helps less"),
    "no_news_rank": ("general knowledge helps more", "general knowledge helps less"),
    "headlines_rank": ("being guessable from headlines helps more", "being guessable from headlines helps less"),
    "letters_shown": ("crossing letters help more", "crossing letters help less"),
    **{p: (f"the {fan} is stronger than it thought", f"the {fan} is weaker than it thought")
       for p, fan in FANS.items()},
}


class MissingResults(Exception):
    """A saved file that should be there is not."""


def read(path):
    if not path.exists():
        raise MissingResults(f"outputs/{path.parent.name}/{path.name} is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def day_name(iso, year=False):
    day = date.fromisoformat(iso)
    return f"{day.day} {day:%B}" + (f" {day.year}" if year else "")


def training_rounds(outputs=OUTPUTS):
    """One entry per official round: the scores, the prediction error and the two biggest lessons."""
    rounds = []
    for number in range(1, len(config.TRAINING_DATES) + 1):
        saved = read(outputs / "training" / f"round-{number}.json")
        learned = saved["learned"]
        moves = sorted(learned["weight_changes"].items(), key=lambda m: -abs(m[1][1] - m[1][0]))
        rounds.append({"round": number, "news_date": saved["news_date"], "scores": learned["scores"],
                       "error": learned["prediction_error"],
                       "lessons": [LESSONS[name][0 if new > old else 1] for name, (old, new) in moves[:2]]})
    return rounds


def before_after(outputs=OUTPUTS):
    """The before/after table, worked out again from every saved game.

    Each row is (what, before, after, "better", "worse" or "same").
    """
    folder = outputs / "evaluation"
    days = [read(folder / f"{d}.json") for d in FINAL_DATES if (folder / f"{d}.json").exists()]
    days = [day for day in days if day["finished"]]
    if not days:
        raise MissingResults("no before/after results are saved yet")
    weights = {v: read(outputs / "creators" / f"{v}.json")["playbook"]["weights"] for v in VERSIONS}
    shuffles = read(folder / "shuffled-weights.json")["weights"]
    results = measures.measure(days, weights, shuffles)

    rows, error = [], results["prediction_error"]
    _row(rows, "Prediction error", error["all"], "{:.3f}", lower_is_better=True)
    for news_date, errors in error["by_date"].items():
        _row(rows, f"Prediction error, {day_name(news_date)}", errors, "{:.3f}", lower_is_better=True)
    for persona, fan in {**FANS, "all": "all fans"}.items():
        target = {v: results["targets"][v][persona] for v in VERSIONS}
        _row(rows, f"{fan.capitalize()} on 5-6", {v: t["on_target"] / t["games"] for v, t in target.items()},
             words={v: f"{t['on_target']} of {t['games']}" for v, t in target.items()})
    _row(rows, "Average distance from 5-6, in words",
         {v: results["targets"][v]["all"]["average_distance"] for v in VERSIONS}, "{:.2f}", lower_is_better=True)
    worse_days = []
    for day in days:
        away = {v: statistics.mean(measures.distance(g["words_solved"]) for g in measures.games_of(day, v))
                for v in VERSIONS}
        _row(rows, f"Average distance, {day_name(day['news_date'])}", away, "{:.2f}", lower_is_better=True)
        if away["after"] > away["before"]:
            worse_days.append(day_name(day["news_date"]))
    both = results["all_three"]
    _row(rows, "All three on 5-6 together", {v: both[v]["hits"] / both[v]["sets"] for v in VERSIONS},
         words={v: f"{both[v]['hits']} of {both[v]['sets']}" for v in VERSIONS})

    different = len({word["answer"] for day in days for puzzle in day["puzzles"].values() for word in puzzle["words"]})
    limits = (f"This is {'an early sign' if len(days) < len(FINAL_DATES) else 'a small test'}, not proof: it covers only "
              f"{len(days)} news {'day' if len(days) == 1 else 'days'} and {different} "
              "different answers, and the fans are AI players, not people")
    if worse_days:
        limits += f"; on {' and '.join(worse_days)} the trained creator's scores were further from the target"
    return {"dates": [day["news_date"] for day in days], "planned": len(FINAL_DATES), "rows": rows,
            "curves": learning_curves(days, outputs), "fake_feedback": results["fake_feedback"], "limits": limits + ".",
            "same_as_saved_report": results == read(folder / "results.json")}


def learning_curves(days, outputs=OUTPUTS):
    """How well the weights from each round predict the same unseen days. See evaluation/evidence.py."""
    curves, stages = [], evidence.stage_weights(outputs, read)
    for label, some in evidence.groups(days):
        errors = evidence.learning_curve(evidence.tries_in(some), stages)
        best, last = errors.index(min(errors)), len(errors) - 1
        summary = f"From {errors[0]:.3f} at the start to {errors[last]:.3f} after round {last}."
        if best != last:
            place = f"after round {best}" if best else "at the start"
            summary += (f" The lowest was {place} ({errors[best]:.3f}), but the final creator is still the one "
                        f"after round {last}: choosing another now would mean learning from the test.")
        curves.append({"days": " and ".join(day_name(day["news_date"]) for day in some), "label": label,
                       "errors": errors, "summary": summary})
    return curves


def _row(rows, what, values, style="", words=None, lower_is_better=False):
    before, after = (values[v] for v in VERSIONS)
    result = "same" if after == before else "better" if (after < before) == lower_is_better else "worse"
    rows.append((what, *((words or {})[v] if words else style.format(values[v]) for v in VERSIONS), result))
