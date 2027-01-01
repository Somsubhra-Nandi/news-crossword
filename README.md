# News Crossword Engine

An AI **creator** turns one day's news into a 9×9 crossword of 8 words, and an AI **player** solves it as three separate fans: sports, entertainment and current affairs. The goal is for every fan to solve **5 or 6 of the 8 words**. After each day, the creator learns from the real games how hard its clues are, with no human changes.

**Play it:** open <https://news-crossword-indol.vercel.app>, or download `outputs/crossword.html` and open it in any browser. It needs no keys, no installation and no internet. You can also watch each AI fan play, guess by guess, and see what learning changed.

**Puzzle files to review:** they are in [`submission/`](submission/), one JSON file per day, with each fan's play.

**Main result:** on three news days neither version had seen, fans landed on 5-6 in **34 of 45 games after training, up from 23 of 45 before**. This is a small test, not proof: scores got closer to the target on 28 and 31 December and further from it on 29 December. [Full results](#results)

```text
 news -> CREATOR -> REFEREE -> PLAYER (3 fans)
            ^      (keeps the        |
            |    answers secret)     |
            +---- real scores -------+
```

## Try it without keys

**Replay the results:** you need Python 3.11 or newer. Run these in the project folder.

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m crossword.show.replay
```

Mac or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m crossword.show.replay
```

The replay works out the results again from the saved games. To run the tests (3 to 6 minutes, also free), use the same Python with `-m pytest -q`.

## Run it for real

You need two keys: one from [Anthropic](https://platform.claude.com/) (paid) and one from [Free News API](https://freenewsapi.ai/) (the free plan is enough). Use a separate copy of the repository, because this replaces the saved training results.

Windows (PowerShell), after the setup above:

```powershell
Copy-Item .env.example .env      # then put your two keys in .env
Remove-Item -Recurse outputs\training, outputs\creators\after.json
.venv\Scripts\python -m crossword.train official --run
```

Mac or Linux:

```bash
cp .env.example .env             # then put your two keys in .env
rm -r outputs/training outputs/creators/after.json
.venv/bin/python -m crossword.train official --run
```

That one command fetches the news, makes the puzzles, plays them and learns, for all five rounds. My run took **32 minutes and cost $1.77**; it stops before passing $2.20. If it is interrupted, the same command carries on. Without `--run` it only shows the plan and cost.

Your scores will differ from mine, because the AI does not answer the same way twice. It also needs the news service to still offer 23 to 27 December 2026.

## Results

### Five learning rounds

Words solved out of 8. Bold is on target. Prediction error is the Brier score: how far the predicted chances were from what happened, so lower is better.

| Round | News date | Sports fan | Entertainment fan | Current affairs fan | Prediction error |
|---|---|---|---|---|---|
| 1 | 23 December | 7 | 8 | 7 | 0.118 |
| 2 | 24 December | 4 | 4 | 4 | 0.142 |
| 3 | 25 December | **6** | **5** | **5** | 0.102 |
| 4 | 26 December | **6** | **5** | 7 | 0.122 |
| 5 | 27 December | 2 | 7 | **5** | 0.124 |

These rounds alone do not show steady improvement: each day has different news, and 6 of the 15 games were on target.

### Before and after training

The untrained and the trained creator each chose a puzzle from the same clues, on days neither had seen. Every fan played each puzzle 5 times. The measures were [written down](docs/design.md) before the results.

**The trained creator predicted clearly better than the untrained one.** That is the report's verdict, under a rule [fixed before any test day was fetched](docs/design.md).

| 28, 29 and 31 December (all 3 test days) | Before | After | |
|---|---|---|---|
| Prediction error, same games | 0.095 | 0.073 | better |
| Games on 5-6 | 23 of 45 | 34 of 45 | better |
| Average distance from 5-6, in words | 0.58 | 0.33 | better |
| - 28 December only | 0.73 | 0.20 | better |
| - 29 December only | 0.40 | 0.53 | **worse** |
| - 31 December only | 0.60 | 0.27 | better |
| All three fans on 5-6 together | 0 of 15 | 6 of 15 | better |

Prediction error was lower on each of the three days. Two results to read with care:

- On 31 December the entertainment fan solved only **1 of 8** in the official game, the one in `submission/final-3.json`, and gave up after four misses in a row. In the four repeats it solved 5, 5, 5 and 6. Counting only that day's official games, the trained creator was further from the target than the untrained one (1.33 words against 0.67).
- Real training beat all 200 trainings on shuffled results, but so did the untrained creator, so that test is weak evidence.

### Learning curve

This scores the same test games with the weights saved after each training round. Lower is better. The checks were written after the results of 28 and 29 December were known, so they are *exploratory* there. They were fixed before the news of 31 December was seen, and repeated on it unchanged.

| Prediction error | Start | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 |
|---|---|---|---|---|---|---|
| 28 and 29 December (*exploratory: checked after seeing the results*) | 0.098 | 0.085 | 0.079 | 0.077 | 0.073 | 0.074 |
| 31 December (*repeat: the checks were fixed before this day's news was seen*) | 0.090 | 0.091 | 0.074 | 0.071 | 0.072 | 0.072 |

- Most of the gain came by round 3, and the last two rounds added little or nothing. The lowest error was after round 4 on the first two days and after round 3 on 31 December. The final creator is still round 5's: picking another round now would mean learning from the test.
- Two learned weights matter most: having read the full article, and being guessable from headlines. Undoing either one raises the error by about 0.01 on the first two days, and by 0.012 and 0.006 on 31 December.
- A simple rule is almost as good. Knowing only whether the fan reads that topic and whether the headlines give the answer away, fitted on the same five training rounds, gives 0.078 against the trained creator's 0.074 on the first two days, and 0.077 against 0.072 on 31 December. The rule was better on 28 December and worse on the other two days.
- Retries are still predicted worst (0.232 to 0.226 on the first two days, 0.203 to 0.187 on 31 December), with only 39 tries in all.

[All the extra checks](outputs/evaluation/evidence.md)

**Limits:** this is a small test, not proof, because it covers only 3 news days and 35 different answers, and the fans are AI players, not people. On 29 December the trained creator's scores were further from the target.

The third test day was changed from 2 January to 31 December because of travel, [before any of its news was fetched](docs/design.md). The free news plan shows articles 24 hours late, so that puzzle uses news up to 19:34 IST, not the whole day. The run stopped once on a false alarm in the check for API keys and then carried on; no game was played twice.

## Where to find things

| What | Where |
|---|---|
| **Puzzle files to review**, with each fan's play | `submission/final-1.json` (28 December), `final-2.json` (29 December), `final-3.json` (31 December) |
| Improvement log, one entry per round | `outputs/training/log.md` |
| Full before/after report | `outputs/evaluation/report.md` |
| Extra checks, including the learning curve | `outputs/evaluation/evidence.md` |
| Design, rules and known limits | `docs/design.md` |
| News fetching | `src/crossword/news.py` |
| Picking answers, writing and checking clues | `src/crossword/candidates.py`, `clues.py` |
| Predicting difficulty, choosing the puzzle | `src/crossword/predict.py`, `choose_grid.py`, `grid.py` |
| The player and the referee | `src/crossword/player.py`, `referee.py` |
| Learning and the five-round loop | `src/crossword/learn.py`, `train.py` |
| Before/after test | `src/crossword/evaluation/` |
| Replay and playable page | `src/crossword/show/` |

To run the official checker on a puzzle: `python starter/check_puzzle.py submission/final-1.json`

News articles were found through [Free News API](https://freenewsapi.ai/). Every article belongs to its publisher. Full articles are not included here; each puzzle links to the originals.
