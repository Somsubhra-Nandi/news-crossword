"""Compares the untrained and the trained creator on the final dates.

Plan and cost, free:    python -m crossword.evaluation.run 2026-12-28 2026-12-29
Really run them:        python -m crossword.evaluation.run 2026-12-28 2026-12-29 --run --max-dollars 1.20
Make the shuffles:      python -m crossword.evaluation.run --shuffle
Practise, free:         python -m crossword.evaluation.run --practice
If a run stops, the same command carries on. No game is ever played again.
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial

from crossword import config, learn, train
from crossword.ai import AiError, BudgetError, Claude, project_total, spent_under, usage_of
from crossword.choose_grid import START_PLAYBOOK, choose_puzzle
from crossword.clues import load_clue_set
from crossword.evaluation import key_check, measures  # key_check: one exception to the key check
from crossword.evaluation.measures import VERSIONS
from crossword.evaluation.report import report_text
from crossword.fake_learning import FakeWorld
from crossword.grid import GridError
from crossword.news import DATA, PROJECT, NewsError, load_day
from crossword.player import play_ai_game
from crossword.puzzle_writer import save_puzzle
from crossword.referee import PlayerError
from crossword.saved_run import PrivateDataError, save_run
from crossword.train import TrainingError, check_officially

FINAL_DATES = ["2026-12-28", "2026-12-29", "2026-12-31"]  # in the order of final-1, 2 and 3
# 31 December may be fetched from 18:00 IST the next day, like 2 January, the date it replaced. Set here
# and not in config.py, which is part of the frozen code. See "The third date changed" in docs/design.md.
config.EARLY_FETCH_DATES.add(date(2026, 12, 31))
GAMES = 5  # per persona and puzzle; game 1 of the "after" puzzle is official
GAMES_LIMIT = 0.20  # dollars for one date's games; its clue set has config.RUN_LIMIT
OUTPUTS = PROJECT / "outputs"


class FinalWorld:
    """Real news and the real AI, on a final date. All final dates together stay under max_dollars."""

    def __init__(self, max_dollars):
        self.max_dollars = max_dollars

    def claude_for(self, news_date, tag, limit):
        """limit is for everything under this tag, so a resumed run counts what it already spent."""
        left = self.max_dollars - spent_under("final ") + usage_of(tag)["cost_usd"]
        if left <= 0:
            raise BudgetError(f"the final dates have used the ${self.max_dollars:.2f} allowed")
        return Claude(news_date, tag=tag, limit=min(limit, left))

    def start(self, news_date):
        self.tags = [f"final {news_date}, clues", f"final {news_date}, games"]
        self.day = load_day(news_date, final_evaluation=True)
        print(f"  Latest article available: {self.day['latest_article_ist'][:16].replace('T', ' ')} IST")
        clue_set = load_clue_set(self.day, self.claude_for(news_date, self.tags[0], config.RUN_LIMIT))
        self.claude = self.claude_for(news_date, self.tags[1], GAMES_LIMIT)
        return clue_set, self.day["articles"]

    def play(self, puzzle, predictions, persona, game):
        return play_ai_game(self.claude, puzzle, persona, self.day["articles"], game)

    def usage(self):
        used = [usage_of(tag) for tag in self.tags]
        return {key: round(sum(u[key] for u in used), 6) for key in used[0]}


class PracticeWorld:
    """The saved rehearsal clue sets, with fake players. Free, and never a real result."""

    def start(self, news_date):
        number = config.REHEARSAL_DATES.index(str(news_date)) + 1
        clue_set = _read(OUTPUTS / "rehearsal" / f"round-{number}.json")["clue_set"]
        self.fake = FakeWorld({"current_affairs_fan": 1.0}, seed=number)
        self.fake.set_day(clue_set)
        return clue_set, []

    def play(self, puzzle, predictions, persona, game):
        return self.fake.play(puzzle, predictions, persona)

    def usage(self):
        return self.fake.usage()


# ----- One date -----

def run_date(number, news_date, folder, puzzles_folder, creators, world, say=print):
    """Both creators choose, then every game is played.

    The date's file is saved after every game, so a finished game or date is only read again.
    """
    path = folder / f"{news_date}.json"
    if finished(path):
        say(f"{news_date} is already finished.")
        return _read(path)
    say(f"\n{news_date}")
    clue_set, articles = world.start(news_date)

    chosen_file = folder / f"{news_date}-puzzles.json"
    if not chosen_file.exists():  # chosen once, and saved before anyone plays
        seed = int(f"{news_date:%Y%m%d}")
        puzzles, predictions = {}, {}
        for version in VERSIONS:
            puzzle_id = f"final-{number}-{news_date}" + ("-before" if version == "before" else "")
            puzzles[version], predictions[version] = choose_puzzle(clue_set, creators[version], seed, puzzle_id)
        same = all(puzzles["before"][part] == puzzles["after"][part] for part in ("grid", "words"))
        save_run(chosen_file, {"label": f"{news_date}: saved before play", "same_puzzle": same,
                               "puzzles": puzzles, "predictions": predictions}, articles)
    chosen = _read(chosen_file)
    if any(chosen["predictions"][v]["playbook"] != creators[v] for v in VERSIONS):
        raise TrainingError(f"the puzzles for {news_date} were chosen by different creators")
    if chosen["same_puzzle"]:
        say("  Both creators chose the same puzzle, so it is played once for both.")

    day = _read(path) if path.exists() else {
        **chosen, "label": f"{news_date}: before/after test", "news_date": str(news_date),
        "corpus_id": clue_set["corpus_id"], "clue_set": clue_set, "finished": False,
        "games": [], "official_plays": []}
    played = {(g["puzzle"], g["number"], g["persona"]) for g in day["games"]}
    for game_number in range(1, GAMES + 1):
        for persona in config.MISS_LIMITS:
            for version in ("after",) if chosen["same_puzzle"] else ("after", "before"):
                if (version, game_number, persona) in played:
                    continue
                name = f"final {news_date}, {version}, game {game_number}"
                record, play = world.play(chosen["puzzles"][version], chosen["predictions"][version],
                                          persona, name)
                day["games"].append({"puzzle": version, "number": game_number, **record})
                if version == "after" and game_number == 1:
                    day["official_plays"].append(play)
                save_run(path, day, articles)
        if game_number == 1:  # the submission is complete before any repeat is played
            final_file = puzzles_folder / f"final-{number}.json"
            save_puzzle(chosen["puzzles"]["after"], day["official_plays"], final_file)
            check_officially(final_file)
        say(f"  Game {game_number} of {GAMES} played by all three personas.")
    save_run(path, {**day, "finished": True, "usage": world.usage()}, articles)
    return _read(path)


def finished(path):
    return path.exists() and _read(path)["finished"]


def write_report(folder, dates, creators, shuffles, practice=False):
    """Measure every finished date again from its saved file. Free, and can be repeated."""
    days = [_read(folder / f"{d}.json") for d in dates if finished(folder / f"{d}.json")]
    results = measures.measure(days, {v: creators[v]["weights"] for v in VERSIONS}, shuffles)
    save_run(folder / "results.json", results, [])
    (folder / "report.md").write_text(report_text(days, results, len(dates), practice), encoding="utf-8")
    return results


# ----- What must be ready first -----

def frozen_creators(outputs=OUTPUTS):
    """Both creators, if neither they nor the player changed since they were frozen."""
    creators, now = {}, train.code_fingerprint()
    for version in VERSIONS:
        path = outputs / "creators" / f"{version}.json"
        if not path.exists():
            raise TrainingError(f"the \"{version}\" creator is not frozen yet")
        saved = _read(path)
        if saved["code"] != now:
            raise TrainingError(f"the code changed after the \"{version}\" creator was frozen")
        creators[version] = saved["playbook"]
    if creators["before"] != START_PLAYBOOK:
        raise TrainingError("the \"before\" creator is not the starting one")
    return creators


def training_tries(outputs=OUTPUTS):
    """The tries of each official round."""
    rounds = [_read(outputs / "training" / f"round-{n}.json") for n in range(1, len(config.TRAINING_DATES) + 1)]
    return [learn.tries_of(r["predictions"], r["games"]) for r in rounds]


def make_shuffles(creators, path):
    """Train on every shuffle once and save the weights, before any final date is seen."""
    rounds = training_tries()
    if not measures.same_weights(measures.retrain(rounds), creators["after"]["weights"]):
        raise TrainingError("retraining on the real results did not give the frozen weights")
    with ProcessPoolExecutor() as pool:
        weights = list(pool.map(partial(measures.shuffled_weights, rounds=rounds), range(measures.SHUFFLES)))
    save_run(path, {"label": "trained on shuffled results, for the fake feedback test",
                    "seeds": f"0 to {measures.SHUFFLES - 1}", "weights": weights}, [])


def saved_shuffles(path):
    if not path.exists():
        raise TrainingError("make the shuffled trainings first, with --shuffle")
    weights = _read(path)["weights"]
    if len(weights) != measures.SHUFFLES:
        raise TrainingError("the shuffled trainings are not complete")
    return weights


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


# ----- Command -----

def show_plan(dates, folder):
    """What a run would do and cost. It opens no news."""
    clue_sets = games = 0
    for d in dates:
        if finished(folder / f"{d}.json"):
            print(f"{d}: finished.")
            continue
        has_clues = (DATA / str(d) / "clues.json").exists()
        clue_sets, games = clue_sets + (not has_clues), games + 2 * GAMES * len(config.MISS_LIMITS)
        print(f"{d}: {'reuse the saved' if has_clues else 'fetch the news and make one'} clue set, both "
              f"creators choose from it, then {2 * GAMES * len(config.MISS_LIMITS)} games.")
    cost = clue_sets * config.CLUE_SET_COST + games * config.GAME_COST
    print(f"About ${cost:.2f}. A date stops at ${config.RUN_LIMIT:.2f} for clues and ${GAMES_LIMIT:.2f} for "
          f"games.\nProject total: ${project_total():.4f} of ${config.PROJECT_LIMIT:.2f}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dates", nargs="*", help=" ".join(FINAL_DATES))
    parser.add_argument("--run", action="store_true", help="fetch these dates and call Claude (costs money)")
    parser.add_argument("--max-dollars", type=float, help="needed with --run: the most all final dates may cost")
    parser.add_argument("--shuffle", action="store_true", help="make the shuffled trainings (free)")
    parser.add_argument("--practice", action="store_true", help="rehearsal clue sets and fake players (free)")
    args = parser.parse_args()
    if set(args.dates) - set(FINAL_DATES):
        parser.error(f"the final dates are {', '.join(FINAL_DATES)}")
    if args.run and args.max_dollars is None:
        parser.error("--run needs --max-dollars")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    folder = OUTPUTS / "evaluation"
    shuffle_file = folder / "shuffled-weights.json"
    try:
        creators = frozen_creators()
        if args.shuffle:
            make_shuffles(creators, shuffle_file)
            print(f"Saved {measures.SHUFFLES} trainings on shuffled results. Nothing was spent.")
        elif args.practice:
            print("PRACTICE: fake players on the rehearsal clue sets. Nothing is spent.")
            folder = DATA / "practice-evaluation"  # not committed, so it cannot pass for a result
            for n, d in enumerate(config.REHEARSAL_DATES, start=1):
                run_date(n, date.fromisoformat(d), folder, folder, creators, PracticeWorld())
            write_report(folder, config.REHEARSAL_DATES, creators, saved_shuffles(shuffle_file), practice=True)
            print("\nReport: data/practice-evaluation/report.md")
        else:
            dates = [date.fromisoformat(d) for d in args.dates]
            show_plan(dates, folder)
            if not args.run or not dates:
                print("Nothing was fetched or spent. Add --run to start.")
                return
            shuffles = saved_shuffles(shuffle_file)  # must exist before any final news is opened
            print("LIVE: real AI games on final dates")
            for d in dates:
                run_date(FINAL_DATES.index(str(d)) + 1, d, folder, OUTPUTS / "final", creators, FinalWorld(args.max_dollars))
                write_report(folder, FINAL_DATES, creators, shuffles)
            print(f"\nReport: outputs/evaluation/report.md\nProject total: ${project_total():.4f}.")
    except (AiError, GridError, NewsError, PlayerError, PrivateDataError, TrainingError) as problem:
        sys.exit(f"Stopped: {problem}\nRun the same command to carry on. Project total: ${project_total():.4f}.")


if __name__ == "__main__":
    main()
