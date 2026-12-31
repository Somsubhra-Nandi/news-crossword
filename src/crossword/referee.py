"""Runs one persona's game: keeps the answers secret and enforces the rules.

Make a new Referee for every persona and every puzzle, so nothing carries over.
"""
import re
import unicodedata

from crossword.grid import EMPTY, STEP

UNKNOWN = "."  # a cell the player knows is there but has not worked out
MAX_INVALID_MOVES = 5  # in a row


class InvalidMove(Exception):
    """The chosen clue cannot be played now. Never says why, so nothing leaks."""


class PlayerError(Exception):
    """The player kept making invalid moves, so the game cannot be scored."""


def normalise(guess):
    """Tidy a guess before checking: drop accents, spaces and punctuation, use capitals.

    " Pelé " becomes "PELE". Only the formatting changes, never the spelling.
    """
    plain = unicodedata.normalize("NFKD", guess).upper()
    return re.sub(r"[^A-Z]", "", plain)


class Referee:
    def __init__(self, puzzle, persona, miss_limit):
        self.persona = persona
        self.miss_limit = miss_limit
        self._rows = puzzle["grid"]
        self._words = {w["id"]: w for w in puzzle["words"]}
        self._cells = {word_id: _cells_of(w) for word_id, w in self._words.items()}
        self._solved = set()
        self._attempts = []
        self._letters_at_last_try = {}  # word ID -> letters showing when last attempted
        self._misses_in_a_row = 0

    # ----- What the player may see -----

    def view(self):
        """Everything the player receives, as fresh plain data with no unsolved answers."""
        revealed = self._revealed_cells()
        return {
            "persona": self.persona,
            "miss_limit": self.miss_limit,
            "misses_in_a_row": self._misses_in_a_row,
            "grid": [
                "".join(
                    EMPTY if letter == EMPTY else letter if (r, c) in revealed else UNKNOWN
                    for c, letter in enumerate(row)
                )
                for r, row in enumerate(self._rows)
            ],
            "clues": [
                {
                    "id": word_id,
                    "direction": w["direction"],
                    "row": w["row"],
                    "col": w["col"],
                    "length": len(w["answer"]),
                    "clue": w["clue"],
                    "letters": self._letters(word_id),
                    "solved": word_id in self._solved,
                    "can_play": self._can_play(word_id),
                }
                for word_id, w in self._words.items()
            ],
            "attempts": [
                {"word": a["word"], "guess": a["guess"], "correct": a["correct"]}
                for a in self._attempts
            ],
        }

    # ----- Playing -----

    def submit(self, word_id, guess):
        """Check one guess and return True if correct. An empty guess is a miss."""
        if self.stop_reason() or word_id not in self._words or not self._can_play(word_id):
            raise InvalidMove("that clue cannot be played now")
        guess = normalise(guess)
        letters = self._letters(word_id)
        correct = guess == self._words[word_id]["answer"]
        self._attempts.append(
            {"word": word_id, "guess": guess, "correct": correct, "letters_before": letters}
        )
        self._letters_at_last_try[word_id] = letters
        if correct:
            self._solved.add(word_id)
            self._misses_in_a_row = 0
        else:
            self._misses_in_a_row += 1
        return correct

    def stop_reason(self):
        """Why the game is over, or None if it is still going."""
        if len(self._solved) == len(self._words):
            return "all solved"
        if self._misses_in_a_row >= self.miss_limit:
            return "miss limit reached"
        if not any(self._can_play(word_id) for word_id in self._words):
            return "no clue left to try"
        return None

    # ----- Results -----

    def official_play(self):
        """This game in the submission format: real attempts only."""
        return {
            "persona": self.persona,
            "attempts": [{"word": a["word"], "guess": a["guess"]} for a in self._attempts],
            "gave_up": self._misses_in_a_row >= self.miss_limit,
            "words_solved": len(self._solved),
        }

    def play_record(self):
        """Our own fuller record of the game. Never shown to the player."""
        status = {}
        for word_id in self._words:
            if word_id in self._solved:
                status[word_id] = "solved"
            elif word_id in self._letters_at_last_try:
                status[word_id] = "missed"
            else:
                status[word_id] = "not attempted"
        return {
            "persona": self.persona,
            "stop_reason": self.stop_reason(),
            "words_solved": len(self._solved),
            "status": status,
            "attempts": [dict(a) for a in self._attempts],
        }

    # ----- Private helpers -----

    def _revealed_cells(self):
        return {cell for word_id in self._solved for cell in self._cells[word_id]}

    def _letters(self, word_id):
        """The letters of one word showing right now, such as "B..G.T"."""
        revealed = self._revealed_cells()
        return "".join(
            self._rows[r][c] if (r, c) in revealed else UNKNOWN
            for r, c in self._cells[word_id]
        )

    def _can_play(self, word_id):
        if word_id in self._solved:
            return False
        # Never tried: allowed. Tried before: only if a new letter has appeared since.
        return self._letters_at_last_try.get(word_id) != self._letters(word_id)


def play_game(referee, player):
    """Run one game to its end. The player only ever gets referee.view()."""
    invalid_moves = 0
    while referee.stop_reason() is None:
        word_id, guess = player.choose_move(referee.view())
        try:
            referee.submit(word_id, guess)
            invalid_moves = 0
        except InvalidMove:
            invalid_moves += 1
            if invalid_moves >= MAX_INVALID_MOVES:
                raise PlayerError(f"{referee.persona} made {invalid_moves} invalid moves in a row")


def _cells_of(word):
    dr, dc = STEP[word["direction"]]
    r, c = word["row"] - 1, word["col"] - 1
    return [(r + i * dr, c + i * dc) for i in range(len(word["answer"]))]
