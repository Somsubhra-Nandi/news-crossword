"""Tries out grid selection on TEST data: choose one puzzle, then each persona plays it once.

Choose and predict, free:  python -m crossword.creator_trial 2026-12-20
Really play it:            python -m crossword.creator_trial 2026-12-20 --run
"""
import argparse
import json
import subprocess
import sys
from datetime import date

from crossword import config
from crossword.ai import AiError, Claude, project_total
from crossword.choose_grid import START_PLAYBOOK, choose_puzzle
from crossword.clues import load_clue_set
from crossword.grid import GridError
from crossword.news import PROJECT, NewsError, load_day
from crossword.player import play_ai_game
from crossword.player_trial import print_game, print_moves, print_puzzle
from crossword.puzzle_writer import save_puzzle
from crossword.referee import PlayerError
from crossword.saved_run import save_run

SEED = 1
FOLDER = PROJECT / "outputs" / "test_data"


def load_or_choose(clue_set, articles, folder=FOLDER):
    """Choose the day's puzzle once and save it with its predictions, before anyone plays."""
    name = f"TEST-DATA-{clue_set['news_date']}-choice"
    path = folder / f"{name}-predictions.json"
    if not path.exists():
        puzzle, predictions = choose_puzzle(clue_set, START_PLAYBOOK, SEED, name)
        save_run(path, {"label": "TEST DATA: predictions saved before play",
                        "puzzle": puzzle, "predictions": predictions}, articles)
    saved = json.loads(path.read_text(encoding="utf-8"))
    return saved["puzzle"], saved["predictions"]


def print_predictions(predictions):
    search = predictions["search"]
    print(f"\nPredicted chance that all three land on 5-6: {predictions['chance_all_on_target']:.1%}"
          f"  (from {search['grids']} grids and {search['options']} options, {search['seconds']} s)")
    for persona, p in predictions["personas"].items():
        print(f"  {persona}: {p['chance_on_target']:.0%} on target, average {p['average_solved']}")


def compare(predictions, records):
    """Predicted against real for every clue and persona."""
    print("\n| Clue | Type | In a headline | " + " | ".join(
        f"{p}: first look / by the end / real" for p in records) + " |")
    print("|---" * (3 + len(records)) + "|")
    for clue in predictions["clues"]:
        cells = []
        for persona, record in records.items():
            p = clue["personas"][persona]
            cells.append(f"{p['chance_by_letters_shown'][0]:.0%} / "
                         f"{p['chance_solved_by_the_end']:.0%} / {record['status'][clue['word']]}")
        print(f"| {clue['word']} {clue['answer']} | {clue['type']} "
              f"| {'yes' if clue['in_headline'] else 'no'} | " + " | ".join(cells) + " |")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("date", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--run", action="store_true", help="call Claude (costs money)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    claude = None
    try:
        day = load_day(args.date)
        clue_set = load_clue_set(day)
        if clue_set is None:
            sys.exit("Stopped: there is no saved clue set for that day")
        puzzle, predictions = load_or_choose(clue_set, day["articles"])
        print(f"TEST DATA from {args.date}. Not an official puzzle.\n")
        print_puzzle(puzzle, clue_set)
        print_predictions(predictions)
        if not args.run:
            print(f"\nNothing was spent. Project total: ${project_total():.4f}. Add --run to play.")
            return
        print("\nLIVE: real AI games")
        claude = Claude(args.date, limit=config.CREATOR_TRIAL_LIMIT)
        records, plays = {}, []
        for persona in config.MISS_LIMITS:
            records[persona], play = play_ai_game(claude, puzzle, persona, day["articles"],
                                                  f"{persona}, creator trial")
            plays.append(play)
            print_game(records[persona])
            print_moves(records[persona])
        compare(predictions, records)
        name = puzzle["puzzle_id"]
        save_run(FOLDER / f"{name}-games.json", {
            "label": "TEST DATA: a trial of grid selection, not an official result",
            "news_date": day["news_date"], "corpus_id": day["corpus_id"],
            "player_model": config.PLAYER_MODEL, "clue_set": clue_set, "puzzle": puzzle,
            "predictions": predictions, "games": list(records.values()),
            "cost_usd": round(claude.spent, 6),
            "seconds": round(sum(r["seconds"] for r in records.values()), 1)}, day["articles"])
        save_puzzle(puzzle, plays, FOLDER / f"{name}-puzzle.json")
        print("\nOfficial checker says:", flush=True)
        subprocess.run([sys.executable, "starter/check_puzzle.py",
                        f"outputs/test_data/{name}-puzzle.json"], cwd=PROJECT)
    except (AiError, GridError, NewsError, PlayerError) as error:
        sys.exit(f"Stopped: {error}")
    finally:
        if claude:
            print(f"\nThis run cost ${claude.spent:.4f}. "
                  f"Project total: ${project_total():.4f} of ${config.PROJECT_LIMIT:.2f}.")


if __name__ == "__main__":
    main()
