# News Crossword Engine

Take-home assignment for dubdub (AI Engineer Intern, Content Engine).

**Deadline:** Sunday, 3 January 2027, 11:59 PM IST.

The full assignment brief is in `docs/`, and the official sample and checker are in `starter/`. If this file and the assignment brief disagree, the brief wins. Tell me about the conflict before proceeding.

The system has two independent agents. The **creator** turns a single day's news into a crossword. The **player** solves the puzzle as three independent personas. The creator improves itself using only real gameplay feedback, without any human changes between learning rounds.

The goal is difficulty calibration, not maximising correct answers: each persona should solve 5 or 6 of the 8 words.

## How to work with me

- I am on Windows and use PowerShell. Give me PowerShell-compatible commands when explaining how to run the project.
- I must demonstrate the system live and explain every part on a call. Prefer simple, readable code over clever code and unnecessary abstractions.
- Explain technical terms in plain words the first time you use them.
- Build only what the current prompt asks for. Do not add unrequested features, frameworks, dependencies or files. Suggest optional improvements in one line instead.
- Ask before adding any dependency beyond the explicitly approved stack.
- After each implementation step, run the relevant tests, show their real output, and explain in a few lines what you built and why.
- Never invent results, sources, guesses, benchmarks or test outputs. If something fails or performs poorly, say so.
- Do not implement unrelated changes or silently change the architecture during a development step.

## Hard rules from the assignment

- A 9×9 grid containing exactly 8 unique answers.
- Every answer is 3–9 letters long and contains only uppercase A–Z.
- All 8 words are connected through intersections; unused cells are represented by `#`.
- Every maximal horizontal or vertical run of two or more touching letters must correspond to exactly one of the eight listed words. Do not create stray cells, accidental words or disconnected islands.
- Use standard crossword numbering and correct across/down directions and 1-based start coordinates.
- Every clue and answer must be grounded in news published on that puzzle's date, with a real source URL and sufficient supporting evidence.
- Each source's `published_date` must equal the puzzle's `news_date`.
- A clue must not contain its answer, including when punctuation and spacing are removed as in the official checker.
- The supported topics are `sports`, `entertainment`, `current_affairs`, and `other`.
- Every submitted puzzle must pass the official checker: `python starter/check_puzzle.py <file>`.
- Never modify either file in `starter/`. Do not weaken the checker or bypass its errors.
- Exactly one official training puzzle per round, three personas play it, and one command runs all five rounds automatically.
- The target is 5–6 correct answers for every persona. Seven or eight is too easy; zero through four is too hard.

### Player personas

| Persona ID | Full articles | Everything else | Gives up after |
| --- | --- | --- | --- |
| `sports_fan` | Sports | Headlines only | 3 consecutive misses |
| `entertainment_fan` | Entertainment | Headlines only | 4 consecutive misses |
| `current_affairs_fan` | Current affairs (politics, business, tech) | Headlines only | 6 consecutive misses |

All three play the same crossword, independently.

## Fairness and experimental integrity

Never violate these rules to obtain better scores.

1. The creator knows the solutions during construction. During gameplay, the referee privately holds the answer key. The player must never receive the solved grid, unrevealed answers, creator notes, clue-to-article mappings, assessor rankings or private metadata.
2. The player implementation, instructions, LLM model and model settings are fixed across all official training and evaluation rounds. Only the allowed news, visible game state and persona configuration change as required.
3. Each persona starts a new independent session for each puzzle. No memory survives between puzzles or leaks between personas.
4. The player tries to solve as many words as possible. Never tell it about the 5–6 target, the requested difficulty, predicted probabilities or how to optimise the evaluation score.
5. The creator does not trial drafts on the player, run repeated games to select a favourable puzzle or choose a puzzle after seeing its actual score. Generate and select one puzzle before official gameplay.
6. The clue assessor is a fixed creator-side quality and feature-extraction utility, not a second gameplay agent. It must not update model weights or playbook settings. Only real official training plays may update them.
7. Freeze the trained creator before accessing evaluation-date news. Do not fetch, open, print or inspect held-out news during development. No learning, prompt edits or settings changes based on held-out results. Both the original ("before") and the trained ("after") creator must be frozen before any final-date news is seen, must use identical news corpora, and must never learn from their results there.
8. Start from a plain, sensible topic-balanced policy, not the anticipated best headline/deep-article split. Do not intentionally cripple the baseline or hardcode the answer to the learning problem.
9. Do not cherry-pick dates, reruns, personas or puzzle results. Report every official run outcome, including failures.
10. Human playtests, debugging fixtures and assessment calls do not enter the official learning dataset.

## News dates (IST)

| Use | Dates |
| --- | --- |
| Building and debugging | 20, 21, 22 December 2026 |
| Official five learning rounds | 23, 24, 25, 26, 27 December 2026 |
| Final submission puzzles | 28, 29 and 31 December 2026 |
| Not used; stay locked | 30 December 2026 and 2 January 2027 |

The submission date is 1 January 2027; therefore, the 31 December puzzle satisfies the day-before-submission requirement. It was 2 January until the evening of 1 January; the reason is in docs/design.md, "The third date changed".

Today's development corpus and official training corpus are distinct. The final dates remain held out until the creator is frozen. The before/after comparison uses only the three final dates.

### Rehearsal and restarts

- Run the full loop on 20 and 21 December first, using the saved 20 December clues. Official training starts only when that rehearsal works.
- Each date's clue set is made once, saved, and reused for restarts and for the before/after test. Freeze the clue-writing prompts before the first official clue set is made.
- If code, prompts or settings change after official round 1 begins, discard that run, restart from round 1 with the original playbook, and record the restart and its reason in the log. The loop's own automatic playbook updates do not count as such a change.

## Technology choices

- Python 3.11+.
- Standard library wherever practical; `pytest` for tests.
- Centralised LLM provider interface with configurable models and structured request/response validation.
- Models: `claude-sonnet-5-6` only for picking answers and writing clues; `claude-haiku-5-5` for the clue check, the fact check, the player and picking a playbook change from a menu made by code (tested, and turned off for official training). Haiku runs with thinking off. Sonnet 5.6 cannot turn thinking off, so it runs at low effort.
- Cost: the whole project stays under $5, and one day's creator run stops at $0.50. Send clues in batches and cache repeated article text. Make each date's clue set only once. The before and after versions share it on each final date. Use mocked replies for all testing and debugging. Ask me before any real AI run, and show the running project total after each one.
- Free News API (freenewsapi.ai) behind a small news-provider interface. The free plan allows 3,000 requests a month and 2 per second, and shows articles 24 hours late.
- Local JSON or other simple standard-library persistence for playbooks, logs, cached metadata and puzzles.
- API keys in `.env` or shell environment only; never commit `.env`. Provide `.env.example` containing placeholder names, not secrets.
- Track tokens and latency where provider responses support them. Do not invent estimated usage if the data is missing.
- No RAG, vector databases, agent frameworks, Docker, Streamlit or cloud deployment.
- CLI first. A small optional static playable page may be considered only after the required engine, official runs and deliverables are complete and I approve it.

## Public repository privacy

The repository will be public.

- Never write my Windows username, absolute local paths, API credentials, tokens or private account identifiers into code, logs, configuration, outputs or commits.
- Use relative paths and portable configuration.
- Ignore `.env`, raw cached news, private debug transcripts and temporary data in Git.
- Do not commit full article bodies or other third-party content unless redistribution is permitted.
- Include only the required puzzle sources, outputs and safe evidence necessary to reproduce or understand the submission.
- Check staged files for secrets and private information before any commit.

## Implementation order

1. Deterministic grid construction, referee, player-rule enforcement and official JSON writer, with tests.
2. Configuration and news provider/caching using only development dates.
3. Candidate extraction, clue generation and three-context blind assessment.
4. LLM persona player with answer isolation and fixed allowed-news context.
5. Initial difficulty prediction, bounded grid selection simulation and real-game integration.
6. Automatic playbook and prediction-model updates, per-round logging and one-command training.
7. Frozen baseline vs trained evaluation and shuffled-feedback diagnostic.
8. Final three puzzles, checker verification, README and one-page report.
9. Optional playable demonstration if time and approval permit.

This sequence is guidance, not an instruction to implement every phase in one response. Complete the current requested step and verify it before moving on.

### What to read before each step

The detailed design is in docs/design.md. Before starting a step, read the sections listed for it, plus "Acceptance tests" and "Project layout" for every step that writes code. Rules there are as binding as the rules here.

| Step | Sections of docs/design.md to read first |
| --- | --- |
| 1 | Configuration and extensibility; Creator Agent §5 (Construct and select the crossword); Player Agent and game referee; Submission deliverables |
| 2 | Configuration and extensibility; News ingestion |
| 3 | Creator Agent §1 (Candidate extraction), §2 (Clue generation), §3 (Three-context blind clue assessment) |
| 4 | Configuration and extensibility; Player Agent and game referee |
| 5 | Creator Agent §4 (Predict persona-specific difficulty), §5 (Construct and select the crossword); Player Agent and game referee |
| 6 | Self-improvement loop, including Allowed policy actions and Improvement log; Creator Agent §4 |
| 7 | Proving the improvement is real; Self-improvement loop |
| 8 | Submission deliverables; Proving the improvement is real |
| 9 | Enjoyability and limitations; Submission deliverables |
