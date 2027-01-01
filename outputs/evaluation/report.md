# Before/after test

"Before" is the creator as it started. "After" is the same creator after the five training rounds. Written automatically from the saved games.

**Not finished: 2 of 3 dates are done, so this is not the result.**

**One day got worse: on 2026-12-29, the trained creator did worse on share of games on 5-6 (60% to 53%) and average distance from 5-6 (0.40 to 0.53).**

## 1. Prediction error (main measure)

How far the predicted chances were from what happened. Lower is better: 0 is perfect, and always saying 50% gives 0.25. Both are scored on exactly the same tries.

| Games | Tries | Before | After | Change |
|---|---|---|---|---|
| **All** | 509 | 0.0979 | 0.0743 | better by 0.0236 |
| 2026-12-28 | 254 | 0.0899 | 0.0634 | better by 0.0265 |
| 2026-12-29 | 255 | 0.1058 | 0.0852 | better by 0.0206 |
| The "before" creator's puzzles | 255 | 0.0940 | 0.0745 | better by 0.0195 |
| The "after" creator's puzzles | 254 | 0.1018 | 0.0741 | better by 0.0277 |

These tries cover only 23 different clues, played several times each, so they say less than their number suggests.

## 2. How often each persona solved 5 or 6

| Persona | On 5-6: before | after | Average distance: before | after |
|---|---|---|---|---|
| sports fan | 6 of 10 (60%) | 8 of 10 (80%) | 0.40 | 0.20 |
| entertainment fan | 6 of 10 (60%) | 8 of 10 (80%) | 0.60 | 0.20 |
| current affairs fan | 3 of 10 (30%) | 4 of 10 (40%) | 0.70 | 0.70 |
| all personas | 15 of 30 (50%) | 20 of 30 (67%) | 0.57 | 0.37 |

Distance is in words: 0 for 5 or 6 solved, 1 for 4 or 7, and so on. Each day by itself, all personas together:

| Day | On 5-6: before | after | Average distance: before | after | All three on 5-6: before | after |
|---|---|---|---|---|---|---|
| 2026-12-28 | 6 of 15 (40%) | 12 of 15 (80%) | 0.73 | 0.20 | 0 of 5 (0%) | 2 of 5 (40%) |
| 2026-12-29 | 9 of 15 (60%) | 8 of 15 (53%) | 0.40 | 0.53 | 0 of 5 (0%) | 0 of 5 (0%) |

## 3. How often all three solved 5 or 6 together

- Before: 0 of 10 (0%)
- After: 2 of 10 (20%)

## 4. Fake feedback test

The training results were shuffled 200 times and the creator was trained on each shuffle. If real feedback taught it something true, it should beat these.

- Real training ranks **1 of 201** (1 is best).
- The untrained weights would rank 1 of 201.
- Error with real training 0.0743. Shuffled: best 0.1172, middle 0.1654, worst 0.2400.

## 5. What got worse

- On 2026-12-29 alone, share of games on 5-6: 60% to 53%.
- On 2026-12-29 alone, average distance from 5-6: 0.40 to 0.53.

## 6. What got better

- Prediction error overall: 0.0979 to 0.0743.
- Prediction error on 2026-12-28: 0.0899 to 0.0634.
- Prediction error on 2026-12-29: 0.1058 to 0.0852.
- Share of games on 5-6, sports fan: 60% to 80%.
- Average distance from 5-6, sports fan: 0.40 to 0.20.
- Share of games on 5-6, entertainment fan: 60% to 80%.
- Average distance from 5-6, entertainment fan: 0.60 to 0.20.
- Share of games on 5-6, current affairs fan: 30% to 40%.
- Share of games on 5-6, all personas: 50% to 67%.
- Average distance from 5-6, all personas: 0.57 to 0.37.
- All three on 5-6 together: 0% to 20%.
- On 2026-12-28 alone, share of games on 5-6: 40% to 80%.
- On 2026-12-28 alone, average distance from 5-6: 0.73 to 0.20.
- On 2026-12-28 alone, all three on 5-6 together: 0% to 40%.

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

