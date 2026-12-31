"""A stand-in player for testing. No AI, and never used in official rounds."""


class FakePlayer:
    """Gets each attempt right with a fixed chance.

    It cannot really solve clues, so the test setup gives it a cheat sheet of
    answers. The referee never supplies those: the real player gets no cheat sheet.
    """

    def __init__(self, cheat_sheet, chance, rng):
        self._cheat_sheet = cheat_sheet  # word ID -> answer
        self._chance = chance  # 0.0 = always wrong, 1.0 = always right
        self._rng = rng

    def choose_move(self, view):
        """Pick a random playable clue. Returns (word ID, guess)."""
        clue = self._rng.choice([c for c in view["clues"] if c["can_play"]])
        if self._rng.random() < self._chance:
            return clue["id"], self._cheat_sheet[clue["id"]]
        # A miss: either leave it blank or give an obviously wrong guess.
        return clue["id"], self._rng.choice(["", "X" * clue["length"]])
