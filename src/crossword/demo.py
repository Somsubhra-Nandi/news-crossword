"""Demo with made-up data: build a puzzle, play it three times, save and check it.

Run with:  python -m crossword.demo --seed 1
"""
import argparse
import random
import subprocess
import sys
from pathlib import Path

from crossword.config import MISS_LIMITS
from crossword.demo_data import TEST_CLUES, TEST_DATE
from crossword.fake_player import FakePlayer
from crossword.grid import build_grids
from crossword.puzzle_writer import make_puzzle, save_puzzle
from crossword.referee import Referee, play_game

PROJECT = Path(__file__).resolve().parents[2]
OUTPUT = Path("outputs/test_data/TEST-DATA-puzzle.json")
CHANCES = {"sports_fan": 0.6, "entertainment_fan": 0.7, "current_affairs_fan": 0.5}


def play_all(puzzle, chances, seed):
    """One separate game per persona. Returns the finished referees."""
    answers = {w["id"]: w["answer"] for w in puzzle["words"]}
    referees = []
    for persona, miss_limit in MISS_LIMITS.items():
        referee = Referee(puzzle, persona, miss_limit)
        rng = random.Random(f"{seed}-{persona}")
        play_game(referee, FakePlayer(answers, chances[persona], rng))
        referees.append(referee)
    return referees


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=1, help="same seed, same puzzle")
    seed = parser.parse_args().seed

    print("TEST DATA: made-up words and a fake player. Scores mean nothing.\n")
    grids = build_grids(list(TEST_CLUES), seed)
    print(f"Built {len(grids)} different valid grids. Using the first:\n")
    puzzle = make_puzzle(f"TEST-DATA-seed-{seed}", TEST_DATE, grids[0], TEST_CLUES)
    for row in puzzle["grid"]:
        print("  " + " ".join(row))
    print()
    for word in puzzle["words"]:
        print(f"  {word['id']:>3}  {word['answer']:<9}  {word['clue']}")

    referees = play_all(puzzle, CHANCES, seed)
    for referee in referees:
        record = referee.play_record()
        print(f"\n{record['persona']}: solved {record['words_solved']} of 8, "
              f"stopped because: {record['stop_reason']}")
        for a in record["attempts"]:
            result = "correct" if a["correct"] else "miss"
            print(f"  {a['word']:>3}  saw {a['letters_before']:<9}  "
                  f"guessed {a['guess'] or '(blank)':<9}  {result}")
        skipped = [w for w, status in record["status"].items() if status == "not attempted"]
        print(f"  not attempted: {', '.join(skipped) or 'none'}")

    save_puzzle(puzzle, [r.official_play() for r in referees], PROJECT / OUTPUT)
    print(f"\nSaved {OUTPUT.as_posix()}\nOfficial checker says:", flush=True)
    # Run the real checker, using a relative path so no private folder names are printed.
    command = [sys.executable, "starter/check_puzzle.py", OUTPUT.as_posix()]
    return subprocess.run(command, cwd=PROJECT).returncode


if __name__ == "__main__":
    sys.exit(main())
