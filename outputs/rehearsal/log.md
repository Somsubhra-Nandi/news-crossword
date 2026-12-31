# Learning log: rehearsal

Written automatically. The aim is 5 or 6 solved words out of 8 for every persona.

| Round | News date | sports_fan | entertainment_fan | current_affairs_fan | Prediction error | Playbook change |
|---|---|---|---|---|---|---|
| 1 | 2026-12-20 | 7 | 6 | 5 | 0.097 | none |
| 2 | 2026-12-21 | 3 | 6 | 6 | 0.132 | none |

Prediction error is the Brier score: 0 is perfect, and always saying 50% gives 0.25. Each round's error was measured with predictions saved before it was played.

## Round 1: 2026-12-20

**How learning changed this puzzle**

- Nothing has been learned yet, so this is the untrained creator's choice.

**Scores**

- sports_fan: 7 of 8 (expected 5.61, 57% chance of 5-6), did not give up
- entertainment_fan: 6 of 8 (expected 5.47, 63% chance of 5-6), did not give up
- current_affairs_fan: 5 of 8 (expected 5.83, 58% chance of 5-6), did not give up
- On target: 2 of 3. Average distance from 5-6: 0.3 words.
- Before play, the chance of all three on target was 21%.

**What surprised the creator**

- current_affairs_fan missed ARATTAI, which had a 72% chance.

**What it learned about difficulty**

- length: +0.00 to -0.50
- headlines rank: +1.00 to +1.44
- sports fan: +0.00 to +0.36
- detail clue: -0.50 to -0.82
- current affairs fan: +0.00 to -0.31
- 6 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- No new change. Playbook changes are turned off; only the weights learn.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| DOOM | familiar | 85%, solved | 97%, solved | 80%, solved |
| MULTAN | detail | 96%, solved | 78%, solved | 78%, solved |
| JAWAN | familiar | 37%, solved | 83%, solved | 40%, missed |
| IRAN | detail | 69%, solved | 65%, solved | 94%, solved |
| ARATTAI | detail | 27%, missed | 26%, missed | 72%, missed |
| ROOT | familiar | 99%, solved | 90%, solved | 93%, solved |
| NITIN | familiar | 85%, solved | 88%, solved | 98%, solved |
| KOHLI | detail | 64%, solved | 19%, missed | 27%, missed |

Run details: seed 20261220, corpus 5321be63794f, playbook version 0, 300 grids and 2348 options in 11.4 s, 26 AI calls, 424551 tokens in, 2154 out, 49.4 s, $0.0119.

## Round 2: 2026-12-21

**How learning changed this puzzle**

- It now expects the sports fan to solve more: 6.4 words instead of 5.7 on the puzzle it would have chosen without learning.
- So it chose 3 detail clues instead of 1, 1 well-known answers instead of 2.

**Scores**

- sports_fan: 3 of 8 (expected 5.85, 60% chance of 5-6), gave up, never tried 6D
- entertainment_fan: 6 of 8 (expected 5.85, 67% chance of 5-6), did not give up
- current_affairs_fan: 6 of 8 (expected 4.88, 54% chance of 5-6), did not give up
- On target: 2 of 3. Average distance from 5-6: 0.7 words.
- Before play, the chance of all three on target was 22%.

**What surprised the creator**

- sports_fan missed ZAREEN, which had a 97% chance.
- sports_fan missed KASHVI, which had a 76% chance.
- sports_fan missed MONACO, which had a 60% chance.

**What it learned about difficulty**

- sports fan: +0.36 to -0.14
- current affairs fan: -0.31 to +0.04
- entertainment fan: +0.01 to +0.18
- detail clue: -0.82 to -0.95
- own topic: +2.04 to +1.93
- 6 smaller weight changes are in the round file.

**The previous change**

- There was none to check.

**What it changes next, and why**

- No new change. Playbook changes are turned off; only the weights learn.

**Every clue: chance before play, then the result**

| Answer | Type | sports_fan | entertainment_fan | current_affairs_fan |
|---|---|---|---|---|
| MUSK | familiar | 98%, solved | 98%, solved | 100%, solved |
| MONACO | familiar | 59%, missed | 89%, solved | 42%, solved |
| STOKES | familiar | 99%, solved | 95%, solved | 91%, solved |
| KASHVI | detail | 74%, missed | 23%, missed | 17%, missed |
| FRIDGE | detail | 38%, missed | 78%, solved | 22%, missed |
| SHANKAR | familiar | 92%, solved | 99%, solved | 80%, solved |
| WIRING | detail | 26%, not attempted | 20%, missed | 59%, solved |
| ZAREEN | familiar | 98%, missed | 84%, solved | 78%, solved |

Run details: seed 20261221, corpus d507992b40b1, playbook version 1, 300 grids and 2400 options in 21.3 s, 64 AI calls, 683497 tokens in, 33638 out, 239.6 s, $0.3370.

