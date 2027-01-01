# Before/after test

"Before" is the creator as it started. "After" is the same creator after the five training rounds. Written automatically from the saved games.

**The trained creator predicted clearly better than the untrained one.**

**One day got worse: on 2026-12-29, the trained creator did worse on share of games on 5-6 (60% to 53%) and average distance from 5-6 (0.40 to 0.53).**

## 1. Prediction error (main measure)

How far the predicted chances were from what happened. Lower is better: 0 is perfect, and always saying 50% gives 0.25. Both are scored on exactly the same tries.

| Games | Tries | Before | After | Change |
|---|---|---|---|---|
| **All** | 756 | 0.0954 | 0.0734 | better by 0.0220 |
| 2026-12-28 | 254 | 0.0899 | 0.0634 | better by 0.0265 |
| 2026-12-29 | 255 | 0.1058 | 0.0852 | better by 0.0206 |
| 2026-12-31 | 247 | 0.0903 | 0.0715 | better by 0.0188 |
| The "before" creator's puzzles | 380 | 0.0927 | 0.0738 | better by 0.0189 |
| The "after" creator's puzzles | 376 | 0.0981 | 0.0729 | better by 0.0252 |

These tries cover only 36 different clues, played several times each, so they say less than their number suggests.

## 2. How often each persona solved 5 or 6

| Persona | On 5-6: before | after | Average distance: before | after |
|---|---|---|---|---|
| sports fan | 7 of 15 (47%) | 13 of 15 (87%) | 0.53 | 0.13 |
| entertainment fan | 9 of 15 (60%) | 12 of 15 (80%) | 0.67 | 0.40 |
| current affairs fan | 7 of 15 (47%) | 9 of 15 (60%) | 0.53 | 0.47 |
| all personas | 23 of 45 (51%) | 34 of 45 (76%) | 0.58 | 0.33 |

Distance is in words: 0 for 5 or 6 solved, 1 for 4 or 7, and so on. Each day by itself, all personas together:

| Day | On 5-6: before | after | Average distance: before | after | All three on 5-6: before | after |
|---|---|---|---|---|---|---|
| 2026-12-28 | 6 of 15 (40%) | 12 of 15 (80%) | 0.73 | 0.20 | 0 of 5 (0%) | 2 of 5 (40%) |
| 2026-12-29 | 9 of 15 (60%) | 8 of 15 (53%) | 0.40 | 0.53 | 0 of 5 (0%) | 0 of 5 (0%) |
| 2026-12-31 | 8 of 15 (53%) | 14 of 15 (93%) | 0.60 | 0.27 | 0 of 5 (0%) | 4 of 5 (80%) |

## 3. How often all three solved 5 or 6 together

- Before: 0 of 15 (0%)
- After: 6 of 15 (40%)

## 4. Fake feedback test

The training results were shuffled 200 times and the creator was trained on each shuffle. If real feedback taught it something true, it should beat these.

- Real training ranks **1 of 201** (1 is best).
- The untrained weights would rank 1 of 201.
- Error with real training 0.0734. Shuffled: best 0.1189, middle 0.1689, worst 0.2442.

## 5. What got worse

- On 2026-12-29 alone, share of games on 5-6: 60% to 53%.
- On 2026-12-29 alone, average distance from 5-6: 0.40 to 0.53.

## 6. What got better

- Prediction error overall: 0.0954 to 0.0734.
- Prediction error on 2026-12-28: 0.0899 to 0.0634.
- Prediction error on 2026-12-29: 0.1058 to 0.0852.
- Prediction error on 2026-12-31: 0.0903 to 0.0715.
- Share of games on 5-6, sports fan: 47% to 87%.
- Average distance from 5-6, sports fan: 0.53 to 0.13.
- Share of games on 5-6, entertainment fan: 60% to 80%.
- Average distance from 5-6, entertainment fan: 0.67 to 0.40.
- Share of games on 5-6, current affairs fan: 47% to 60%.
- Average distance from 5-6, current affairs fan: 0.53 to 0.47.
- Share of games on 5-6, all personas: 51% to 76%.
- Average distance from 5-6, all personas: 0.58 to 0.33.
- All three on 5-6 together: 0% to 40%.
- On 2026-12-28 alone, share of games on 5-6: 40% to 80%.
- On 2026-12-28 alone, average distance from 5-6: 0.73 to 0.20.
- On 2026-12-28 alone, all three on 5-6 together: 0% to 40%.
- On 2026-12-31 alone, share of games on 5-6: 53% to 93%.
- On 2026-12-31 alone, average distance from 5-6: 0.60 to 0.27.
- On 2026-12-31 alone, all three on 5-6 together: 0% to 80%.

## 7. Every game

### 2026-12-28

The two puzzles share 1 of 8 answers. Detail clues: 3 before, 5 after.

| Puzzle | Persona | Expected | Solved in games 1-5 (game 1 of "after" is the official one, submitted) |
|---|---|---|---|
| before | sports fan | 5.6 | 7, 7, 7, 6, 6 |
| before | entertainment fan | 5.8 | 8, 7, 8, 6, 7 |
| before | current affairs fan | 6.0 | 6, 6, 6, 7, 7 |
| after | sports fan | 5.8 | 6, 5, 5, 6, 6 |
| after | entertainment fan | 6.0 | 6, 7, 6, 6, 7 |
| after | current affairs fan | 5.8 | 5, 6, 6, 7, 6 |

Run details: clue set from corpus e653fb63a7c4, 295 AI calls, $0.3859.

### 2026-12-29

The two puzzles share 8 of 8 answers. Detail clues: 4 before, 4 after.

| Puzzle | Persona | Expected | Solved in games 1-5 (game 1 of "after" is the official one, submitted) |
|---|---|---|---|
| before | sports fan | 5.1 | 7, 6, 6, 6, 6 |
| before | entertainment fan | 5.1 | 5, 5, 5, 5, 6 |
| before | current affairs fan | 5.6 | 7, 7, 7, 7, 7 |
| after | sports fan | 5.4 | 6, 6, 7, 6, 7 |
| after | entertainment fan | 5.6 | 5, 5, 6, 5, 5 |
| after | current affairs fan | 6.1 | 7, 7, 7, 7, 8 |

Run details: clue set from corpus 709c3063741a, 299 AI calls, $0.3780.

### 2026-12-31

The two puzzles share 3 of 8 answers. Detail clues: 2 before, 4 after.

| Puzzle | Persona | Expected | Solved in games 1-5 (game 1 of "after" is the official one, submitted) |
|---|---|---|---|
| before | sports fan | 5.9 | 6, 7, 7, 7, 7 |
| before | entertainment fan | 5.7 | 8, 5, 6, 8, 6 |
| before | current affairs fan | 5.7 | 6, 6, 7, 6, 6 |
| after | sports fan | 6.1 | 6, 6, 6, 6, 6 |
| after | entertainment fan | 5.5 | 1, 5, 5, 5, 6 |
| after | current affairs fan | 5.6 | 5, 5, 5, 6, 5 |

Run details: clue set from corpus c67c7ce38463, 289 AI calls, $0.4341.

