"""Tests the learning loop for free, with fake players whose hidden behaviour we know.

Run with:  python -m crossword.fake_learning --seeds 100

Each seed is a separate five-round training run on made-up days, using the real loop. The
trained creator is then compared with the starting one on fresh made-up days.
"""
import argparse
import random
import statistics
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from crossword import config, learn, predict
from crossword.choose_grid import START_PLAYBOOK, choose_puzzle
from crossword.demo_data import TEST_CLUES
from crossword.referee import UNKNOWN, Referee, play_game
from crossword.train import run_rounds

# What is really true of the fake players, as differences from the starting weights.
WORLDS = {
    "one persona is stronger": {"current_affairs_fan": 1.5},
    "one persona is weaker": {"entertainment_fan": -1.5},
    "detail clues are much harder": {"detail_clue": -2.0},
    "stronger persona, and clues vary at random": {"current_affairs_fan": 1.5, "noise": 1.0},
    "starting weights are already right": {},
}
SMALL_SEARCH = {"GRIDS_TO_BUILD": 12, "CLUE_CHOICES": 6, "QUICK_GAMES": 15, "SHORTLIST": 10,
                "CAREFUL_GAMES": 80, "REPORT_GAMES": 100, "COMPARE_WITH_START": False}
# Playbook changes are off in official training. This test turns them on to compare them with
# learning the weights only.

TEST_DAYS, TEST_GAMES = 2, 60


class FakeWorld:
    """Made-up days and fake players. It has the same methods as train.RealWorld."""

    def __init__(self, differences, seed):
        differences = dict(differences)
        self.noise = differences.pop("noise", 0.0)
        self.hidden = {**predict.START_WEIGHTS}
        for name, extra in differences.items():
            self.hidden[name] += extra
        self.seed, self.rng = seed, random.Random(seed)

    def start_round(self, number, news_date):
        self.rng = random.Random(f"{self.seed}-{number}")  # the same again if a round is resumed
        self.set_day(fake_clue_set(str(news_date), self.rng))
        return self.clue_set, []

    def set_day(self, clue_set):
        self.clue_set = clue_set
        # Some clues are harder or easier than their inputs suggest, for every persona alike.
        self.extra = {a["answer"]: self.rng.gauss(0, self.noise) for a in clue_set["answers"]}

    def play(self, puzzle, predictions, persona):
        referee = Referee(puzzle, persona, config.MISS_LIMITS[persona])
        play_game(referee, FakeSolver(self, predictions, persona))
        return referee.play_record(), referee.official_play()

    def choose(self, menu, summary):
        return learn.biggest_gap(menu, summary)

    def usage(self):
        return {"calls": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0, "cost_usd": 0.0}


class FakeSolver:
    """Solves each clue with the hidden chance. It is handed the answers, unlike the real player."""

    def __init__(self, world, predictions, persona):
        self.clues = {c["word"]: c for c in predictions["clues"]}
        self.persona, self.world = persona, world
        self.luck = {word: world.rng.random() for word in self.clues}

    def chance(self, word, letters):
        clue = self.clues[word]
        shown = sum(letter != UNKNOWN for letter in letters)
        inputs = {**clue["personas"][self.persona]["inputs"], "letters_shown": shown / len(letters),
                  "extra": self.world.extra[clue["answer"]]}
        return predict.squash({**self.world.hidden, "extra": 1.0}, inputs)

    def choose_move(self, view):
        chances = {c["id"]: self.chance(c["id"], c["letters"]) for c in view["clues"] if c["can_play"]}
        word = max(chances, key=chances.get)
        return word, self.clues[word]["answer"] if chances[word] > self.luck[word] else ""


def fake_clue_set(news_date, rng):
    """A made-up day shaped like the real 20 December: 24 answers, mostly with two clues."""
    words = rng.sample(list(TEST_CLUES), 24)
    answers, clues = [], []
    for n, word in enumerate(words):
        topic = list(config.NEWS_CATEGORIES)[n % 3]
        in_headline, known = rng.random() < 0.5, rng.random() < 0.55
        story = 100 * (n % 3) + n // 3 // (2 if n % 2 else 1)  # some stories have two answers
        answers.append({"answer": word, "topic": topic, "story_id": story, "in_headline": in_headline})
        for kind in ("familiar", "detail"):
            if kind == "detail" and rng.random() < 0.4:
                continue  # dropped, as on the real day
            ranks = {"no_news": 1 if known and kind == "familiar" else None,
                     "headlines": 1 if rng.random() < (0.9 if in_headline or known else 0.3) else None,
                     "article": 1}
            clues.append({"answer": word, "type": kind, "article_id": "A1", "story_id": story,
                          "clue": f"Made-up {kind} hint {n}", "ranks": ranks, "problems": {}})
    return {"news_date": news_date, "corpus_id": "fake", "answers": answers, "clues": clues,
            "articles": {"A1": {"title": "Made up", "url": "https://example.com/fake"}}}


def one_run(job):
    """Train on five fake days, then test the start and the trained creator on fresh days."""
    differences, seed = job
    for name, value in {**SMALL_SEARCH, "PLAYBOOK_CHANGES": True}.items():
        setattr(config, name, value)
    world = FakeWorld(differences, seed)
    dates = [date(2000, 1, 1) + timedelta(days=n) for n in range(5)]
    with tempfile.TemporaryDirectory() as folder:
        rounds = run_rounds("fake", dates, Path(folder), world, say=lambda *_: None)
    trained = rounds[-1]["playbook_after"]

    versions = {"start": START_PLAYBOOK, "trained": trained,
                "weights_only": {**START_PLAYBOOK, "weights": trained["weights"]}}
    tries, hits = [], {version: [] for version in versions}
    for day in range(TEST_DAYS):
        world.set_day(fake_clue_set("2000-02-01", world.rng))
        for version, playbook in versions.items():
            puzzle, predictions = choose_puzzle(world.clue_set, playbook, seed + day, "fake")
            for _ in range(TEST_GAMES):
                games = [world.play(puzzle, predictions, persona)[0] for persona in config.MISS_LIMITS]
                tries += learn.tries_of(predictions, games)
                hits[version] += [config.TARGET_SOLVED[0] <= g["words_solved"] <= config.TARGET_SOLVED[1]
                                  for g in games]
    return {
        "error_start": learn.error(tries, START_PLAYBOOK["weights"]),
        "error_trained": learn.error(tries, trained["weights"]),
        "error_perfect": learn.error(tries, world.hidden),
        "hits_start": statistics.mean(hits["start"]),
        "hits_trained": statistics.mean(hits["trained"]),
        "hits_weights_only": statistics.mean(hits["weights_only"]),
        "changes": sum(r["learned"]["change"] is not None for r in rounds),
        "as_expected": sum((r["learned"]["previous_change"] or {}).get("result") == "went as expected" for r in rounds),
        "judged": sum(r["learned"]["previous_change"] is not None for r in rounds),
        "learned": {name: trained["weights"][name] - predict.START_WEIGHTS[name] for name in differences
                    if name != "noise"},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=100)
    seeds = parser.parse_args().seeds
    print(f"FAKE PLAYERS: {seeds} separate five-round runs for each hidden behaviour.\n")
    print("| Hidden behaviour | Error fell in | Error: start | trained | perfect "
          "| On 5-6: start | trained | trained, no playbook changes | Changes per run "
          "| Judged \"went as expected\" | Learned (true) |")
    print("|---" * 11 + "|")
    gains = []
    with ProcessPoolExecutor() as pool:
        for name, differences in WORLDS.items():
            runs = list(pool.map(one_run, [(differences, seed) for seed in range(seeds)]))
            gains += [r["hits_trained"] - r["hits_weights_only"] for r in runs]
            fell = sum(r["error_trained"] < r["error_start"] for r in runs)
            mean = {k: statistics.mean(r[k] for r in runs) for k in runs[0] if k != "learned"}
            learned = ", ".join(
                f"{key} {statistics.mean(r['learned'][key] for r in runs):+.2f} ({true:+.1f})"
                for key, true in differences.items() if key != "noise") or "-"
            print(f"| {name} | {fell} of {seeds} | {mean['error_start']:.4f} | {mean['error_trained']:.4f} "
                  f"| {mean['error_perfect']:.4f} | {mean['hits_start']:.0%} | {mean['hits_trained']:.0%} "
                  f"| {mean['hits_weights_only']:.0%} | {mean['changes']:.1f} "
                  f"| {mean['as_expected'] / max(mean['judged'], 0.01):.0%} | {learned} |", flush=True)
    spread = statistics.stdev(gains) / len(gains) ** 0.5
    print(f"\nOverall, playbook changes moved the share on 5-6 by {100 * statistics.mean(gains):+.1f} points "
          f"compared with weights only (standard error {100 * spread:.1f}).")


if __name__ == "__main__":
    main()
