"""The files to send: exact copies of the official puzzles, apart from puzzle_id."""
import json

import pytest

from crossword.evaluation import run, submission
from crossword.train import TrainingError


def made_files():
    return sorted(submission.SUBMISSION.glob("*.json"))


def test_every_final_puzzle_has_a_file_to_send():
    assert [p.name for p in made_files()] == [p.name for p in sorted((run.OUTPUTS / "final").glob("final-*.json"))]
    assert len(made_files()) >= 2


@pytest.mark.parametrize("path", made_files(), ids=lambda p: p.stem)
def test_only_the_puzzle_id_differs_and_the_checker_passes(path, official_check):
    sent = path.read_text(encoding="utf-8").splitlines()
    official = (run.OUTPUTS / "final" / path.name).read_text(encoding="utf-8").splitlines()
    changed = [(a, b) for a, b in zip(official, sent, strict=True) if a != b]
    assert len(changed) == 1 and changed[0][1] == f'  "puzzle_id": "{path.stem}",'
    assert official_check(json.loads("\n".join(sent))) == []


def test_final_3_is_made_as_soon_as_it_exists(tmp_path, official_check):
    source, target = tmp_path / "final", tmp_path / "submission"
    source.mkdir()
    text = (run.OUTPUTS / "final" / "final-2.json").read_text(encoding="utf-8")
    assert submission.make_submission(source, target) == ([], ["final-1", "final-2", "final-3"])
    (source / "final-3.json").write_text(text, encoding="utf-8")
    with pytest.raises(TrainingError, match="should be for 2026-12-31"):
        submission.make_submission(source, target)
    (source / "final-3.json").write_text(text.replace("2026-12-29", "2026-12-31"), encoding="utf-8")
    assert submission.make_submission(source, target) == (["final-3"], ["final-1", "final-2"])
    made = json.loads((target / "final-3.json").read_text(encoding="utf-8"))
    assert made["puzzle_id"] == "final-3" and official_check(made) == []
