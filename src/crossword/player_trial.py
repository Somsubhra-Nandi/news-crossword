"""Tries out the AI player on one TEST puzzle. Never part of the official results.

Show the puzzle, free:  python -m crossword.player_trial 2026-12-20
Really play it:         python -m crossword.player_trial 2026-12-20 --run
"""
import argparse
import json
import random
import subprocess
import sys
from collections import Counter
from datetime import date

from crossword import config
from crossword.ai import AiError, Claude, project_total
from crossword.clues import load_clue_set
from crossword.grid import GridError, build_grids
from crossword.news import DATA, PROJECT, NewsError, load_day
from crossword.player import play_ai_game
from crossword.puzzle_writer import make_puzzle, save_puzzle
from crossword.referee import PlayerError, normalise
from crossword.saved_run import save_run

GAMES = 3  # for each persona, to see how much the scores vary
NO_NEWS_PERSONA = "current_affairs_fan"  # it has the most patience, so it tries the most clues


def build_test_puzzle(clue_set, seed=1):
    """A random valid puzzle: one answer per story, topics as equal as the stories allow."""
    rng = random.Random(seed)
    kept = [c for c in clue_set["clues"] if not c["problems"]]
    topics = {a["answer"]: a["topic"] for a in clue_set["answers"]}
    for _ in range(300):  # not every eight words can be fitted together
        chosen = choose_words(kept, topics, rng)
        try:
            grid = build_grids(sorted(chosen), rng.random(), max_grids=1, time_limit=0.3)[0]
        except GridError:
            continue
        clues = {}
        for answer, clue in chosen.items():
            article = clue_set["articles"][clue["article_id"]]
            clues[answer] = {"clue": clue["clue"], "topic": topics[answer], "source": {
                "title": article["title"], "url": article["url"],
                "published_date": clue_set["news_date"]}}
        return make_puzzle(f"TEST-DATA-{clue_set['news_date']}", clue_set["news_date"], grid, clues)
    raise GridError("no eight of these words fit together")


def choose_words(kept, topics, rng):
    """Take one random clue from each topic in turn, never two from the same story."""
    left = rng.sample(kept, len(kept))
    chosen, stories = {}, set()
    order = rng.sample(list(config.NEWS_CATEGORIES), len(config.NEWS_CATEGORIES))
    while len(chosen) < config.WORD_COUNT:
        before = len(chosen)
        for topic in order:
            clue = next((c for c in left if topics[c["answer"]] == topic
                         and c["story_id"] not in stories), None)
            if clue and len(chosen) < config.WORD_COUNT:
                chosen[clue["answer"]] = clue
                stories.add(clue["story_id"])
        if len(chosen) == before:
            raise GridError("too few stories for a puzzle")
    return chosen


def print_puzzle(puzzle, clue_set):
    types = {c["clue"]: c["type"] for c in clue_set["clues"]}
    print("\n".join("  " + " ".join(row) for row in puzzle["grid"]) + "\n")
    for w in puzzle["words"]:
        print(f"  {w['id']:>3}  {w['answer']:<9}  {w['topic']:<15}  {types[w['clue']]:<8}  {w['clue']}")
    print(f"  Topics: {dict(Counter(w['topic'] for w in puzzle['words']))}")


def print_game(record):
    by_topic = ", ".join(f"{t} {n} of {total}" for t, (n, total) in record["solved_by_topic"].items())
    print(f"\n{record['game']}: solved {record['words_solved']} of 8 ({by_topic}); "
          f"{record['stop_reason']}; ${record['cost_usd']:.4f}, {record['seconds']} s")


def print_moves(record):
    for a in record["attempts"]:
        print(f"  {a['word']:>3}  saw {a['letters_before']:<9}  {a['guess'] or '(blank)':<9}  "
              f"{'correct' if a['correct'] else 'miss':<7}  {a['reason']}")
        if [normalise(x) for x in a["answers"]] != [a["guess"]]:
            print(f"       listed: {', '.join(a['answers']) or 'nothing'}")
    skipped = [w for w, status in record["status"].items() if status == "not attempted"]
    print(f"  not attempted: {', '.join(skipped) or 'none'}")


def named_but_missed(records, puzzle):
    """Misses where the player's own reason or list held the right answer."""
    answers = {w["id"]: w["answer"] for w in puzzle["words"]}
    misses = [(r["game"], answers[a["word"]], a) for r in records for a in r["attempts"]
              if not a["correct"]]
    in_reason = [m for m in misses if m[1] in m[2]["reason"].upper()]
    in_list = [m for m in misses if m[1] in map(normalise, m[2]["answers"])]
    return misses, in_reason, in_list


def load_test_puzzle(clue_set, data_dir=DATA):
    """The date's one test puzzle. It is built once, so it is never swapped for a better one."""
    path = data_dir / clue_set["news_date"] / "test-puzzle.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    puzzle = build_test_puzzle(clue_set)
    path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False), encoding="utf-8")
    return puzzle


def run_trial(claude, puzzle, articles):
    """Three games per persona, then one with no news. Returns (records, official plays)."""
    records, plays = [], []
    for persona in config.MISS_LIMITS:
        for number in range(1, GAMES + 1):
            record, play = play_ai_game(claude, puzzle, persona, articles, f"{persona}, game {number}")
            print_game(record)
            records.append(record)
            if number == 1:
                print_moves(record)
                plays.append(play)
    record, _ = play_ai_game(claude, puzzle, NO_NEWS_PERSONA, [], f"{NO_NEWS_PERSONA}, no news")
    print_game(record)
    print_moves(record)
    return [*records, record], plays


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
        puzzle = load_test_puzzle(clue_set)
        print(f"TEST DATA from {args.date}. Not an official puzzle.\n")
        print_puzzle(puzzle, clue_set)
        if not args.run:
            print(f"\nProject total so far: ${project_total():.4f}. A run stops at "
                  f"${config.PLAYER_TRIAL_LIMIT:.2f}. Add --run to start.")
            return
        print("\nLIVE: real AI games")
        claude = Claude(args.date, limit=config.PLAYER_TRIAL_LIMIT)
        records, plays = run_trial(claude, puzzle, day["articles"])
        folder = PROJECT / "outputs" / "test_data"
        number = next(n for n in range(1, 100)  # an earlier trial is never overwritten
                      if not (folder / f"TEST-DATA-{args.date}-trial-{n}.json").exists())
        name = f"TEST-DATA-{args.date}-trial-{number}"
        save_run(folder / f"{name}.json", {
            "label": "TEST DATA: a trial of the player, not an official result",
            "news_date": day["news_date"], "corpus_id": day["corpus_id"],
            "player_model": config.PLAYER_MODEL, "clue_set": clue_set, "puzzle": puzzle,
            "games": records, "cost_usd": round(claude.spent, 6),
            "seconds": round(sum(r["seconds"] for r in records), 1)}, day["articles"])
        save_puzzle(puzzle, plays, folder / f"{name}-puzzle.json")
        misses, in_reason, in_list = named_but_missed(records, puzzle)
        print(f"\nMisses: {len(misses)}. Right answer in the reason: {len(in_reason)}. "
              f"Right answer in the list, but not first to fit: {len(in_list)}.")
        for game, answer, a in in_reason + in_list:
            print(f"  {game}: {answer}, saw {a['letters_before']}, listed {a['answers']}: {a['reason']}")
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
