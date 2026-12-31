"""What is learned from one round. Nothing here calls Claude."""
import json
from types import SimpleNamespace as Obj

import pytest

from crossword import choose_grid, config, learn, predict
from crossword.choose_grid import START_PLAYBOOK

W = predict.START_WEIGHTS


@pytest.fixture(autouse=True)
def playbook_changes_on(monkeypatch):
    monkeypatch.setattr(config, "PLAYBOOK_CHANGES", True)  # off in official training, still tested


def predictions():
    """Eight clues: the first four are headline words with familiar clues."""
    topics = ["sports", "entertainment", "current_affairs", "sports"] * 2
    clues = []
    for n in range(8):
        clue = {"type": "familiar" if n < 4 else "detail",
                "ranks": {"no_news": None, "headlines": None, "article": 1}}
        answer = {"answer": f"WORD{'ABCDEFGH'[n]}", "topic": topics[n], "in_headline": n < 4}
        clues.append({"word": f"{n}A", "answer": answer["answer"], "type": clue["type"],
                      "topic": topics[n], "in_headline": n < 4, "well_known": n % 2 == 0,
                      "personas": {p: {"inputs": predict.features(clue, answer, p)}
                                   for p in config.INTERESTS}})
    return {"clues": clues, "preferences": {}}


def game(persona, *moves):
    """moves: (clue number, correct, letters showing)"""
    attempts = [{"word": f"{n}A", "correct": ok, "letters_before": letters} for n, ok, letters in moves]
    return {"persona": persona, "attempts": attempts,
            "words_solved": sum(a["correct"] for a in attempts)}


def first_four_solved(persona):
    return game(persona, *[(n, n < 4, ".....") for n in range(8)])


def all_solved(persona):
    return game(persona, *[(n, True, ".....") for n in range(8)])


# ----- Which results count -----

def test_untried_clues_are_not_used():
    tries = learn.tries_of(predictions(), [game("sports_fan", (0, True, "....."), (1, False, "....."))])
    assert [t["answer"] for t in tries] == ["WORDA", "WORDB"]


def test_retries_together_count_as_one_try():
    games = [game("sports_fan", (0, False, "....."), (1, True, "....."), (0, False, "A...."),
                  (0, True, "A.B.."))]
    tries = learn.tries_of(predictions(), games)
    retried = [t for t in tries if t["answer"] == "WORDA"]
    assert sum(t["weight"] for t in retried) == pytest.approx(1)
    assert [t["inputs"]["letters_shown"] for t in retried] == [0, 0.2, 0.4]  # as it was each time
    assert learn.solve_rates(tries)["sports_fan"] == (2, 2)  # two clues, both solved in the end


def test_repeating_a_result_as_retries_teaches_no_more_than_one_try():
    once = learn.tries_of(predictions(), [game("sports_fan", (0, False, "....."))])
    often = learn.tries_of(predictions(), [game("sports_fan", *[(0, False, ".....")] * 4)])
    a, b = learn.updated_weights(W, once), learn.updated_weights(W, often)
    assert all(a[name] == pytest.approx(b[name]) for name in W)


# ----- Weights -----

def test_weights_move_the_right_way_in_small_steps():
    strong = [all_solved("current_affairs_fan"), first_four_solved("sports_fan")]
    new = learn.updated_weights(W, learn.tries_of(predictions(), strong) * 5)
    assert new["current_affairs_fan"] > 0
    assert new["in_headline"] > W["in_headline"] and new["detail_clue"] < W["detail_clue"]
    assert all(abs(new[name] - W[name]) <= config.MAX_WEIGHT_STEP + 1e-9 for name in W)
    assert new["article_rank"] == W["article_rank"]


def test_learning_lowers_the_error_on_what_it_saw():
    tries = learn.tries_of(predictions(), [first_four_solved(p) for p in config.INTERESTS])
    assert learn.error(tries, learn.updated_weights(W, tries)) < learn.error(tries, W)


# ----- Choosing a change -----

def menu_for(*games, shifts=None):
    tries = learn.tries_of(predictions(), games)
    scores = {g["persona"]: g["words_solved"] for g in games}
    return learn.possible_changes(scores, learn.solve_rates(tries), tries,
                                  shifts or START_PLAYBOOK["shifts"])


def test_too_low_scores_offer_easier_changes_with_evidence():
    menu = {item["setting"]: item for item in menu_for(*map(first_four_solved, config.INTERESTS))}
    assert menu["headline_answers"]["step"] == 1 and menu["detail_clues"]["step"] == -1
    assert menu["detail_clues"]["evidence"] == "all personas solved 0 of 12 detail clues and 12 of 12 others"
    assert (menu["detail_clues"]["metric"], menu["detail_clues"]["direction"]) == ("all", "up")
    assert "well_known_answers" not in menu  # solved equally often with and without


def test_no_change_when_every_score_is_on_target():
    five = game("sports_fan", *[(n, n < 5, ".....") for n in range(8)])
    assert menu_for(five) == []


def test_a_change_needs_two_rounds_in_a_row():
    low = [first_four_solved(p) for p in config.INTERESTS]
    fine = [game(p, *[(n, n < 5, ".....") for n in range(8)]) for p in config.INTERESTS]

    def after(playbook, games, past):
        return learn.learn(playbook, predictions(), games, past, learn.biggest_gap)
    one, learned, tries = after(START_PLAYBOOK, low, [])
    assert learned["change"] is None and one["pointed_to"]
    _, learned, _ = after(one, low, tries)
    assert learned["change"] is not None  # the second round agreed
    between, _, more = after(one, fine, tries)
    _, learned, _ = after(between, low, tries + more)
    assert learned["change"] is None  # the two low rounds were not in a row


def test_playbook_changes_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(config, "PLAYBOOK_CHANGES", False)
    low = [first_four_solved(p) for p in config.INTERESTS]
    playbook, tries = START_PLAYBOOK, []
    for _ in range(3):
        playbook, learned, new = learn.learn(playbook, predictions(), low, tries,
                                             lambda *a: pytest.fail("nothing to choose"))
        tries += new
    assert playbook["shifts"] == START_PLAYBOOK["shifts"] and playbook["weights"] != W


def test_no_change_without_enough_results():
    few = game("sports_fan", *[(n, n < 4, ".....") for n in range(3, 7)])
    assert menu_for(few) == []


def test_opposite_needs_only_offer_topic_changes():
    menu = menu_for(all_solved("current_affairs_fan"), first_four_solved("sports_fan"))
    assert not {"headline_answers", "detail_clues", "well_known_answers"} & {m["setting"] for m in menu}


def test_a_setting_never_goes_past_its_limit():
    edge = {**START_PLAYBOOK["shifts"], "headline_answers": config.MAX_SHIFT}
    menu = menu_for(*map(first_four_solved, config.INTERESTS), shifts=edge)
    assert "headline_answers" not in {item["setting"] for item in menu}


@pytest.mark.parametrize("solved, tried, result", [
    (18, 24, "went as expected"),  # 75%, up from 50%
    (14, 24, "inconclusive"),
    (10, 24, "inconclusive"),
    (7, 24, "undone"),  # 29%
    (0, 5, "inconclusive"),  # too few to judge
])
def test_the_previous_change_is_judged_by_its_own_metric(solved, tried, result):
    change = {"setting": "detail_clues", "step": -1, "what": "one fewer", "metric": "all",
              "direction": "up", "before": 50}
    used = {"detail_clues": {"asked": -1, "without_it": 3, "got": 2}}
    assert learn.check_change(change, {"all": (solved, tried)}, used)["result"] == result
    not_possible = {"detail_clues": {"asked": -1, "without_it": 3, "got": 3}}
    assert learn.check_change(change, {"all": (solved, tried)}, not_possible)["result"] == "inconclusive"


def test_a_failed_change_is_undone_and_nothing_else_changes():
    playbook = {**START_PLAYBOOK, "shifts": {**START_PLAYBOOK["shifts"], "detail_clues": -1},
                "last_change": {"setting": "detail_clues", "step": -1, "what": "one fewer",
                                "metric": "all", "direction": "up", "before": 90}}
    after, learned, _ = learn.learn(playbook, predictions(), [first_four_solved(p) for p in config.INTERESTS],
                                    [], lambda *a: pytest.fail("no second change may be chosen"))
    assert after["shifts"] == START_PLAYBOOK["shifts"] and learned["change"] is None
    assert after["last_change"] is None and "undone" in after["lessons"][-1]


def test_at_most_one_setting_changes_and_the_start_is_untouched():
    before = json.dumps(START_PLAYBOOK)
    low = [first_four_solved(p) for p in config.INTERESTS]
    one, _, tries = learn.learn(START_PLAYBOOK, predictions(), low, [], learn.biggest_gap)
    after, learned, _ = learn.learn(one, predictions(), low, tries, learn.biggest_gap)
    changed = [n for n in after["shifts"] if after["shifts"][n] != START_PLAYBOOK["shifts"][n]]
    assert changed == [learned["change"]["setting"]]
    assert json.dumps(START_PLAYBOOK) == before


@pytest.mark.parametrize("choice, number", [(1, 0), (0, None), (9, None), (-1, None)])
def test_the_model_can_only_pick_from_the_menu(choice, number):
    menu = menu_for(*map(first_four_solved, config.INTERESTS))
    claude = Obj(ask=lambda *a: {"choice": choice, "why": "because"})
    assert learn.ask_claude(claude, menu, {"scores": {}, "lessons": []})[0] == number


# ----- Every setting must matter -----

@pytest.mark.parametrize("setting", START_PLAYBOOK["shifts"])
@pytest.mark.parametrize("step", [1, -1])
def test_every_setting_changes_the_chosen_puzzle(clue_set, monkeypatch, setting, step):
    for name, value in {"GRIDS_TO_BUILD": 40, "QUICK_GAMES": 10, "CAREFUL_GAMES": 50,
                        "REPORT_GAMES": 50}.items():
        monkeypatch.setattr(config, name, value)
    for n, answer in enumerate(clue_set["answers"]):
        answer["story_id"] = n  # plenty of stories, so every topic has room to grow
    for clue in clue_set["clues"]:
        clue["story_id"] = next(a["story_id"] for a in clue_set["answers"] if a["answer"] == clue["answer"])
        if len(clue["answer"]) == 5:
            clue["ranks"] = {**clue["ranks"], "no_news": None}  # so not every answer is well known
    shifts = {**START_PLAYBOOK["shifts"], setting: step}
    plain, _ = choose_grid.choose_puzzle(clue_set, START_PLAYBOOK, 1, "T")
    puzzle, chosen = choose_grid.choose_puzzle(clue_set, {**START_PLAYBOOK, "shifts": shifts}, 1, "T")
    result = chosen["preferences"][setting]
    assert result["got"] - result["without_it"] == step
    assert puzzle["words"] != plain["words"]
