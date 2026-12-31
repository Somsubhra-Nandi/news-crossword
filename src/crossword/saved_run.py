"""Saves a real run in outputs/, so it can be replayed later without API keys.

outputs/ is public. A file holding article text, prompts, keys or local paths is refused.
"""
import json
import os
import re
from pathlib import Path

from crossword import candidates, clues, learn, player

PROMPTS = [candidates.SYSTEM, candidates.PICK, candidates.MORE, clues.STYLE, clues.HARD,
           clues.WRITE, clues.REWRITE, clues.CHECK_SYSTEM, clues.FACT_SYSTEM, player.SYSTEM, learn.SYSTEM]
KEYS = re.compile(r"sk-ant-|api[_-]key|bearer ", re.IGNORECASE)
# C:\ or C:/ (but not https://), or a home folder on Mac and Linux (but not inside a web address)
PATHS = re.compile(r"\b[A-Za-z]:(\\|/(?!/))|(?<![\w.])/(Users|home)/")


class PrivateDataError(Exception):
    """The file would have made something private public."""


def save_run(path, record, articles):
    problem = private_problem(json.dumps(record, ensure_ascii=False), articles)
    if problem:
        raise PrivateDataError(f"not saved: the file contains {problem}")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write a temporary file and then rename it, so a crash never leaves half a file.
    unfinished = path.with_suffix(".tmp")
    unfinished.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(unfinished, path)


def private_problem(text, articles=()):
    """What must not be published in this text, or None."""
    if KEYS.search(text):
        return "an API key"
    if PATHS.search(text) or Path.home().name.lower() in text.lower():
        return "a local path or username"
    words = " ".join(_words(text))
    if any(_copied(prompt, words, 10) for prompt in PROMPTS):
        return "a prompt"
    # Short quotes (up to 25 words) are the evidence for a clue, so they are allowed.
    if any(_copied(article["body"], words, 30) for article in articles):
        return "article text"
    return None


def _copied(document, words, length):
    """Whether this many words in a row were copied from the document (checked every 5 words)."""
    source = _words(document)
    return any(" ".join(source[i:i + length]) in words
               for i in range(0, len(source) - length + 1, 5))


def _words(text):
    return re.findall(r"\w+", text.lower())
