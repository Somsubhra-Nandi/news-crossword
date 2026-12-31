"""Builds valid crossword grids from a list of candidate words.

How it works: put one word down, then keep adding words that cross what is
already there. If we get stuck, undo the last word and try another
("backtracking"). Every grid comes from a fresh random start, so the grids differ.
"""
import random
import re
import time
from dataclasses import dataclass

from crossword.config import GRID_SIZE, MIN_LETTERS, WORD_COUNT

EMPTY = "#"
STEP = {"across": (0, 1), "down": (1, 0)}  # direction -> (row step, column step)
# Drop an unlucky start after this many placements (a perfect run needs 7).
# Measured: restarting early is about 5 times faster than allowing 300.
MAX_TRIES_PER_START = 15


class GridError(Exception):
    """No valid grid could be built."""


class GridTimeout(GridError):
    """The safety stop was reached. Using what was found so far would depend on the computer."""


@dataclass(frozen=True)
class PlacedWord:
    id: str  # such as "3A": crossword number plus A (across) or D (down)
    direction: str
    row: int  # counted from 1
    col: int  # counted from 1
    answer: str


@dataclass(frozen=True)
class Grid:
    rows: tuple[str, ...]
    words: tuple[PlacedWord, ...]


def build_grids(candidates, seed, max_grids=20, max_attempts=2000, time_limit=600.0,
                size=GRID_SIZE, word_count=WORD_COUNT, allowed=None):
    """Return up to max_grids different valid grids.

    It stops after max_grids grids or max_attempts random starts, never because of
    time, so a seed gives the same grids on any computer. The time limit (in seconds)
    is only a safety stop: it raises GridTimeout. Raises GridError if none are found.
    allowed(used words, next word) can refuse a word, for rules such as one per story.
    """
    _check_candidates(candidates, size, word_count)
    rng = random.Random(seed)
    deadline = time.monotonic() + time_limit
    found = {}  # rows -> Grid, so the same grid is never kept twice
    for _ in range(max_attempts):
        if len(found) == max_grids:
            break
        if time.monotonic() > deadline:
            raise GridTimeout(f"grid building passed its {time_limit:.0f}-second safety stop")
        cells = _build_one(candidates, rng, size, word_count, allowed)
        if cells is not None:
            rows = tuple(
                "".join(cells.get((r, c), EMPTY) for c in range(size)) for r in range(size)
            )
            found[rows] = Grid(rows, tuple(number_words(rows)))
    if not found:
        raise GridError(f"no valid grid found in {max_attempts} attempts")
    return list(found.values())


def number_words(rows):
    """Find every word in a finished grid and give it its crossword number.

    Reading left to right, top to bottom, each cell that starts a word gets the
    next number. An across and a down word starting in one cell share a number.
    """
    size = len(rows)

    def letter(r, c):
        return rows[r][c] if 0 <= r < size and 0 <= c < size else EMPTY

    words = []
    number = 0
    for r in range(size):
        for c in range(size):
            if letter(r, c) == EMPTY:
                continue
            starts_here = []
            for direction, (dr, dc) in STEP.items():
                if letter(r - dr, c - dc) == EMPTY and letter(r + dr, c + dc) != EMPTY:
                    answer, y, x = "", r, c
                    while letter(y, x) != EMPTY:
                        answer += letter(y, x)
                        y, x = y + dr, x + dc
                    starts_here.append((direction, answer))
            if starts_here:
                number += 1
            for direction, answer in starts_here:
                word_id = f"{number}{direction[0].upper()}"
                words.append(PlacedWord(word_id, direction, r + 1, c + 1, answer))
    return words


def _check_candidates(candidates, size, word_count):
    for word in candidates:
        if not re.fullmatch(r"[A-Z]+", word) or not MIN_LETTERS <= len(word) <= size:
            raise ValueError(f"{word!r} must be {MIN_LETTERS}-{size} letters, A-Z only")
    if len(set(candidates)) != len(candidates):
        raise ValueError("candidate words contain duplicates")
    if len(candidates) < word_count:
        raise ValueError(f"need at least {word_count} candidate words")


def _build_one(candidates, rng, size, word_count, allowed=None):
    """Try one random start. Returns {(row, col): letter}, or None if it failed."""
    first = rng.choice(candidates)
    direction = rng.choice(list(STEP))
    along, sideways = rng.randrange(size - len(first) + 1), rng.randrange(size)
    r, c = (sideways, along) if direction == "across" else (along, sideways)
    tries_left = MAX_TRIES_PER_START

    def add_words(cells, used_directions, used_words):
        """cells: letters so far. used_directions: which directions run through each cell."""
        nonlocal tries_left
        if len(used_words) == word_count:
            return cells
        words = [w for w in candidates if allowed is None or allowed(used_words, w)]
        for move in _possible_moves(words, cells, used_directions, used_words, rng, size):
            if tries_left == 0:
                return None
            tries_left -= 1
            # _place returns copies, so "undoing" a move is just not using them.
            result = add_words(*_place(move, cells, used_directions, used_words))
            if result is not None:
                return result
        return None

    return add_words(*_place((first, r, c, direction), {}, {}, frozenset()))


def _place(move, cells, used_directions, used_words):
    word, r, c, direction = move
    dr, dc = STEP[direction]
    cells, used_directions = dict(cells), dict(used_directions)
    for i, letter in enumerate(word):
        cell = (r + i * dr, c + i * dc)
        cells[cell] = letter
        used_directions[cell] = used_directions.get(cell, ()) + (direction,)
    return cells, used_directions, used_words | {word}


def _possible_moves(candidates, cells, used_directions, used_words, rng, size):
    """Give each legal way to add one more word, one at a time, in random order."""
    cells_by_letter = {}
    for cell, letter in cells.items():
        cells_by_letter.setdefault(letter, []).append(cell)

    moves = {}  # a dict used as an ordered set, so a seed always gives the same order
    for word in candidates:
        if word in used_words:
            continue
        for i, letter in enumerate(word):
            for r, c in cells_by_letter.get(letter, []):
                for direction, (dr, dc) in STEP.items():
                    moves[(word, r - i * dr, c - i * dc, direction)] = True
    moves = list(moves)
    rng.shuffle(moves)
    for move in moves:
        if _fits(move, cells, used_directions, size):
            yield move


def _fits(move, cells, used_directions, size):
    word, r, c, direction = move
    dr, dc = STEP[direction]
    end_r, end_c = r + (len(word) - 1) * dr, c + (len(word) - 1) * dc
    if r < 0 or c < 0 or end_r >= size or end_c >= size:
        return False
    # The cells just before and after the word must be empty, or it would run on.
    if (r - dr, c - dc) in cells or (end_r + dr, end_c + dc) in cells:
        return False
    for i, letter in enumerate(word):
        y, x = r + i * dr, c + i * dc
        if (y, x) in cells:
            # Crossing: letters must match, and it must not lie on top of a
            # word that runs in the same direction.
            if cells[(y, x)] != letter or direction in used_directions[(y, x)]:
                return False
        elif (y - dc, x - dr) in cells or (y + dc, x + dr) in cells:
            # New letter touching another word sideways would make a stray word.
            return False
    return True
