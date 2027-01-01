"""Builds the playable page: one HTML file that works offline.

Run with:  python -m crossword.show.page
Run it again after a new final puzzle is saved.
"""
import base64
import json
import sys

from crossword.saved_run import PrivateDataError, private_problem
from crossword.evaluation.evidence import STAGES
from crossword.show import saved
from crossword.show.saved import FANS, FINAL_DATES, MissingResults, day_name

TEMPLATE = saved.Path(__file__).with_name("page.html")
PAGE = saved.OUTPUTS / "crossword.html"
COMING = "Coming 3 January"


def page_data(outputs=saved.OUTPUTS):
    puzzles = []
    for number, news_date in enumerate(FINAL_DATES, start=1):
        path = outputs / "final" / f"final-{number}.json"
        entry = {"day": day_name(news_date), "date": day_name(news_date, year=True)}
        puzzles.append({**entry, **puzzle_data(saved.read(path))} if path.exists() else {**entry, "coming": COMING})
    result = saved.before_after(outputs)
    return {
        "puzzles": puzzles,
        "fans": [{"id": p, "name": fan.capitalize()} for p, fan in FANS.items()],
        "rounds": [{"round": r["round"], "day": day_name(r["news_date"]), "scores": list(r["scores"].values()),
                    "error": f"{r['error']:.3f}", "lessons": r["lessons"]} for r in saved.training_rounds(outputs)],
        "curve": {"stages": STAGES, "lines": result["curves"]},  # unrounded, so the page rounds like the replay
        "compare": {"rows": result["rows"], "limits": result["limits"],
                    "done": " and ".join(map(day_name, result["dates"])),
                    "left": result["planned"] - len(result["dates"])},
    }


def puzzle_data(puzzle):
    """The puzzle for the page. Everything that gives answers away goes into "sealed"."""
    words = puzzle["words"]
    fans = {}
    for play in puzzle["plays"]:
        answers = {w["id"]: w["answer"] for w in words}
        fans[play["persona"]] = {
            "score": play["words_solved"],
            "solved": [a["word"] for a in play["attempts"] if a["guess"] == answers[a["word"]]],
            "tried": sorted({a["word"] for a in play["attempts"]}),
        }
    hidden = {"answers": {w["id"]: w["answer"] for w in words}, "fans": fans,
              "news": {w["id"]: {"title": w["source"]["title"], "url": w["source"]["url"]} for w in words}}
    # Not real protection: it only keeps answers out of sight in the page source and in page search.
    sealed = base64.b64encode(json.dumps(hidden, ensure_ascii=False).encode()).decode()
    return {
        "id": puzzle["puzzle_id"],
        "words": [{"id": w["id"], "down": w["direction"] == "down", "row": w["row"], "col": w["col"],
                   "length": len(w["answer"]), "clue": w["clue"]} for w in words],
        "sealed": sealed,
    }


def build(outputs=saved.OUTPUTS):
    data = page_data(outputs)
    problem = private_problem(json.dumps(data, ensure_ascii=False))
    for path in sorted((outputs / "final").glob("final-*.json")):
        problem = problem or private_problem(path.read_text(encoding="utf-8"))
    if problem:
        raise PrivateDataError(f"not built: the page would contain {problem}")
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")  # "</script>" cannot end the data early
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", text)


def main():
    try:
        PAGE.write_text(build(), encoding="utf-8", newline="\n")
    except (MissingResults, PrivateDataError) as problem:
        sys.exit(f"Stopped: {problem}")
    print(f"Built outputs/{PAGE.name}. Open it in any browser, or send the file to a friend.")


if __name__ == "__main__":
    main()
