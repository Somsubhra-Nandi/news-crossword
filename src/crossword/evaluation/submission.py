"""Makes the files to send: submission/final-1.json, final-2.json and, once it exists, final-3.json.

Run with:  python -m crossword.evaluation.submission

Each is an exact copy of the official puzzle in outputs/final/, except that puzzle_id becomes
"final-1", "final-2" or "final-3", as the assignment asks. Free, and can be repeated.
"""
import json
import sys

from crossword.evaluation.run import FINAL_DATES, OUTPUTS
from crossword.news import PROJECT
from crossword.puzzle_writer import save_puzzle
from crossword.saved_run import PrivateDataError, private_problem
from crossword.train import TrainingError, check_officially

SUBMISSION = PROJECT / "submission"


def make_submission(source=OUTPUTS / "final", target=SUBMISSION):
    """Copy every finished final puzzle and run the official checker. Returns (made, missing) names."""
    made, missing = [], []
    for number, news_date in enumerate(FINAL_DATES, start=1):
        name = f"final-{number}"
        path = source / f"{name}.json"
        if not path.exists():
            missing.append(name)
            continue
        text = path.read_text(encoding="utf-8")
        puzzle = json.loads(text)
        if puzzle["news_date"] != news_date:
            raise TrainingError(f"{name} should be for {news_date}, not {puzzle['news_date']}")
        problem = private_problem(text)
        if problem:
            raise PrivateDataError(f"{name} contains {problem}")
        copy = target / f"{name}.json"
        save_puzzle({**puzzle, "puzzle_id": name}, puzzle["plays"], copy)
        check_officially(copy)
        made.append(name)
    return made, missing


def main():
    try:
        made, missing = make_submission()
    except (PrivateDataError, TrainingError) as problem:
        sys.exit(f"Stopped: {problem}")
    for name in made:
        print(f"submission/{name}.json: made, and the official checker passes it.")
    for name in missing:
        print(f"submission/{name}.json: not yet, because outputs/final/{name}.json does not exist.")


if __name__ == "__main__":
    main()
