# Checklist for the last run, Friday 1 January 2027

The third date was moved from 2 January to 31 December ("The third date changed" in [design.md](design.md)), so everything must be sent on 1 January, before midnight IST. Run everything in PowerShell, in the project folder, in this order.

**Do not edit any file directly in `src/crossword/`, or anything in `outputs/`, before or during the run.** The creator is frozen, and the run refuses to start if its code changed.

## 1. Before 18:00 IST

- Plug the laptop in, keep the lid open, and set sleep to "Never" in Settings > System > Power. Sleep pauses a run.
- Check that you are on a clean `master`:

```powershell
git switch master
git status
```

- Check the plan. This is free and opens no news:

```powershell
.venv\Scripts\python -m crossword.evaluation.run 2026-12-31
```

It should say 30 games, about $0.48, and a project total of $3.5902.

## 2. After 18:00 IST: the real run

```powershell
.venv\Scripts\python -m crossword.evaluation.run 2026-12-31 --run --max-dollars 1.40
```

- The $1.40 covers all three final dates together. 28 and 29 December used $0.76, so about $0.64 is left for this one.
- Allow about 20 minutes. The AI calls took 9 minutes on each earlier date; fetching news and choosing puzzles come on top.
- It is done when it prints `Game 5 of 5 played by all three personas`, then `Report: outputs/evaluation/report.md`.
- If it stops, go to [If the run fails halfway](#if-the-run-fails-halfway).

The line `Latest article available` near the start shows how late the news goes. If it is well before midnight on 31 December, mention that in the README: the free news plan had not shown the whole day yet.

## 3. The three follow-up commands

All free. Run them in this order:

```powershell
.venv\Scripts\python -m crossword.evaluation.evidence
.venv\Scripts\python -m crossword.evaluation.submission
.venv\Scripts\python -m crossword.show.page
```

The second must say that all three submission files were made. Open `outputs\crossword.html` and check that the 31 December puzzle opens and the "How it learned" tab has a second line. On the "Watch the agents" tab, 31 December must be in the puzzle list.

## 4. The README tables

Get the numbers. This is free:

```powershell
.venv\Scripts\python -m crossword.show.replay
```

It must say that the figures **match** `outputs/evaluation/results.json`. Then edit `README.md`:

- [ ] **Main result** (top): "three news days", and the new "All fans on 5-6" numbers. Say on which days scores got worse.
- [ ] **Before and after table:** change the heading to all three days, update every row, and add a "31 December only" row under the other two days.
- [ ] **Verdict:** add the bold sentence from the top of `outputs/evaluation/report.md`, word for word, whatever it says.
- [ ] **Learning curve table:** add a 31 December row. Its label is "repeat: the checks were fixed before this day's news was seen". Keep the 28 and 29 December row and its "exploratory" label.
- [ ] Replace "The same checks will be repeated unchanged on 31 December" with what they showed, good or bad (`outputs/evaluation/evidence.md`).
- [ ] **Simple rule:** add how the trained creator and the two-part rule compared on 31 December, whoever won ("Against simple rules" in `outputs/evaluation/evidence.md`).
- [ ] **Limits:** use the "not proof" sentence near the end of the replay. It has the new number of days and answers.
- [ ] Replace "The third test day is 31 December..." with one sentence on the change of date and the time of the latest article.
- [ ] **Where to find things:** change "`final-3.json` (31 December) comes next" to "`final-3.json` (31 December)".

Report the result as it is. Do not rerun the date for a better score, and do not switch to another round's weights.

## 5. The official checker

```powershell
.venv\Scripts\python starter\check_puzzle.py submission\final-1.json submission\final-2.json submission\final-3.json
```

All three lines must say `PASS`.

## 6. Tests

```powershell
.venv\Scripts\python -m pytest -q
```

This takes 3 to 6 minutes, and the last line must say `passed` with no `failed`. Keep the laptop awake: sleep can make a test fail. If that happens, run the tests again. If it says that the saved page or the saved checks are not up to date, repeat step 3.

## 7. Commit

```powershell
git add outputs/evaluation outputs/final submission outputs/crossword.html
git status
git diff --cached --stat
```

Nothing from `data/` and no `.env` may be listed, and nothing in `outputs/training` or `outputs/creators` may have changed. Then:

```powershell
git commit -m "Add the 31 December results and the third puzzle"
git add README.md
git commit -m "Update the README with all three test days"
git status
```

The last command must say that there is nothing left to commit.

## 8. Push

Only `master` and the `official-start` tag. Never use `--all` or `--mirror`.

```powershell
git push origin master official-start
```

Open the repository on GitHub and check the README and the three files in `submission/`.

## 9. Send

The brief also asks for one page on your key choices, what you rejected, what the creator learned, whether it improved, and where the player is unlike a real person. Write it before you send the email. The address and exact subject are in the brief.

## If the run fails halfway

**First, run exactly the same command again.** Every finished game and every usable AI reply is saved, so it carries on and pays for none of them twice:

```powershell
.venv\Scripts\python -m crossword.evaluation.run 2026-12-31 --run --max-dollars 1.40
```

Do this after a lost connection, a closed window, sleep, "too many requests" (wait a minute first) or "Claude stopped early". Never delete anything in `data/` or `outputs/` to make it work.

| Message | What to do |
|---|---|
| `can be fetched from 01 January 2027, 18:00 IST` | It is too early. Wait. |
| `Free News API answered ...` or `could not reach Free News API` | Wait a few minutes and run it again. The news fetch starts from the beginning, but costs no money. |
| `only N usable ... articles` | More news may appear later. Fetch again with the command below, then repeat the run. |
| `did not accept the API key` or a message about credit | Fix the key in `.env` or add credit, then run it again. |
| `this run has spent ... could pass the ... limit`, or `the final dates have used the $1.40 allowed` | A spending limit stopped it. If the limit shown is $0.50 (clues) or $0.20 (games), it is fixed in code: do not change it, use the fallback below. Otherwise the $1.40 is used up, and you can choose to run it again with a slightly higher `--max-dollars`. |
| `grid building passed its 600-second safety stop` | The laptop probably slept while a puzzle was being chosen. Keep it awake and run it again. |
| `the code changed after the ... creator was frozen` | Run `git status` and `git diff`. Put back any accidental change directly in `src/crossword/`. |
| The same error twice, or anything else | Stop and read the message. Do not change code to get past it. |

To fetch the news again (this command only works from 00:00 IST on 2 January, when the whole day is visible):

```powershell
.venv\Scripts\python -m crossword.news 2026-12-31 --refetch --final-evaluation
```

**Only do this before the clues are made.** Check first; this must say `False`:

```powershell
Test-Path data\2026-12-31\clues.json
```

Once clues exist, new articles would no longer match them and the run would refuse to continue.

### Fallback if time is running out

Decide by 23:00. Check whether the official game was finished:

```powershell
Test-Path outputs\final\final-3.json
```

- **`True`:** the third puzzle is complete and can be sent. Only the repeat games are missing. Do steps 3 to 8. The report will correctly say that 2 of 3 dates are done, so keep the two-day tables and say in the README that the 31 December repeats did not finish.
- **`False`:** there is no third puzzle. Push what you have and say so openly in the README and the email. Do not write one by hand or use another date.
