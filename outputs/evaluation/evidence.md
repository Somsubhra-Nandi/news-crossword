# Extra checks on the before/after test

Written automatically from saved files. Prediction error is the Brier score: lower is better. "Before" is the starting weights and "after" is the weights after round 5.

The submitted creator is always the one after round 5. No other round is chosen because of anything here.

The simple rules further down were fitted only on the five training rounds. Each predicts the share of training tries that were solved in the same group, and nothing else. As in the creator's own training, a clue tried n times counts as one try. A group that never came up in training would get the one fixed chance, but every possible group did come up, so this is never needed:

| Rule | Group | Predicted chance | Training tries |
|---|---|---|---|
| One fixed chance | every try | 69% | 125 |
| Own topic only | own topic | 96% | 41 |
| Own topic only | other topic | 54% | 84 |
| Headlines rank only (first or not) | guessed first from headlines | 96% | 52 |
| Headlines rank only (first or not) | not guessed first from headlines | 48% | 73 |
| Own topic and headlines rank | own topic, guessed first from headlines | 100% | 17 |
| Own topic and headlines rank | own topic, not guessed first from headlines | 93% | 24 |
| Own topic and headlines rank | other topic, guessed first from headlines | 94% | 35 |
| Own topic and headlines rank | other topic, not guessed first from headlines | 23% | 49 |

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

### Against simple rules

Prediction error on the same tries, best first. If a simple rule is above the trained creator, the rule predicted better.

| Who predicts | Together | 2026-12-28 | 2026-12-29 |
|---|---|---|---|
| **The creator after training** | 0.0743 | 0.0634 | 0.0852 |
| Own topic and headlines rank | 0.0780 | 0.0592 | 0.0968 |
| The creator before training | 0.0979 | 0.0899 | 0.1058 |
| Headlines rank only (first or not) | 0.1268 | 0.1099 | 0.1437 |
| Own topic only | 0.1595 | 0.1586 | 0.1604 |
| One fixed chance | 0.1820 | 0.1778 | 0.1863 |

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

## 2026-12-31

**repeat: the checks were fixed before this day's news was seen**

### Prediction error after each round

| Weights | 2026-12-31 |
|---|---|
| Start | 0.0903 |
| Round 1 | 0.0909 |
| Round 2 | 0.0743 |
| Round 3 | 0.0714 |
| Round 4 | 0.0720 |
| Round 5 | 0.0715 |

### Against simple rules

Prediction error on the same tries, best first. If a simple rule is above the trained creator, the rule predicted better.

| Who predicts | 2026-12-31 |
|---|---|
| **The creator after training** | 0.0715 |
| Own topic and headlines rank | 0.0767 |
| The creator before training | 0.0903 |
| Headlines rank only (first or not) | 0.1372 |
| Own topic only | 0.1661 |
| One fixed chance | 0.1960 |

### Undoing one learned weight at a time

Each row puts one weight back to its starting value and keeps the others as trained. Weights work together, so the changes do not add up to the whole improvement.

| Weight put back | Start | Trained | Error | Change in error |
|---|---|---|---|---|
| own_topic | 2.00 | 2.93 | 0.0830 | worse by 0.0115 |
| headlines_rank | 1.00 | 1.78 | 0.0776 | worse by 0.0061 |
| letters_shown | 3.00 | 2.59 | 0.0727 | worse by 0.0012 |
| no_news_rank | 1.00 | 1.27 | 0.0727 | worse by 0.0011 |
| always | -1.00 | -1.19 | 0.0723 | worse by 0.0008 |
| in_headline | 0.50 | 0.70 | 0.0720 | worse by 0.0005 |
| current_affairs_fan | 0.00 | -0.04 | 0.0717 | worse by 0.0002 |
| sports_fan | 0.00 | -0.07 | 0.0714 | better by 0.0001 |
| entertainment_fan | 0.00 | -0.08 | 0.0714 | better by 0.0002 |
| detail_clue | -0.50 | -0.27 | 0.0711 | better by 0.0004 |

### Where the predictions got better or worse

| Tries | Number | Solved | Before | After | Change in error |
|---|---|---|---|---|---|
| First tries | 237 | 73% | 0.0879 | 0.0690 | better by 0.0189 |
| Retries | 10 | 20% | 0.2029 | 0.1871 | better by 0.0158 |
| Own topic | 79 | 99% | 0.0545 | 0.0239 | better by 0.0306 |
| Other topics | 168 | 58% | 0.1081 | 0.0954 | better by 0.0128 |
| Headlines rank 1 | 119 | 97% | 0.0405 | 0.0281 | better by 0.0124 |
| Headlines rank 2 or lower, or not guessed | 128 | 47% | 0.1405 | 0.1154 | better by 0.0251 |

### First games only, and each day

Game 1 is the official game, so it leaves out the repeats.

| Games | Error before | after | On 5-6 before | after | Distance before | after | All three on 5-6 before | after |
|---|---|---|---|---|---|---|---|---|
| First games only | 0.1072 | 0.0904 | 2 of 3 | 2 of 3 | 0.67 | 1.33 | 0 of 1 | 0 of 1 |
