"""Turns a grid, its clues and the three plays into the official JSON file."""
import json


def make_puzzle(puzzle_id, news_date, grid, clues):
    """Join a grid with its clues. The result still needs its plays.

    clues: answer -> {"clue", "topic", "source": {"title", "url", "published_date"}}
    """
    return {
        "puzzle_id": puzzle_id,
        "news_date": news_date,
        "grid": list(grid.rows),
        "words": [
            {
                "id": word.id,
                "direction": word.direction,
                "row": word.row,
                "col": word.col,
                "answer": word.answer,
                "clue": clues[word.answer]["clue"],
                "topic": clues[word.answer]["topic"],
                "source": dict(clues[word.answer]["source"]),
            }
            for word in grid.words
        ],
    }


def save_puzzle(puzzle, plays, path):
    """Write the puzzle and its plays in the same layout as sample_puzzle.json."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({**puzzle, "plays": plays}, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
