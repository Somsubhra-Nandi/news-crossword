"""Turns the measured results into a plain-language report. Rebuilt from saved files, never edited."""
from crossword import config
from crossword.evaluation.measures import VERSIONS, day_scores

VERDICTS = {
    "clearly better": "The trained creator predicted clearly better than the untrained one.",
    "slightly better": "The trained creator predicted slightly better, but not clearly.",
    "not better": "Training did not improve the creator's predictions.",
}
NAMES = {**{p: p.replace("_", " ") for p in config.MISS_LIMITS}, "all": "all personas"}


def report_text(days, results, planned, practice=False):
    error, targets = results["prediction_error"], results["targets"]
    lines = ["# Before/after test", ""]
    if practice:
        lines += ["**PRACTICE ONLY. The players were fake and nothing here is a real result.**", ""]
    lines += ["\"Before\" is the creator as it started. \"After\" is the same creator after the five "
              "training rounds. Written automatically from the saved games.", ""]
    if len(days) < planned:
        lines += [f"**Not finished: {len(days)} of {planned} dates are done, so this is not the result.**", ""]
    else:
        lines += [f"**{VERDICTS[results['verdict']]}**", ""]
    for news_date, what in days_that_got_worse(days, results):
        lines += [f"**One day got worse: on {news_date}, the trained creator did worse on {what}.**", ""]
    for news_date in results["same_puzzle"]:
        lines += [f"**Both creators chose the same puzzle on {news_date}.** Its games count for both, "
                  "so that date shows no difference in scores.", ""]

    lines += ["## 1. Prediction error (main measure)", "",
              "How far the predicted chances were from what happened. Lower is better: 0 is perfect, and "
              "always saying 50% gives 0.25. Both are scored on exactly the same tries.", "",
              "| Games | Tries | Before | After | Change |", "|---|---|---|---|---|"]
    rows = [("**All**", error["all"]), *error["by_date"].items(),
            *((f"The \"{v}\" creator's puzzles", e) for v, e in error["by_puzzle"].items())]
    if results["same_puzzle"]:
        rows[-1] = ("The \"after\" creator's puzzles, shared ones included", rows[-1][1])
    lines += [f"| {name} | {e['tries']} | {e['before']:.4f} | {e['after']:.4f} | "
              f"{_compare(e['before'], e['after'], '.4f')} |" for name, e in rows]
    lines += ["", f"These tries cover only {results['different_clues']} different clues, played several "
              "times each, so they say less than their number suggests.", ""]

    lines += ["## 2. How often each persona solved 5 or 6", "",
              "| Persona | On 5-6: before | after | Average distance: before | after |", "|---|---|---|---|---|"]
    for who, name in NAMES.items():
        b, a = (targets[v][who] for v in VERSIONS)
        lines.append(f"| {name} | {_share(b['on_target'], b['games'])} | {_share(a['on_target'], a['games'])} "
                     f"| {b['average_distance']:.2f} | {a['average_distance']:.2f} |")
    lines += ["", "Distance is in words: 0 for 5 or 6 solved, 1 for 4 or 7, and so on. Each day by itself, "
              "all personas together:", "",
              "| Day | On 5-6: before | after | Average distance: before | after | All three on 5-6: before | after |",
              "|---|---|---|---|---|---|---|"]
    for day in days:
        b, a = (day_scores([day], v) for v in VERSIONS)
        lines.append(f"| {day['news_date']} | {_share(b['on_target'], b['games'])} | {_share(a['on_target'], a['games'])} "
                     f"| {b['average_distance']:.2f} | {a['average_distance']:.2f} "
                     f"| {_share(b['hits'], b['sets'])} | {_share(a['hits'], a['sets'])} |")
    lines.append("")

    both = results["all_three"]
    lines += ["## 3. How often all three solved 5 or 6 together", "",
              *(f"- {v.capitalize()}: {_share(both[v]['hits'], both[v]['sets'])}" for v in VERSIONS), ""]

    fake = results["fake_feedback"]
    total = fake["shuffles"] + 1
    lines += ["## 4. Fake feedback test", "",
              f"The training results were shuffled {fake['shuffles']} times and the creator was trained on "
              "each shuffle. If real feedback taught it something true, it should beat these.", "",
              f"- Real training ranks **{fake['real_training_rank']} of {total}** (1 is best).",
              f"- The untrained weights would rank {fake['start_rank']} of {total}.",
              f"- Error with real training {error['all']['after']:.4f}. Shuffled: best {fake['best']:.4f}, "
              f"middle {fake['middle']:.4f}, worst {fake['worst']:.4f}.", ""]

    worse, better = changes(days, results)
    lines += ["## 5. What got worse", "", *(worse or ["- Nothing that was measured."]), "",
              "## 6. What got better", "", *(better or ["- Nothing that was measured."]), ""]

    lines += ["## 7. Every game", ""]
    for day in days:
        lines += _day_text(day, practice)
    return "\n".join(lines) + "\n"


def day_measures(day):
    """(what, before, after, which way is better, number style) for one day, all personas together."""
    b, a = (day_scores([day], v) for v in VERSIONS)
    return [("share of games on 5-6", b["on_target"] / b["games"], a["on_target"] / a["games"], 1, ".0%"),
            ("average distance from 5-6", b["average_distance"], a["average_distance"], -1, ".2f"),
            ("all three on 5-6 together", b["hits"] / b["sets"], a["hits"] / a["sets"], 1, ".0%")]


def days_that_got_worse(days, results):
    """(date, what got worse) for every single day on which any measure got worse."""
    found = []
    for day in days:
        error = results["prediction_error"]["by_date"][day["news_date"]]
        measures = [("prediction error", error["before"], error["after"], -1, ".4f"), *day_measures(day)]
        worse = [f"{what} ({before:{style}} to {after:{style}})" for what, before, after, good, style in measures
                 if (after - before) * good < 0]
        if worse:
            found.append((day["news_date"], " and ".join(worse)))
    return found


def changes(days, results):
    """Every measure that moved, as (what got worse, what got better)."""
    error, targets, both = results["prediction_error"], results["targets"], results["all_three"]
    moved = [("Prediction error overall", error["all"]["before"], error["all"]["after"], -1, ".4f")]
    moved += [(f"Prediction error on {d}", e["before"], e["after"], -1, ".4f")
              for d, e in error["by_date"].items()]
    for who, name in NAMES.items():
        b, a = (targets[v][who] for v in VERSIONS)
        moved += [(f"Share of games on 5-6, {name}", b["on_target"] / b["games"],
                   a["on_target"] / a["games"], 1, ".0%"),
                  (f"Average distance from 5-6, {name}", b["average_distance"], a["average_distance"], -1, ".2f")]
    moved.append(("All three on 5-6 together", *(both[v]["hits"] / both[v]["sets"] for v in VERSIONS), 1, ".0%"))
    moved += [(f"On {day['news_date']} alone, {what}", *rest) for day in days
              for what, *rest in day_measures(day)]
    worse, better = [], []
    for what, before, after, good, style in moved:
        if after != before:
            (better if (after - before) * good > 0 else worse).append(
                f"- {what}: {before:{style}} to {after:{style}}.")
    return worse, better


def _day_text(day, practice):
    lines = [f"### {day['news_date']}", ""]
    before, after = (day["predictions"][v]["clues"] for v in VERSIONS)
    if day["same_puzzle"]:
        lines.append("Both creators chose this puzzle.")
    else:
        shared = {c["answer"] for c in before} & {c["answer"] for c in after}
        details = [sum(c["type"] == "detail" for c in clues) for clues in (before, after)]
        lines.append(f"The two puzzles share {len(shared)} of 8 answers. Detail clues: {details[0]} before, "
                     f"{details[1]} after.")
    submitted = "" if practice else ", submitted"
    lines += ["", f"| Puzzle | Persona | Expected | Solved in games 1-5 (game 1 of \"after\" is the official one{submitted}) |",
              "|---|---|---|---|"]
    for version in (("after",) if day["same_puzzle"] else VERSIONS):
        for persona in config.MISS_LIMITS:
            scores = [str(g["words_solved"]) for g in day["games"]
                      if g["puzzle"] == version and g["persona"] == persona]
            expected = day["predictions"][version]["personas"][persona]["average_solved"]
            lines.append(f"| {'both' if day['same_puzzle'] else version} | {NAMES[persona]} | {expected:.1f} "
                         f"| {', '.join(scores)} |")
    usage = day["usage"]
    lines += ["", f"Run details: clue set from corpus {day['corpus_id']}, {usage['calls']} AI calls, "
              f"${usage['cost_usd']:.4f}.", ""]
    return lines


def _compare(before, after, style):
    if after == before:
        return "same"
    return f"{'better' if after < before else 'worse'} by {abs(after - before):{style}}"


def _share(part, whole):
    return f"{part} of {whole} ({part / whole:.0%})"
