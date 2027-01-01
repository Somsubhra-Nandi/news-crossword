"""Shows the five learning rounds and the before/after results again, from saved files only.

Run with:  python -m crossword.show.replay
It needs no keys and no internet.
"""
import sys

from crossword.evaluation.evidence import STAGES
from crossword.show import saved
from crossword.show.saved import FANS, MissingResults, day_name

TITLE = "REPLAY of saved results"


def replay_text(outputs=saved.OUTPUTS):
    lines = [TITLE, "Nothing is played again: no AI, no news and no keys are used.", "",
             "THE FIVE LEARNING ROUNDS", "The aim is 5 or 6 of 8 words for every fan. * marks a score on target.",
             "Prediction error: lower is better.", "",
             f"{'Round':<7}{'News date':<15}" + "".join(f"{fan:<22}" for fan in FANS.values()) + "Prediction error"]
    for r in saved.training_rounds(outputs):
        scores = [f"{r['scores'][p]}{'*' if r['scores'][p] in (5, 6) else ''}" for p in FANS]
        lines += [f"{r['round']:<7}{day_name(r['news_date']):<15}" + "".join(f"{s:<22}" for s in scores)
                  + f"{r['error']:.3f}",
                  f"       It learned that {' and that '.join(r['lessons'])}."]
    result = saved.before_after(outputs)
    days = ", ".join(map(day_name, result["dates"]))
    lines += ["", "BEFORE AND AFTER TRAINING",
              f"{len(result['dates'])} of {result['planned']} test dates are done: {days}.", "",
              f"{'':<40}{'Before':<12}{'After':<12}"]
    lines += [f"{what:<40}{before:<12}{after:<12}{change}" for what, before, after, change in result["rows"]]
    lines += ["", "LEARNING CURVE", "Prediction error on the test days, with the weights saved after each round."]
    for curve in result["curves"]:
        lines += ["", f"{curve['days']} ({curve['label']})",
                  "".join(f"{stage:<10}" for stage in STAGES),
                  "".join(f"{f'{error:.3f}':<10}" for error in curve["errors"]), curve["summary"]]
    fake = result["fake_feedback"]
    lines += ["", f"Against {fake['shuffles']} trainings on scrambled results, the real one ranks "
              f"{fake['real_training_rank']} of {fake['shuffles'] + 1}. This is weak evidence: the untrained "
              f"creator would rank {fake['start_rank']}.", "", result["limits"], "",
              "These figures were worked out again from the saved games. They "
              + ("match" if result["same_as_saved_report"] else "DO NOT MATCH")
              + " outputs/evaluation/results.json.", TITLE]
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(replay_text())
    except MissingResults as problem:
        sys.exit(f"Cannot replay: {problem}")


if __name__ == "__main__":
    main()
