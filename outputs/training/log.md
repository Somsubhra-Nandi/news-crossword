# Learning log: official

Written automatically. The aim is 5 or 6 solved words out of 8 for every persona.

| Round | News date | sports_fan | entertainment_fan | current_affairs_fan | Prediction error | What the creator changed |
|---|---|---|---|---|---|---|
| 1 | 2026-12-23 | 7 | 8 | 7 | 0.118 | 10 prediction weights, most of all "always" |
| 2 | 2026-12-24 | 4 | 4 | 4 | 0.142 | 10 prediction weights, most of all "own topic" |
| 3 | 2026-12-25 | 6 | 5 | 5 | 0.102 | 10 prediction weights, most of all "own topic" |
| 4 | 2026-12-26 | 6 | 5 | 7 | 0.122 | 10 prediction weights, most of all "entertainment fan" |
| 5 | 2026-12-27 | 2 | 7 | 5 | 0.124 | 10 prediction weights, most of all "sports fan" |

Prediction error is the Brier score: 0 is perfect, and always saying 50% gives 0.25. Each round's error was measured with predictions saved before it was played.

## Round 1: 2026-12-23

**How learning changed this puzzle**

- Nothing has been learned yet, so this is the untrained creator's choice.

**Scores**

- sports_fan: 7 of 8 (expected 5.52, 62% chance of 5-6), did not give up
- entertainment_fan: 8 of 8 (expected 5.77, 49% chance of 5-6), did not give up
- current_affairs_fan: 7 of 8 (expected 5.66, 57% chance of 5-6), did not give up
- On target: 0 of 3. Average distance from 5-6: 1.3 words.
- Before play, the chance of all three on target was 17%.

**What surprised the creator**

- sports_fan solved VANGA, which had a 27% chance.
- sports_fan solved INDIGO, which had a 38% chance.
- entertainment_fan solved INDIGO, which had a 38% chance.

**What it learned about difficulty**

- always: -1.00 to -0.60
- in headline: +0.50 to +0.87
- headlines rank: +1.00 to +1.22
- no news rank: +1.00 to +1.16
- detail clue: -0.50 to -0.34
- 5 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- It changed 10 of its 10 prediction weights, listed above. The next puzzle is chosen with the new weights.
- Playbook settings stay the same, because playbook changes are turned off.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| VANGA | detail | 41%, solved | 86%, solved | 42%, solved |
| JIGRA | detail | 19%, missed | 73%, solved | 23%, missed |
| OPENAI | familiar | 82%, solved | 83%, solved | 98%, solved |
| SHAMI | detail | 93%, solved | 63%, solved | 72%, solved |
| UREA | familiar | 87%, solved | 88%, solved | 97%, solved |
| ROOT | detail | 96%, solved | 75%, solved | 77%, solved |
| RAJKOT | familiar | 98%, solved | 80%, solved | 80%, solved |
| INDIGO | detail | 35%, solved | 30%, solved | 78%, solved |

Run details: seed 20261223, corpus f1939ec7313b, playbook version 0, 300 grids and 2400 options in 10.3 s, 71 AI calls, 676523 tokens in, 36645 out, 268.4 s, $0.3671.

## Round 2: 2026-12-24

**How learning changed this puzzle**

- It now expects the sports fan to solve more: 6.7 words instead of 5.7 on the puzzle it would have chosen without learning.
- It now expects the entertainment fan to solve more: 6.4 words instead of 5.6 on the puzzle it would have chosen without learning.
- It now expects the current affairs fan to solve more: 6.7 words instead of 5.7 on the puzzle it would have chosen without learning.
- So it chose 5 detail clues instead of 3, 4 answers in a headline instead of 3.

**Scores**

- sports_fan: 4 of 8 (expected 5.91, 49% chance of 5-6), gave up, never tried 8A
- entertainment_fan: 4 of 8 (expected 5.64, 56% chance of 5-6), did not give up
- current_affairs_fan: 4 of 8 (expected 6.0, 55% chance of 5-6), did not give up
- On target: 0 of 3. Average distance from 5-6: 1.0 words.
- Before play, the chance of all three on target was 15%.

**What surprised the creator**

- current_affairs_fan missed QAZI, which had a 84% chance.
- sports_fan missed QAZI, which had a 83% chance.
- current_affairs_fan missed SUHANA, which had a 64% chance.

**What it learned about difficulty**

- own topic: +2.03 to +2.53
- headlines rank: +1.22 to +1.61
- detail clue: -0.34 to -0.70
- always: -0.60 to -0.92
- letters shown: +3.12 to +2.87
- 5 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- It changed 10 of its 10 prediction weights, listed above. The next puzzle is chosen with the new weights.
- Playbook settings stay the same, because playbook changes are turned off.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| SIPAARA | familiar | 86%, solved | 98%, solved | 88%, solved |
| BEDI | familiar | 89%, solved | 46%, missed | 47%, missed |
| DRESSAGE | detail | 85%, solved | 39%, missed | 43%, missed |
| AKHILESH | familiar | 97%, solved | 98%, solved | 100%, solved |
| KHARE | detail | 60%, missed | 55%, missed | 92%, solved |
| ADANI | detail | 35%, missed | 37%, missed | 86%, solved |
| QAZI | detail | 79%, missed | 97%, solved | 81%, missed |
| SUHANA | detail | 61%, not attempted | 93%, solved | 64%, missed |

Run details: seed 20261224, corpus 176b0f4766ce, playbook version 1, 300 grids and 2400 options in 25.3 s, 67 AI calls, 661075 tokens in, 33483 out, 251.5 s, $0.3358.

## Round 3: 2026-12-25

**How learning changed this puzzle**

- It now expects the sports fan to solve more: 6.1 words instead of 5.7 on the puzzle it would have chosen without learning.
- It now expects the entertainment fan to solve more: 5.8 words instead of 5.3 on the puzzle it would have chosen without learning.
- It now expects the current affairs fan to solve more: 5.9 words instead of 5.6 on the puzzle it would have chosen without learning.
- So it chose 3 detail clues instead of 4, 1 answer in a headline instead of 2, 5 well-known answers instead of 3.

**Scores**

- sports_fan: 6 of 8 (expected 6.04, 64% chance of 5-6), did not give up
- entertainment_fan: 5 of 8 (expected 5.47, 72% chance of 5-6), did not give up
- current_affairs_fan: 5 of 8 (expected 5.49, 68% chance of 5-6), did not give up
- On target: 3 of 3. Average distance from 5-6: 0.0 words.
- Before play, the chance of all three on target was 32%.

**What surprised the creator**

- sports_fan missed LAVANI, which had a 97% chance.
- sports_fan solved SUHANA, which had a 17% chance.

**What it learned about difficulty**

- own topic: +2.53 to +2.83
- letters shown: +2.87 to +2.59
- detail clue: -0.70 to -0.55
- always: -0.92 to -1.05
- in headline: +0.76 to +0.85
- 5 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- It changed 10 of its 10 prediction weights, listed above. The next puzzle is chosen with the new weights.
- Playbook settings stay the same, because playbook changes are turned off.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| SEBI | familiar | 94%, solved | 93%, solved | 99%, solved |
| BENONI | detail | 80%, solved | 25%, missed | 23%, missed |
| AYODHYA | familiar | 97%, solved | 97%, solved | 100%, solved |
| EMERY | familiar | 100%, solved | 96%, solved | 96%, solved |
| SUHANA | detail | 26%, solved | 81%, solved | 23%, missed |
| ERIGAISI | familiar | 88%, solved | 38%, missed | 41%, missed |
| LAVANI | familiar | 95%, missed | 99%, solved | 93%, solved |
| NAIROBI | detail | 23%, missed | 18%, missed | 75%, solved |

Run details: seed 20261225, corpus d3d7fed553d4, playbook version 2, 300 grids and 2400 options in 24.7 s, 66 AI calls, 702047 tokens in, 34826 out, 254.5 s, $0.3597.

## Round 4: 2026-12-26

**How learning changed this puzzle**

- It now expects the sports fan to solve more: 5.9 words instead of 5.3 on the puzzle it would have chosen without learning.
- It now expects the entertainment fan to solve more: 5.7 words instead of 5.1 on the puzzle it would have chosen without learning.
- It now expects the current affairs fan to solve more: 5.9 words instead of 5.5 on the puzzle it would have chosen without learning.
- So it chose 4 detail clues instead of 5, 2 sports answers instead of 3, 3 entertainment answers instead of 2.

**Scores**

- sports_fan: 6 of 8 (expected 5.19, 64% chance of 5-6), did not give up
- entertainment_fan: 5 of 8 (expected 5.73, 63% chance of 5-6), did not give up
- current_affairs_fan: 7 of 8 (expected 5.42, 77% chance of 5-6), did not give up
- On target: 2 of 3. Average distance from 5-6: 0.3 words.
- Before play, the chance of all three on target was 31%.

**What surprised the creator**

- sports_fan solved DOOM, which had a 18% chance.
- current_affairs_fan solved DOOM, which had a 26% chance.
- current_affairs_fan solved TAPE, which had a 26% chance.

**What it learned about difficulty**

- entertainment fan: -0.02 to -0.23
- current affairs fan: -0.11 to +0.08
- own topic: +2.83 to +2.97
- letters shown: +2.59 to +2.48
- detail clue: -0.55 to -0.45
- 5 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- It changed 10 of its 10 prediction weights, listed above. The next puzzle is chosen with the new weights.
- Playbook settings stay the same, because playbook changes are turned off.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| DHARMAN | detail | 18%, missed | 83%, solved | 20%, missed |
| HYPERLOOP | familiar | 91%, solved | 92%, solved | 99%, solved |
| TAPE | detail | 87%, solved | 27%, missed | 26%, solved |
| PANAJI | detail | 33%, missed | 30%, missed | 86%, solved |
| SALMAN | familiar | 95%, solved | 100%, solved | 96%, solved |
| UREA | familiar | 69%, solved | 66%, missed | 96%, solved |
| DOOM | detail | 27%, solved | 86%, solved | 24%, solved |
| SIRAJ | familiar | 99%, solved | 90%, solved | 94%, solved |

Run details: seed 20261226, corpus d96c737732a5, playbook version 3, 300 grids and 2400 options in 26.4 s, 63 AI calls, 723443 tokens in, 35943 out, 258.8 s, $0.3733.

## Round 5: 2026-12-27

**How learning changed this puzzle**

- It now expects the sports fan to solve more: 6.4 words instead of 5.7 on the puzzle it would have chosen without learning.
- It now expects the entertainment fan to solve more: 5.8 words instead of 5.3 on the puzzle it would have chosen without learning.
- It now expects the current affairs fan to solve more: 6.2 words instead of 5.5 on the puzzle it would have chosen without learning.
- So it chose 4 detail clues instead of 5, 2 answers in a headline instead of 5, 6 well-known answers instead of 3, 3 entertainment answers instead of 2, 2 current affairs answers instead of 3.

**Scores**

- sports_fan: 2 of 8 (expected 5.4, 58% chance of 5-6), gave up, never tried 3D, 5A, 6D
- entertainment_fan: 7 of 8 (expected 5.76, 65% chance of 5-6), did not give up
- current_affairs_fan: 5 of 8 (expected 5.69, 64% chance of 5-6), did not give up
- On target: 1 of 3. Average distance from 5-6: 1.3 words.
- Before play, the chance of all three on target was 24%.

**What surprised the creator**

- sports_fan missed RICHA, which had a 89% chance.
- entertainment_fan solved NISHAD, which had a 30% chance.

**What it learned about difficulty**

- sports fan: +0.16 to -0.07
- always: -0.99 to -1.19
- detail clue: -0.45 to -0.27
- no news rank: +1.12 to +1.27
- entertainment fan: -0.23 to -0.08
- 5 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- It changed 10 of its 10 prediction weights, listed above. The next puzzle is chosen with the new weights.
- Playbook settings stay the same, because playbook changes are turned off.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| SUHANA | detail | 47%, missed | 92%, solved | 46%, missed |
| ANAHAT | familiar | 100%, solved | 96%, solved | 97%, solved |
| ALMORA | familiar | 65%, not attempted | 56%, solved | 97%, solved |
| RICHA | familiar | 91%, missed | 25%, missed | 39%, missed |
| NISHAD | detail | 41%, not attempted | 32%, solved | 92%, solved |
| DAGGER | detail | 73%, not attempted | 98%, solved | 76%, solved |
| TIGERS | familiar | 100%, solved | 92%, solved | 95%, solved |
| SHREYA | detail | 24%, missed | 85%, solved | 26%, missed |

Run details: seed 20261227, corpus 56605ef3c8d8, playbook version 4, 300 grids and 2400 options in 25.1 s, 69 AI calls, 745129 tokens in, 32452 out, 241.3 s, $0.3383.

