"""Runs all learning rounds in order. If it stops, the same command carries on.

Status and cost, free:  python -m crossword.train rehearsal
Really run it:          python -m crossword.train rehearsal --run
The official rounds:    python -m crossword.train official --run
Start over:             python -m crossword.train official --restart "why"
"""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from crossword import config, learn
from crossword.ai import AiError, Claude, project_total, spent_under, usage_of
from crossword.choose_grid import START_PLAYBOOK, choose_puzzle, compare_with_start
from crossword.clues import load_clue_set
from crossword.grid import GridError
from crossword.news import DATA, PROJECT, NewsError, load_day
from crossword.player import play_ai_game
from crossword.puzzle_writer import save_puzzle
from crossword.referee import PlayerError
from crossword.saved_run import save_run

DATES = {"rehearsal": config.REHEARSAL_DATES, "official": config.TRAINING_DATES}


class TrainingError(Exception):
    """The run cannot start or continue."""


class RealWorld:
    """Real news and the real AI. Fake players use a stand-in with the same four methods."""

    def __init__(self, run_name):
        self.run_name = run_name

    def start_round(self, number, news_date):
        self.tag = f"{self.run_name}, round {number}"
        # An official run, with any restarts, may not pass its own limit.
        earlier = spent_under("official") - usage_of(self.tag)["cost_usd"]
        left = config.OFFICIAL_LIMIT - earlier if self.run_name.startswith("official") else config.RUN_LIMIT
        self.claude = Claude(news_date, tag=self.tag, limit=min(config.RUN_LIMIT, left))
        self.day = load_day(news_date)
        return load_clue_set(self.day, self.claude), self.day["articles"]

    def play(self, puzzle, predictions, persona):
        return play_ai_game(self.claude, puzzle, persona, self.day["articles"], self.tag)

    def choose(self, menu, summary):
        return learn.ask_claude(self.claude, menu, summary)

    def usage(self):
        return usage_of(self.tag)


def run_rounds(name, dates, folder, world, say=print):
    """Run every unfinished round. A finished round is only read, never played or changed.

    round-N.json is written last, so its existence means that round is finished. If a round was
    cut short, its saved predictions and AI replies are used again.
    """
    playbook, past_tries, finished = START_PLAYBOOK, [], []
    for number, news_date in enumerate(dates, start=1):
        path = folder / f"round-{number}.json"
        if path.exists():
            done = json.loads(path.read_text(encoding="utf-8"))
            if done["news_date"] != str(news_date) or done["playbook_before"] != playbook:
                raise TrainingError(f"round {number} does not follow from the rounds before it")
            say(f"Round {number} ({news_date}) is already finished.")
        else:
            say(f"\nRound {number} ({news_date})")
            done = _run_round(name, number, news_date, folder, world, playbook, past_tries, say)
        playbook = done["playbook_after"]
        past_tries = past_tries + learn.tries_of(done["predictions"], done["games"])
        finished.append(done)
        (folder / "log.md").write_text(log_text(name, finished, folder), encoding="utf-8")
    return finished


def _run_round(name, number, news_date, folder, world, playbook, past_tries, say):
    clue_set, articles = world.start_round(number, news_date)
    label = f"{name} round {number}"
    saved = folder / f"round-{number}-predictions.json"
    if not saved.exists():  # chosen once, and saved before anyone plays
        puzzle_id = f"{name}-{number}-{news_date}"
        seed = int(f"{news_date:%Y%m%d}")
        puzzle, predictions = choose_puzzle(clue_set, playbook, seed, puzzle_id)
        if number > 1 and config.COMPARE_WITH_START:
            predictions["compared_with_start"] = compare_with_start(clue_set, playbook, seed, predictions)
        save_run(saved, {"label": f"{label}: saved before play", "puzzle": puzzle,
                         "predictions": predictions}, articles)
    before_play = json.loads(saved.read_text(encoding="utf-8"))
    puzzle, predictions = before_play["puzzle"], before_play["predictions"]
    if predictions["playbook"] != playbook:
        raise TrainingError(f"round {number} was planned with a different playbook")
    say(f"  Predicted chance of all three on 5-6: {predictions['chance_all_on_target']:.0%}")

    games, plays = [], []
    for persona in config.MISS_LIMITS:
        record, play = world.play(puzzle, predictions, persona)
        games.append(record)
        plays.append(play)
        say(f"  {persona}: {record['words_solved']} of 8")
    puzzle_file = folder / f"puzzle-{number}.json"
    save_puzzle(puzzle, plays, puzzle_file)
    check_officially(puzzle_file)

    next_playbook, learned, _ = learn.learn(playbook, predictions, games, past_tries, world.choose)
    done = {
        "label": label, "round": number, "news_date": str(news_date),
        "corpus_id": clue_set["corpus_id"], "clue_set": clue_set, "puzzle": puzzle,
        "predictions": predictions, "games": games, "playbook_before": playbook,
        "learned": learned, "playbook_after": next_playbook, "usage": world.usage(),
    }
    save_run(folder / f"playbook-after-round-{number}.json", next_playbook, articles)
    save_run(folder / f"round-{number}.json", done, articles)
    say(f"  Learned: {_change_made(learned)}")
    # Read it back, so a resumed run and an uninterrupted one continue from the same numbers.
    return json.loads((folder / f"round-{number}.json").read_text(encoding="utf-8"))


def check_officially(path):
    result = subprocess.run([sys.executable, str(PROJECT / "starter" / "check_puzzle.py"), path.name],
                            cwd=path.parent, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise TrainingError(f"the official checker refused a puzzle: {result.stdout.strip()}")


# ----- The log for people -----

def log_text(name, rounds, folder):
    """The whole learning log. It is rebuilt from the round files, never edited."""
    lines = [f"# Learning log: {name}", "",
             "Written automatically. The aim is 5 or 6 solved words out of 8 for every persona.", ""]
    for old in sorted(folder.parent.glob(f"{folder.name}-discarded-*")):
        reason = json.loads((old / "restart.json").read_text(encoding="utf-8"))["reason"]
        lines += [f"**Restarted from round 1.** An earlier run was discarded: {reason}", ""]
    lines += ["| Round | News date | " + " | ".join(config.MISS_LIMITS)
              + " | Prediction error | What the creator changed |", "|---" * (4 + len(config.MISS_LIMITS)) + "|"]
    for r in rounds:
        learned = r["learned"]
        lines.append(f"| {r['round']} | {r['news_date']} | "
                     + " | ".join(str(learned["scores"][p]) for p in config.MISS_LIMITS)
                     + f" | {learned['prediction_error']:.3f} | {_change_made(learned)} |")
    lines += ["", "Prediction error is the Brier score: 0 is perfect, and always saying 50% gives 0.25. "
              "Each round's error was measured with predictions saved before it was played.", ""]
    for r in rounds:
        lines += _round_text(r)
    return "\n".join(lines) + "\n"


def _change_made(learned):
    moves = _biggest_moves(learned)
    made = [f"{len(moves)} prediction weights, most of all \"{moves[0][0].replace('_', ' ')}\""] if moves else []
    check = learned["previous_change"]
    if learned["change"]:
        made.append(learned["change"]["what"])
    elif check and check["result"] == "undone":
        made.append(f"undid: {check['what']}")
    return "; ".join(made) or "nothing"


def _biggest_moves(learned):
    return sorted(learned["weight_changes"].items(), key=lambda m: -abs(m[1][1] - m[1][0]))


def _round_text(r):
    learned, predictions = r["learned"], r["predictions"]
    lines = [f"## Round {r['round']}: {r['news_date']}", "", "**How learning changed this puzzle**", "",
             *_learning_effect(predictions), "", "**Scores**", ""]
    for game in r["games"]:
        p = predictions["personas"][game["persona"]]
        untried = [w for w, status in game["status"].items() if status == "not attempted"]
        gave_up = "gave up" if game["stop_reason"] == "miss limit reached" else "did not give up"
        lines.append(f"- {game['persona']}: {game['words_solved']} of 8 (expected "
                     f"{p['average_solved']}, {p['chance_on_target']:.0%} chance of 5-6), {gave_up}"
                     + (f", never tried {', '.join(untried)}" if untried else ""))
    low, high = config.TARGET_SOLVED
    hits = sum(low <= g["words_solved"] <= high for g in r["games"])
    away = sum(max(low - g["words_solved"], g["words_solved"] - high, 0) for g in r["games"]) / 3
    lines += [f"- On target: {hits} of 3. Average distance from 5-6: {away:.1f} words.",
              f"- Before play, the chance of all three on target was {predictions['chance_all_on_target']:.0%}.",
              "", "**What surprised the creator**", ""]
    lines += [f"- {s['persona']} {'solved' if s['solved'] else 'missed'} {s['answer']}, "
              f"which had a {s['chance']:.0%} chance." for s in learned["surprises"]] or ["- Nothing."]

    lines += ["", "**What it learned about difficulty**", ""]
    moves = _biggest_moves(learned)
    lines += [f"- {name.replace('_', ' ')}: {old:+.2f} to {new:+.2f}" for name, (old, new) in moves[:5]]
    if len(moves) > 5:
        lines.append(f"- {len(moves) - 5} smaller weight changes are in the round file.")

    lines += ["", "**The previous change**", ""]
    check = learned["previous_change"]
    if check:
        lines.append(f"- {_capital(check['what'])}: **{check['result']}**. The share of tried clues solved "
                     f"by {check['metric']} went from {check['before']}% to {check['after']}% "
                     f"({check['tried']} clues tried); it was expected to go {check['direction']}.")
        if check["result"] == "went as expected":
            lines.append("- This can happen by chance: an unusual round is often followed by a normal one.")
    else:
        lines.append("- There was none to check.")
    for setting, p in predictions["preferences"].items():
        if (p["got"] - p["without_it"]) * p["asked"] <= 0:
            lines.append(f"- The setting for {learn.SETTINGS[setting][0]} could not be met with this "
                         "day's stories.")

    lines += ["", "**What it changes next, and why**", ""]
    change = learned["change"]
    if moves:
        lines.append(f"- It changed {len(moves)} of its {len(r['playbook_after']['weights'])} prediction weights, "
                     "listed above. The next puzzle is chosen with the new weights.")
    if change:
        lines += [f"- Change: {change['what']}.", f"- Evidence so far: {change['evidence']}.",
                  f"- Reason: {change['why']}",
                  f"- It expects the share of tried clues solved by {change['metric']} to go "
                  f"{change['direction']} from {change['before']}%."]
    else:
        lines.append(f"- {learned['note']}")

    lines += ["", "**Every clue: chance before play, then the result**", "",
              "| Answer | Type | " + " | ".join(config.MISS_LIMITS) + " |",
              "|---" * (2 + len(config.MISS_LIMITS)) + "|"]
    status = {g["persona"]: g["status"] for g in r["games"]}
    for clue in predictions["clues"]:
        lines.append(f"| {clue['answer']} | {clue['type']} | " + " | ".join(
            f"{clue['personas'][p]['chance_solved_by_the_end']:.0%}, {status[p][clue['word']]}"
            for p in config.MISS_LIMITS) + " |")
    search, usage = predictions["search"], r["usage"]
    lines += ["", f"Run details: seed {predictions['seed']}, corpus {r['corpus_id']}, playbook version "
              f"{r['playbook_before']['version']}, {search['grids']} grids and {search['options']} options "
              f"in {search['seconds']} s, {usage['calls']} AI calls, {usage['input_tokens']} tokens in, "
              f"{usage['output_tokens']} out, {usage['seconds']} s, ${usage['cost_usd']:.4f}.", ""]
    return lines


def _learning_effect(predictions):
    """In plain words: what the creator now expects, and what it chose differently because of it."""
    compared = predictions.get("compared_with_start")
    if not compared:
        return ["- Nothing has been learned yet, so this is the untrained creator's choice."]
    lines = []
    for persona, (before, now) in compared["expected_solved"].items():
        if abs(now - before) >= 0.2:
            lines.append(f"- It now expects the {persona.replace('_', ' ')} to solve "
                         f"{'more' if now > before else 'fewer'}: {now:.1f} words instead of {before:.1f} "
                         "on the puzzle it would have chosen without learning.")
    if not lines:
        lines.append("- Its expectations of the three personas have hardly changed.")
    different = [f"{after} {_one(name) if after == 1 else name} instead of {before}"
                 for name, (before, after) in compared["counts"].items() if after != before]
    if different:
        lines.append(f"- So it chose {', '.join(different)}.")
    elif compared["clues_changed"]:
        lines.append(f"- So it swapped {compared['clues_changed']} of the 8 clues, but kept the same mix.")
    else:
        lines.append("- It still chose the same clues.")
    return lines


def _one(name):
    return name.replace("clues", "clue").replace("answers", "answer")


def _capital(text):
    return text[0].upper() + text[1:]


# ----- Command -----

def code_fingerprint():
    """Changes whenever the project's code, prompts or settings change."""
    files = sorted(Path(__file__).parent.glob("*.py"))
    return hashlib.sha256("".join(f.read_text(encoding="utf-8") for f in files).encode()).hexdigest()[:12]


def open_run(name, folder):
    """Start a run, or check that nothing changed since an official one began."""
    path = folder / "run.json"
    now = code_fingerprint()
    if not path.exists():
        save_run(path, {"run": name, "code": now, "starting_playbook": START_PLAYBOOK}, [])
    elif name == "official" and json.loads(path.read_text(encoding="utf-8"))["code"] != now:
        raise TrainingError('the code changed after official training began. Start over with --restart "why"')


def freeze_creator(name, playbook, outputs):
    """Save a creator for the before/after test. A saved one is never changed."""
    path = outputs / "creators" / f"{name}.json"
    record = {"creator": name, "code": code_fingerprint(), "playbook": playbook}
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != json.loads(json.dumps(record)):
        raise TrainingError(f"a different \"{name}\" creator is already frozen")
    save_run(path, record, [])


def discard_run(folder, reason):
    """Set the current run aside, with the reason, so the next one starts from round 1."""
    if not folder.exists():
        raise TrainingError("there is no run to restart")
    save_run(folder / "restart.json", {"reason": reason}, [])
    number = len(list(folder.parent.glob(f"{folder.name}-discarded-*"))) + 1
    folder.rename(folder.with_name(f"{folder.name}-discarded-{number}"))


def estimated_cost(dates, folder):
    """Dollars still to spend, from what earlier runs really cost."""
    left = [d for n, d in enumerate(dates, start=1) if not (folder / f"round-{n}.json").exists()]
    clue_sets = sum(not (DATA / str(d) / "clues.json").exists() for d in left)
    return clue_sets * config.CLUE_SET_COST + len(left) * 3 * config.GAME_COST, len(left), clue_sets


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", choices=DATES)
    parser.add_argument("--run", action="store_true", help="call Claude (costs money)")
    parser.add_argument("--freeze-before", action="store_true", help="save the untrained creator")
    parser.add_argument("--restart", metavar="REASON", help="discard the current run")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    folder = PROJECT / "outputs" / ("rehearsal" if args.name == "rehearsal" else "training")
    dates = [date.fromisoformat(d) for d in DATES[args.name]]
    try:
        if args.freeze_before:
            freeze_creator("before", START_PLAYBOOK, PROJECT / "outputs")
            print("Saved the untrained creator in outputs/creators/before.json")
            return
        if args.restart:
            discard_run(folder, args.restart)
            print("The old run was set aside. Use --run to begin again from round 1.")
            return
        cost, rounds, clue_sets = estimated_cost(dates, folder)
        print(f"{args.name}: {rounds} of {len(dates)} rounds left, {clue_sets} new clue sets, about "
              f"${cost:.2f}. Project total: ${project_total():.4f} of ${config.PROJECT_LIMIT:.2f}.")
        if not args.run:
            print("Nothing was spent. Add --run to start.")
            return
        print("LIVE: real AI games")
        open_run(args.name, folder)
        restarts = len(list(folder.parent.glob(f"{folder.name}-discarded-*")))
        world = RealWorld(args.name + (f" (restart {restarts})" if restarts else ""))
        rounds = run_rounds(args.name, dates, folder, world)
        if args.name == "official":
            freeze_creator("after", rounds[-1]["playbook_after"], PROJECT / "outputs")
        print(f"\nAll rounds are finished. Log: outputs/{folder.name}/log.md\n"
              f"Project total: ${project_total():.4f} of ${config.PROJECT_LIMIT:.2f}.")
    except (AiError, GridError, NewsError, PlayerError, TrainingError) as problem:
        sys.exit(f"Stopped: {problem}\nRun the same command to carry on. "
                 f"Project total: ${project_total():.4f}.")


if __name__ == "__main__":
    main()
