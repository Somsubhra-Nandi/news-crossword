# Extra checks on the before/after test

Written automatically from saved files. Prediction error is the Brier score: lower is better. "Before" is the starting weights and "after" is the weights after round 5.

The submitted creator is always the one after round 5. No other round is chosen because of anything here.

## 2026-12-28 and 2026-12-29

**exploratory: checked after seeing the results**

### Prediction error after each round

| Weights | Together | 2026-12-28 | 2026-12-29 |
|---|---|---|---|
| Start | 0.0979 | 0.0899 | 0.1058 |
| Round 1 | 0.0854 | 0.0732 | 0.0975 |
| Round 2 | 0.0787 | 0.0658 | 0.0915 |
| Round 3 | 0.0765 | 0.0649 | 0.0881 |
| Round 4 | 0.0730 | 0.0647 | 0.0813 |
| Round 5 | 0.0743 | 0.0634 | 0.0852 |

### Undoing one learned weight at a time

Each row puts one weight back to its starting value and keeps the others as trained. Weights work together, so the changes do not add up to the whole improvement.

| Weight put back | Start | Trained | Error | Change in error |
|---|---|---|---|---|
| own_topic | 2.00 | 2.93 | 0.0855 | worse by 0.0112 |
| headlines_rank | 1.00 | 1.78 | 0.0842 | worse by 0.0099 |
| detail_clue | -0.50 | -0.27 | 0.0769 | worse by 0.0026 |
| in_headline | 0.50 | 0.70 | 0.0759 | worse by 0.0017 |
| no_news_rank | 1.00 | 1.27 | 0.0756 | worse by 0.0013 |
| letters_shown | 3.00 | 2.59 | 0.0745 | worse by 0.0002 |
| entertainment_fan | 0.00 | -0.08 | 0.0743 | same |
| current_affairs_fan | 0.00 | -0.04 | 0.0741 | better by 0.0002 |
| sports_fan | 0.00 | -0.07 | 0.0740 | better by 0.0003 |
| always | -1.00 | -1.19 | 0.0729 | better by 0.0014 |

### Where the predictions got better or worse

| Tries | Number | Solved | Before | After | Change in error |
|---|---|---|---|---|---|
| First tries | 480 | 77% | 0.0930 | 0.0692 | better by 0.0239 |
| Retries | 29 | 31% | 0.2317 | 0.2255 | better by 0.0062 |
| Own topic | 160 | 100% | 0.0419 | 0.0109 | better by 0.0310 |
| Other topics | 349 | 62% | 0.1259 | 0.1060 | better by 0.0199 |
| Headlines rank 1 | 255 | 98% | 0.0429 | 0.0202 | better by 0.0227 |
| Headlines rank 2 or lower, or not guessed | 254 | 50% | 0.1602 | 0.1356 | better by 0.0246 |

### First games only, and each day

Game 1 is the official game, so it leaves out the repeats.

| Games | Error before | after | On 5-6 before | after | Distance before | after | All three on 5-6 before | after |
|---|---|---|---|---|---|---|---|---|
| First games only | 0.0980 | 0.0769 | 2 of 6 | 5 of 6 | 0.83 | 0.17 | 0 of 2 | 1 of 2 |
| 2026-12-28, all games | 0.0899 | 0.0634 | 6 of 15 | 12 of 15 | 0.73 | 0.20 | 0 of 5 | 2 of 5 |
| 2026-12-28, first games only | 0.0922 | 0.0700 | 1 of 3 | 3 of 3 | 1.00 | 0.00 | 0 of 1 | 1 of 1 |
| 2026-12-29, all games | 0.1058 | 0.0852 | 9 of 15 | 8 of 15 | 0.40 | 0.53 | 0 of 5 | 0 of 5 |
| 2026-12-29, first games only | 0.1038 | 0.0837 | 1 of 3 | 2 of 3 | 0.67 | 0.33 | 0 of 1 | 0 of 1 |
