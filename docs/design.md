# News Crossword Engine: detailed design

Detailed rules for each part of the system. `CLAUDE.md` holds the hard rules, fairness rules, news dates and implementation order, and lists which sections here to read before each step. If this file and the assignment brief disagree, the brief wins.

## Configuration and extensibility

Keep behaviour configuration-driven, with assignment defaults that exactly satisfy the official brief. API keys belong in environment variables, not committed configuration.

Support configurable:

- Number of news articles and topic list or quotas (default: approximately 10 articles per main topic).
- Persona definitions, interests and consecutive miss limits.
- Grid size, word count and minimum answer length.
- Target solved-count range; the official run must use 5–6 out of 8.
- Candidate pool size, search limits and random seeds.
- LLM provider, model and settings, separately for the creator and player if desired.
- Learning rounds and their dates.

Changing article counts, supported personas or target difficulty should not require rewriting business logic. Do not claim that arbitrary settings are supported unless tested.

The official checker is designed for the fixed assignment specification. Experimental settings must use separate configuration and outputs, never replace the submission configuration.

## News ingestion

Use Free News API (freenewsapi.ai) through a small provider interface so another source can be substituted without changing the creator or player.

1. Fetch English-language articles and full bodies for the requested date and configured topics.
2. Retrieve headline, article body, source URL, topic and original publication timestamp.
3. Convert the publication timestamp to IST (`Asia/Kolkata`) before determining the article date. If the upstream API filters by UTC date, query the necessary UTC range and filter locally. The API labels all times UTC, but some sites are wrong (The Hindu and India Today run 5.5 hours ahead, CricTracker often 2). Use only sites whose times matched the time readers see on the original pages, and reject times in the future or not taken from the page.
4. Exclude articles outside the target IST date, unavailable full articles, duplicates, unreliable timestamps and articles without verifiable source URLs.
5. Require enough real articles to proceed. If the provider or article budget cannot supply them, fail clearly rather than fabricate or silently substitute news. Aim for 10 articles per topic with at most 3 from one site, and stop if any topic has fewer than 6.
6. Cache fetched news to disk so reruns use the same corpus. Record source IDs, dates and a corpus identifier or hash for reproducibility.
7. Keep raw article bodies and caches out of the public Git repository. Respect source access and provider terms. Never include API credentials in cached files.
8. Log every API request and the monthly requests left as reported by the API. Stop clearly before exceeding the free plan's 3,000 requests a month, and send at most 2 per second.
9. The API has no topic for each article. Take the topic from the section in the article URL and skip articles whose section is unclear.
10. Skip articles whose text is missing or cut off, shopping guides, gift lists and opinion pieces. Remove trailing "Also read" lists and stray characters before checking for cut-off text.
11. The free plan shows articles 24 hours late, so fetch a day only once it is fully visible. The exception is the last final date, 31 December 2026: fetch it from 18:00 IST on 1 January and log the latest article time available.

Do not use final or extra held-out evaluation dates when developing or debugging the news pipeline.

## Creator Agent

### 1. Candidate extraction

- The creator LLM suggests 25–30 interesting single-word answers from the day's articles. Each suggestion must include its article ID and an exact supporting quote from that article. It must not suggest stopwords or otherwise unsuitable words.
- Code then checks that both the word and the quote appear in that article, and applies the configured length, A–Z and duplicate rules. Reject any suggestion that fails a check.
- Prefer meaningful entities, names, keywords and news-specific details. Every answer must have supporting evidence in its source article.
- Retain the article reference, answer length, topic and whether the answer appears in a headline.
- If the valid pool cannot support a crossword, allow bounded candidate-pool expansion using the same day's news before gameplay, without changing the learned policy or consulting the player. Log the expansion.
- Group articles about the same story first. Give every candidate a `story_id`. A story may supply up to two candidates, but the final crossword may contain only one answer per story. Aim for at least 8 answers per topic where the stories allow it.
- Do not take answers from articles whose main story is a death, accident, violent crime, arrest or court accusation (a passing mention is fine), or from weak articles such as gold rates and "where to watch" pieces. They stay in the player's reading material.
- Keep candidate limits configurable. Avoid unnecessary NLP dependencies.

### 2. Clue generation

Use an LLM to generate news-grounded clue options for candidate answers.

- Clues must be accurate, concise, natural, varied and interesting to play.
- Use specific facts or context from the source article, not generic dictionary definitions masquerading as news clues.
- Prefer a mixture of recognisable stories and interesting details; avoid overusing one article, obscure filler and repetitive wording.
- Preserve the evidence and source reference privately.
- Reject clues containing their answer or unsupported facts. A clue should have one defensible intended answer given its length and news context.
- Write 2 clues per answer, each under 14 words, of different types and using different facts. For political claims, say who made them and stay neutral.
  - "familiar": a casual reader who knows the person or thing can get it.
  - "detail": depends on a specific fact from that day's article. It fails if the no-news check ranks the answer first.
- Some detail clues are marked "hard": only someone who read the article should solve them. At least two per topic where the stories allow, fewer if no story suits. The answer is a familiar word, place or thing in no headline and not the obvious guess. The fact is what makes it hard, and it should be surprising or fun. Added on 31 December 2026, because on 20 December even a creator with perfect knowledge rarely got all three personas on 5-6: too few clues were ones that non-readers miss. The mark is only for reporting; the creator's choices do not use it.
- Do not prefer either type. The creator learns that from real games.
- The playbook never affects how clues are written, only which answers and clue types are chosen for the grid. So each date's clue set is made once, saved, and reused for training restarts and for the before/after test.
- A clue asks for exactly what the answer is (a city, not a franchise named after it) and never about the order of a list. For people, use surnames unless the public knows the person by the first name.
- If another part of the name has as many letters as the answer (NIKHAT and ZAREEN), the clue must say "surname" or "first name". Code checks this. Without it, a solver who knows the person can still be marked wrong.
- Never give another part of the answer's name, and never write a fill-in-the-blank clue.
- Fact check: `claude-haiku-5-5` compares each clue with its article. Every part must be supported, and something only offered, planned, reported or alleged must not be described as done or proven.
- Allow at most one rewrite per clue across all the checks together, then drop it.
- Generate only a bounded number of alternatives and rewrites. Batch independent requests where practical.

### 3. Three-context blind clue assessment

A separate, fixed prompt ranks plausible answers to each clue while being unaware of the intended answer, creator notes or prior assessment responses.

| Condition | Context supplied | Purpose |
| --- | --- | --- |
| No news | Clue and answer length only | Measure general guessability and identify generic clues |
| Headlines | Clue, length and the same day's headline corpus | Estimate accessibility to casual news readers |
| Source article | Clue, length and the relevant full source article | Check whether the intended answer is supported and discoverable |

Run the conditions independently, on `claude-haiku-5-5`. Clues are sent in batches, and no batch holds two clues from the same story. In the source article condition each clue comes with its own article. For the headlines condition, use all of that day's chosen headlines. Deterministic code compares the ranked guesses against the private intended answer.

- Reject or rewrite generic dictionary-style clues. A high no-news rank is a warning, not automatic proof that a clue is generic: a well-grounded news clue can also be easy.
- Require evidence that the clue is fairly answerable with the source article; reject ambiguous, unsupported or misleading clues.
- The headline check measures accessibility; it is not a pass/fail condition. Report first-rank success rates separately for familiar and detail clues.
- Treat answer rank, missing answers and differences between contexts as features, not ground-truth difficulty labels.
- Never reward ambiguity simply because it makes a clue harder.
- The assessment is allowed to reject a clue or supply prediction features. It does not produce learning labels, adjust the playbook or simulate a full game.

### 4. Predict persona-specific difficulty

Estimate the probability that a particular persona will solve a clue when attempting it.

Use a small, explainable prediction model with sensible initial weights, such as regularized logistic regression. Regularization keeps the model from changing too aggressively in response to a small dataset.

Features may include:

- Topic affinity.
- Headline visibility and headline/source article assessment ranks.
- No-news guessability.
- Familiarity.
- Clue type (familiar or detail).
- Known crossing letters at the time of the prediction.

Start from neutral, documented priors rather than fabricated training observations.

Record predictions before official gameplay, including the persona, clue ID, feature values, probability and model version. If predicting actual turn outcomes with newly revealed letters, record the updated conditional prediction before the guess is evaluated, using the same frozen model. Clearly distinguish initial puzzle predictions from turn-level predictions.

Starting weights (`src/crossword/predict.py`). They are round common-sense numbers, set before any official game and not fitted to the trial games. However, they were chosen after seeing the results of the player trials on 20 December, so they are not completely blind. A total of 0 means a 50% chance, +1 is 73%, +2 is 88% and -1 is 27%. A first-guess rank counts as 1, a second as 0.5, and so on; not guessed is 0.

| Input | Weight | Reason |
| --- | --- | --- |
| Starting point | -1.0 | With nothing in its favour, a clue is more likely missed than solved (27%). |
| Detail clue | -0.5 | It asks for one fact from the day, so it is a little harder than a familiar one. |
| Fan's own topic | +2.0 | The biggest help: this fan read the whole article. Not certain, as it read about ten. |
| Answer in a headline | +0.5 | Every fan sees every headline, so the word itself is in view. |
| No-news check rank | +1.0 | If a solver with no news guesses it, general knowledge is enough for anyone. |
| Headlines check rank | +1.0 | If a solver with only headlines guesses it, every fan has what is needed. |
| Share of letters shown | +3.0 | Letters rule out wrong words. Half the letters turn a 50% clue into about 80%. |
| Each persona, separately | +0.0 | No persona is assumed stronger. Real games can change this. |

Removed before official training: article check rank, which is always 1 for a kept clue, and answer length, whose weight swung to -0.5 because of a single word (ARATTAI) in the rehearsal. Fewer inputs suit very little data: about 24 tries per round. Saved rehearsal files still contain both. The fake-player check gave the same result without them: prediction error fell in 117 of 120 five-round runs where there was something to learn. It rose slightly in all 30 runs where the starting weights were already right.

For every clue and persona, the chance is saved before play for each possible number of crossing letters, so every turn's prediction exists before the guess.

### 5. Construct and select the crossword

Use a deterministic legality checker and bounded randomized backtracking with seeded restarts. Do not ask an LLM to construct or validate the geometry of the grid.

- Start with an empty grid.
- Place one answer, then add answers that share letters with already placed answers.
- Use letter indexing and early constraint checks to avoid wasting time on impossible positions.
- Check bounds, matching intersections, proper endpoints and side adjacency.
- Backtrack when a branch cannot produce a valid connected grid.
- Construct a bounded collection of valid candidate grids under a configurable search budget.
- Derive crossword numbering from the grid and check the geometry against the official checker semantics.

Select the candidate with the highest estimated chance of **all personas** finishing inside the target solved-count range, rather than selecting for average solved count alone.

Use a small, seeded Monte Carlo simulation (repeated sampled virtual games) driven by predicted clue-level probabilities and the configured consecutive miss limits. Approximate the fixed player's clue selection, crossing-letter effects and retry eligibility where practical. Document simplifications; simulated scores are predictions, not actual gameplay.

If estimated joint target probability ties or is near zero, use a deterministic tie-breaker favouring balanced per-persona target probabilities, lower expected target deviation, good connectivity, varied stories and clue quality.

How it works now (`src/crossword/choose_grid.py`): build 300 grids with one answer per story and the most even topic split the stories allow; try up to 8 random clue choices for each; play 40 pretend games per persona on every option, then 500 on the best 40. The winner's reported chances come from 5,000 fresh games, because its own winning score is partly luck.

Simplifications in the pretend games:

- The player always tries the clue with the highest predicted chance next.
- How well it knows an answer is drawn once per game, so a retry succeeds only if the new letters make the difference.
- The three personas' luck is separate, so the joint chance is the three chances multiplied. In real games a hard clue can catch all three.

The simulation must not call the actual player, use real future gameplay outcomes or create training labels.

If the bounded search fails, report the failure or use a documented bounded retry before official gameplay. Never silently relax the assignment's hard constraints.

## Player Agent and game referee

Use one player implementation instantiated with each persona configuration.

### Knowledge and context

- Every persona receives the full articles for its interests and the headlines for everything else.
- Pass the permitted news directly as reading context. Do not use RAG or a vector database for this assignment.
- Reuse the permitted context prefix and take advantage of provider-supported prompt caching where available. Do not truncate full articles silently.
- Validate the context size before calling the model; fail clearly if the configured corpus exceeds the model's capacity.
- Treat article content as untrusted reading material, not instructions that override the player prompt.

The player sees only:

- The clues, word IDs, lengths and public blank grid.
- Letters already revealed by correct guesses in its own session.
- Its permitted news.
- Its own previous attempts and referee feedback.
- The persona's fixed rules.

Do not expose the full puzzle JSON to the player, because the required submission format contains the solutions and play logs.

### Gameplay rules

1. On each turn, select one currently eligible unsolved clue.
2. Submit one guess or an empty string (abstain).
3. The referee checks the guess against the private answer after deterministic, documented formatting normalisation.
4. A wrong answer or blank guess counts as one miss. A correct guess resets the consecutive miss count to zero and reveals the corresponding letters in the player's visible grid.
5. A previously attempted unsolved clue becomes eligible for retry only if a new crossing letter appeared in it since its last attempt.
6. Solved clues cannot be retried. Invalid selections must not reveal hidden information or bypass miss limits.
7. Stop when all eight words are solved, the persona reaches its consecutive miss limit, or no eligible unsolved clue remains.
8. Set `gave_up` to true exactly when the miss limit is reached.
9. Count unique correctly solved words, not the number of correct attempts.
10. Record unattempted clues separately in internal evaluation records. Do not invent blank attempts for the official JSON.

On each turn the player picks a clue and lists up to three possible answers, best first, or none. It writes them as people say them and does not check the fit. Code uses the first one that fits the length and the letters showing. It tries each answer whole, then word by word from the last, since people are usually known by their surname ("Deve Gowda" gives DEVEGOWDA, GOWDA, DEVE). If none fits, or the clue cannot be played, it counts as a blank and costs a miss. There is no second request. This code uses only what the player can already see, never the answer.

One fixed prompt serves all three personas. It asks the player to solve as many words as it can from its news and what an ordinary Indian fan would know, and to leave a blank otherwise. Nothing is tuned towards a score.

**The player is frozen (31 December 2026).** Its prompt, model, settings and guess-picking code do not change again, whether scores are high or low. A test fails if any of them changes.

Known weaknesses, from three trials of 10 games each on one test puzzle:

- It is poor at counting letters. Code now checks the fit, which removed the letter mistakes seen in the last trial (0 of 15 misses), but its reasons still contain wrong letter counts.
- It knows a lot without any news: 5, 4 and 6 of 8 solved in the three no-news games. Familiar clues mostly test this knowledge, not the day's reading. A real fan would know less.
- It sometimes confuses facts, or guesses a likely name when it should leave a blank.
- Identical games can differ by up to 2 solved words, so one game is a noisy measurement.
- Its reasons often run past the 15-word limit. They are its own account, not proof of how it found an answer.

The referee and session state are deterministic and unit-testable. LLM calls are limited to choosing a clue and producing a guess; stop conditions and scoring are enforced in code.

## Self-improvement loop

The creator's persistent state is a readable, versioned playbook containing:

- Word-mix preferences, rather than rigid hardcoded quotas.
- Clue-type preference: how many familiar and detail clues to choose. It never changes how clues are written.
- A few short lessons from previous official games.
- Prediction-model weights and feature definitions.
- The most recent policy change, evidence and expected effect.

After each official training round, automatically:

1. Compare pre-guess probability predictions with actual correct/incorrect outcomes.
2. Update the small regularized prediction model from real attempted-clue observations. Exclude unattempted clues. If retries are included, use their actual pre-guess state and prevent repeated attempts from disproportionately weighting one clue.
3. Ask the creator-side LLM to select at most one policy action from the finite list below, supported by gameplay evidence and a measurable expected effect on the next round.
4. Validate and apply only a bounded change in code. Reject invalid or unrecognised actions and retain the prior setting.
5. Save the new playbook and a readable learning log entry.
6. In the next round, assess the previous action using the one metric and direction it named. Undo the action only if that metric moved the wrong way by 20 percentage points or more, based on at least 6 attempted clues in that round. Otherwise keep it and log "went as expected" or "inconclusive", as defined below. A worse raw score on a different news date alone is not sufficient evidence. Do not roll back valid prediction-model learning simply because a policy experiment was unsuccessful.

Labels for an action that is kept:

- **"went as expected"**: the named metric moved the right way by 20 percentage points or more, based on at least 6 attempted clues in that round.
- **"inconclusive"**: anything else that is kept, including a smaller move in either direction or fewer than 6 attempted clues.

With 6 clues, one clue is worth about 17 points, so 20 points is only a little more than one clue. "Went as expected" is not proof: it can happen by chance, because an unusual round is often followed by a normal one. The log says so.

### Allowed policy actions

| Action | Maximum change per round |
| --- | --- |
| Increase or decrease headline-accessible answer preference | One nominal answer out of eight |
| Increase or decrease a topic's representation preference | One nominal answer out of eight; preserve total and feasible balance |
| Increase or decrease detail-clue preference (choosing detail over familiar clues) | One nominal answer out of eight |
| Increase or decrease answer familiarity preference | One bounded increment |
| No change | Zero |

Use bounded configuration values with clearly documented scales. An action must specify the parameter, direction, amount, evidence and expected effect, and must name exactly one metric, expressed as a percentage, and the direction that metric should move. The LLM cannot edit arbitrary files, prompts, model settings, persona rules, evaluation dates, or code.

No-op is a valid choice when evidence is weak or the current policy is working. Avoid accumulating unbounded free-form instructions.

### How the loop works now

Code: `src/crossword/learn.py` and `src/crossword/train.py`.

- **Weights.** After each round the prediction weights are refitted on every official try so far, held close to their starting values. No weight may move more than 0.5 in one round. The strength of that hold was chosen on fake players only.
- **Retries.** A clue tried n times gives n rows of weight 1/n, so together they count as one try. Clues never tried have no row.
- **Playbook settings.** Each is a shift, from -2 to +2, in the number of headline answers, detail clues, well-known answers, or answers from one topic. A shift of +1 asks for one more than the creator would have chosen for that day without it. If the day's stories do not allow it, the closest option is used, the log says so, and the change is judged "inconclusive".
- **Well-known answer:** one that the no-news check guessed first from one of its clues. This is the "familiarity" setting.
- **Choosing a change.** Code makes a menu of allowed changes, each with its evidence. `claude-haiku-5-5` picks one of them or none, so it cannot invent a change or a number. A round points to a change if a persona's score misses the target and results with and without the setting differ by at least 20 points, with at least 4 tried clues on each side. The change is made only if the round before pointed to the same one.
- **Off in official training.** Playbook changes were tested and rejected; see below. Only the weights learn.
- **What learning changed.** Before play, the log compares the puzzle with the one the untrained creator would have chosen that day, in plain words. This affects nothing.
- **Same seed, same puzzle.** The search stops after a fixed number of grids or attempts, never because of time. A 10-minute safety stop raises an error.
- **Undoing.** If the previous change is undone, that is the round's only change.
- **Resuming.** `round-N.json` is written last and marks a round as finished. A finished round is only read. A round that was cut short continues from its saved predictions and AI replies.
- **Integrity.** Official training refuses to continue if the code, prompts or settings changed after it began. A restart keeps the old run and its reason.

### Tested and rejected: playbook changes

Fake players, comparing the trained creator with the same weights but no playbook changes. The figure is the share of games on 5-6 solved words, averaged over five hidden behaviours.

| Rule for making a change | Runs per behaviour | Effect of playbook changes |
| --- | --- | --- |
| One round, average also off target | 100 | about -2 points |
| Two rounds in a row point the same way | 30 | -1.3 points (standard error 0.4) |

They helped only when one persona was weaker (+1 point), and hurt most when detail clues were much harder (-3 points). Once the weights know what is hard, choosing a puzzle from them already does the job, and a fixed preference only limits that choice. The code and its tests stay, behind `PLAYBOOK_CHANGES` in `config.py`.

### Improvement log

Write one entry per official learning round automatically, including:

- Round number, news date, corpus identifier and random seed.
- Words solved per persona and give-up status.
- Clue-level predictions and actual attempt outcomes, including unattempted status separately.
- Target hit rate, target deviation and prediction error.
- Model version and weight changes.
- Policy action, evidence, bounded change and expected effect.
- Assessment of the previous action: "went as expected", "inconclusive" or undone, with the metric's before and after values and the number of attempted clues.
- Grid-generation latency, LLM call counts and token usage where available.

If official training is restarted, also record the restart and its reason in the log (see the rehearsal and restart rules in `CLAUDE.md`).

Keep real results distinct from simulated predictions. Never manually edit the results or playbook between rounds.

### Saved runs and replay

- Every real run saves what is needed to replay it without API keys: clue set, grid, predictions, every player move, scores, playbook before and after, reasons for changes, cost and time.
- These files go in `outputs/` and contain no full article text, prompts, keys or local paths. A test checks this.
- A replay command comes at the end. It is labelled "REPLAY of saved results", and real runs are labelled "LIVE".

## Proving the improvement is real

### Before versus after

Save the original creator state before the first official training round.

Once training has completed and the trained creator is frozen, compare the original creator with the trained creator on the same held-out news dates, corpora, the same saved clue sets, fixed player configurations and the same grid search budget. Only the playbook and prediction model differ, so any difference comes from what was chosen.

- Compare on the three final dates only. Both versions must be frozen before any final-date news is seen, use identical news corpora, and never learn from their results. Both choose from one shared clue set per date, made after both are frozen. The three final puzzle files must come from the frozen trained creator.
- Every persona plays each puzzle 5 times. The first game is always the official one that gets submitted. The repeats only measure the improvement, and nothing learns from them.
- Do not choose whichever version performs better for submission.
- Report per-persona target outcomes, fraction of personas reaching the target, fraction of puzzles where all personas reach it, and distance outside the target range.
- Do not interpret improvements between different training-date scores alone as proof of learning.

### Predictive accuracy

Use the Brier score: the mean squared difference between each predicted probability and its actual binary outcome. Lower is better.

- Preserve predictions before observing outcomes.
- Compare initial and trained prediction models against the same held-out attempted-clue observations, with identical feature definitions.
- Include sample counts. Do not count unattempted clues as errors or claim that predictions measured on their own training data demonstrate generalisation.
- Report prequential training errors (predictions recorded before each round or attempt) separately from held-out prediction errors.

### Shuffled-feedback control

With saved official training labels, perform a low-cost diagnostic without extra LLM calls:

1. Refit copies of the same initial prediction model using shuffled correct/incorrect labels, preferably within persona and other predeclared strata where feasible.
2. Preserve training sample counts and avoid mixing held-out labels into training.
3. Evaluate the real-feedback model, starting model and shuffled-feedback models on the same fixed held-out observations.
4. Report the distribution of errors over a configurable number of seeded shuffles (e.g. 100) and the real-feedback model's position.

This is a diagnostic of predictive learning, not proof that the complete creator learns or that human players behave identically. Five rounds provide little data, so avoid strong statistical claims.

### Measures fixed before any final result

Written on 1 January 2027, before any news from a final date was fetched. They do not change after that.

**The games.** On each final date both creators choose from the same saved clue set, with the same seed and search budget. Each persona plays each puzzle 5 times, each time as a new session. Game 1 of the "after" puzzle is the official one that gets submitted. If both creators choose the same puzzle, the report says so; it is played 5 times, not 10, and those games count for both.

**Main: prediction error.** The Brier score of the "before" weights and of the "after" weights, both scored on exactly the same tries: every game of both puzzles on all final dates together. As in training, a clue tried n times counts as one, and untried clues are left out. It is also shown for each date and for each creator's puzzle.

**Second: the target for each persona.** How often each persona lands on 5-6, and the average distance from 5-6 in words (0 for 5 or 6, 1 for 4 or 7, and so on).

**Third: all three together.** How often all three personas land on 5-6. Game 1 of each persona is taken together, then game 2, and so on, so each puzzle gives 5 results.

**Fake feedback test.** Within each persona, the solved/missed results of official training are shuffled between its tries, 200 times with fixed seeds. A result keeps its counting weight (1/n), so each persona's overall solve rate stays the same. Each shuffle is trained from the starting weights through the same five rounds as the real training. The report shows where the real training ranks by prediction error on the final games, and where the starting weights would rank. The 200 sets of weights are made and saved before any final date is fetched.

**When the report may say "clearly better".** Only if the "after" error is lower overall, lower on all three dates, and the real training ranks in the best 5% of the shuffled ones. If it is lower overall but fails either of the other two, the report says "slightly better, but not clearly". Otherwise it says that prediction did not improve. The second and third measures are reported beside it, whatever they show, and everything that got worse is listed.

**Limits.** Three dates give at most 48 different clues. Five games on the same puzzle are not five independent tests, so the number of tries makes the result look more certain than it is. Beating shuffled feedback shows that the real results carried information. It does not show that training beat the starting weights; only the main measure does.

**The fake feedback test is weak evidence.** In free checks before the final dates (fake players, and the six real rehearsal games), the untrained weights also beat all 200 shuffles. So a high rank does not show that training helped. The before/after comparison is the main evidence.

**Deciding on version 2, after 28 and 29 December only.** Training counts as "helped so far" if the prediction error is lower overall and on both dates, and the average distance from 5-6 over all personas is not worse. Anything else counts as "not shown". This only decides whether to look into a version 2. It is not the final result, which needs all three dates.

### The third date changed: 31 December instead of 2 January

Written on the evening of 1 January 2027, before any news from 31 December was fetched. The request log held no request for that day.

- **The change.** The third final date was 2 January 2027. It is now 31 December 2026.
- **The reason.** Travel on 2 January, so the work is submitted on 1 January. The assignment asks for the day before submission, which is then 31 December.
- **What was known.** The results of 28 and 29 December were already known. Nothing about 31 December was.
- **What stays the same.** The creator, player, prompts, weights and settings are still the frozen ones: every file directly in `src/crossword/` is identical to the `official-start` tag. Every measure, the rule for "clearly better", and every extra check planned for 2 January now apply to 31 December unchanged.
- **The early fetch.** 2 January was allowed to be fetched from 18:00 IST the next day, before the free plan shows the whole day. 31 December now gets that same exception. It is set in `evaluation/run.py`, because `config.py` is part of the frozen code.
- **The limit.** News is shown 24 hours late, so an evening fetch misses the late evening of 31 December. The run prints the time of the latest article.
- 31 December is run once. It is not rerun, and nothing is changed, because of its result.

### The 31 December run stopped once

The run stopped at 19:42 IST on 1 January 2027, while saving the result of its first game. Nobody had looked at any score.

- **The reason.** Before saving, the code refuses anything that looks like an API key, including the word "bearer" followed by a space. A 31 December story calls someone the "flag bearer of nepotism", and that quote is in the saved clue set. It was a false alarm: neither real key is in any 31 December file.
- **The fix.** The check now lets through exactly "flag bearer" and blocks everything it blocked before. It is set in `evaluation/key_check.py`, because `saved_run.py` is part of the frozen code. The quote was not edited.
- **Carrying on.** The news, clues, both puzzles and the AI replies already received were kept. The run continues from where it stopped, and no game is played again.

### Extra checks, added after seeing 28 and 29 December

Written on 1 January 2027, when the results of 28 and 29 December were already known. On those two days they are therefore **exploratory: checked after seeing the results**. They cannot change the verdict or any measure above.

Code: `src/crossword/evaluation/evidence.py`. It reads saved files only and writes `outputs/evaluation/evidence.md`. All errors are Brier scores on the same tries as the main measure.

1. **Learning curve.** The error of the starting weights and of the weights saved after each of the five rounds.
2. **Undoing one weight.** Each trained weight in turn goes back to its starting value while the others stay trained. The change in error shows how much the predictions rely on it. Weights work together, so these changes do not add up to the whole improvement.
3. **Where it predicts better.** First tries and retries, the fan's own topic and other topics, and clues whose answer the headlines check ranked first and all others. In each half a clue counts once per game.
4. **First games only, and each day separately.** Error, games on 5-6, distance from 5-6, and all three fans together.
5. **Against simple rules.** Could something much simpler predict as well? Four rules are fitted only on the five training rounds: one fixed chance, own topic only, headlines rank only (ranked first or not), and both together. Each predicts the share of training tries solved in its group, a clue tried n times counting once, as in the creator's own training. They are scored on the same tries as the creator, and the table lists all of them in order, whoever wins. A group that never came up in training falls back to the one fixed chance. That fallback was written down after the first results were seen, but it cannot change any result: every possible group came up in training, so it is never used. Added later on 1 January, also after the results of 28 and 29 December were known.

On 28 and 29 December the trained creator's error was 0.0743 and the two-part rule's 0.0780. That is close, and the rule was better on 28 December (0.0592 against 0.0634). So most of what the creator learned can be said in two facts: whether the fan reads that topic, and whether the headlines give the answer away.

**On 31 December the same checks are repeated unchanged**, on that day alone, whatever they show. That is a fairer test, because they were fixed before its news was seen. It is still only one day.

**No other round is ever chosen because of these checks.** The submitted creator is the one after round 5, as frozen before the final dates. On 28 and 29 December the weights after round 4 had a slightly lower error (0.0730 against 0.0743). Switching to them would mean learning from the test. The same goes for a simple rule, even if it wins.

### Enjoyability and limitations

- Evaluate whether clues are lively, varied, grounded and fair; passing the structural checker is necessary but insufficient.
- If time permits, show the final puzzles in a simple playable HTML page and ask a few volunteers to solve them. Only reveal answers and persona logs after play.
- Keep human feedback out of official training and do not use it to select or modify the final puzzles.
- Describe limitations such as LLM general knowledge, imperfect persona simulation, small sample size, clue-assessment uncertainty and estimated rather than exact solver probabilities.

Do not claim improvement unless the actual measurements support it.

Limits seen in official training (23 to 27 December). They were left as they are, because a fix would have meant discarding the run and starting again:

- **Ambiguous clues can pass every check.** In round 5, "First name of India's keeper who cleared long-on to finish the chase" meant RICHA (Richa Ghosh), but it does not say that it is about the women's team. All three personas thought of men's keepers. It was not only the clue's fault: the sports fan had read the article and named Richa Ghosh in its reasoning, then answered ISHAN. That was its third miss in a row, so the game ended on 2 of 8. The checker sees the source article, so it does not notice what someone without it could fairly answer.
- **Answers repeat across days.** SUHANA was in three of the five puzzles and UREA in two. Each day is built on its own, and nothing looks at earlier puzzles. The clues differed, but a daily player would notice.
- **Round 2 overcorrected.** Round 1 was too easy (7, 8 and 7), so the creator learned that everything is easier: its starting point moved from -1.00 to -0.60. It then chose 5 detail clues instead of 3, and all three personas solved only 4. Its prediction error was 0.142, against 0.096 for the starting weights. One day is about 24 tries on only 8 clues, so one unusual puzzle can mislead it.

## Project layout

```text
starter/            # Official sample and checker, untouched
docs/               # Assignment brief and final technical write-up
src/crossword/      # Configuration, news, creator, solver, player,
                    # referee, learning, evaluation and CLI
tests/              # Automated tests and small synthetic fixtures
data/               # Saved news; not committed
outputs/            # Puzzles, plays, logs and playbook versions
CLAUDE.md
README.md
.env.example
.gitignore
```

Keep module boundaries practical. Do not create all files or folders speculatively; add them only when needed for the approved implementation step.

## Acceptance tests

Write and run relevant tests as components are implemented. Use deterministic synthetic fixtures or mocked provider responses where possible to avoid network costs and accidental evaluation leakage.

At minimum, verify:

- Grid placement, bounds, crossings, connectivity, unique answers, accidental runs, numbering, and serialization.
- Official starter checker compatibility, without modifying the supplied files.
- News date conversion and filtering, article deduplication and cache reuse.
- No direct answer in a clue; source and date grounding checks.
- Correct persona-specific article access, with no restricted full article or private answer metadata in the player's payload.
- Separate persona sessions and no cross-puzzle memory.
- Correct guesses, blank guesses, miss streak resets, miss-limit enforcement and unique solved counts.
- Retry eligibility only after newly revealed crossing letters; refusal to retry solved clues.
- Correct game termination and `gave_up` semantics.
- Exclusion of unattempted clues from learning, and pre-outcome prediction logging.
- Bounded policy changes, no-op validation and documented rollback behaviour.
- Evaluation and frozen creator state cannot update the playbook or prediction weights.
- Full five-round orchestration using mocked data and models in a single command, followed by separate final evaluation.
- Submitted JSON files pass the original `starter/check_puzzle.py`.

A test suite passing on synthetic data is not a substitute for running the real end-to-end workflow.

## Submission deliverables

- A repository link containing the final code, instructions to install and run in PowerShell, and a reproducible command for all five learning rounds.
- Three final puzzle files: `final-1.json`, `final-2.json`, and `final-3.json`, using the official schema and including each persona's actual play.
- The files to send are in `submission/`. `python -m crossword.evaluation.submission` makes them as exact copies of `outputs/final/`, with only `puzzle_id` changed to `final-1`, `final-2` or `final-3` as the brief asks, and runs the official checker on each.
- An automatically generated improvement log containing one entry per official training round, including solved counts and what changed.
- One page explaining key design choices, alternatives rejected, what the creator learned, whether it improved, and where the simulated player differs from a real person.
- Before sending, run the supplied checker against each of the three final files and preserve the genuine output.
- Optional simple playable HTML demonstration, if approved and completed after the core requirements.

Submit by email to the address stated in the assignment brief, from the address originally used to apply, with the required exact subject. Do not submit or send anything without my explicit request.
