# Recall rehearsal

Use fictional inputs only. These exercises generate the documents, assistant
edits, notifications and signals. They do not measure memory or validate a
detector. The program uses no camera, screen capture, network or session files.
Keep the window open. Closing it loses the exercise.

From the repository root, run one of these commands with the project Python.

```sh
python -I -B apps/ghost-recall/app.py --simulate --seed 42
python -I -B apps/ghost-recall/app.py --pilot
python -I -B apps/ghost-recall/app.py --practice c
python -I -B apps/ghost-recall/app.py --practice c --real-time
```

The default simulation compares four views of the same generated hour. The
scripted operator keeps one target used in search and five other moments.
This deliberately exercises a successful search. The scripted responses copy
only details available in review or search. Coverage counts targets selected
by the system. Recall accuracy scores the responses separately. The size
estimate counts serialized records in memory. Actual session storage is zero.

The pilot simulation uses eight different material sets and two rows of a
Latin square. It quizzes only the assigned arm each day. It compares coverage
on the same eight days, with 100 time shifts and two paired sign-flip tests
with Holm adjustment. The bootstrap intervals describe simulated sessions.

## Interactive practice

Choose **a** for all 360 moments, **b** for gaze dwell, **c** for confidence-
weighted synthetic signals or **r** for random selection. Use F8 to keep up
to 24 moments while writing in the lower box. Every selected list includes
these keeps. Escape stops the exercise. Stop for discomfort, a privacy concern
or a leaked target list. Do not use the exercise for workplace or school
emotion monitoring.

Practice runs the full 60 minutes. By default it skips only the waits before
review and the quiz. With `--real-time`, return to the same window and press
Start 2–4 hours after the session ends for review and 20–28 hours after the
session ends for the quiz. Missing either start window ends practice unscored.
Review and free recall each last five minutes. Cued recall shows elapsed time.
Search allows 120 seconds per question, including model time. Seven judgments
are sampled for a blind manual check after the quiz.

## Local model

The default is a deterministic simulation stub. It selects representative
lines, matches search words and checks literal quantities. For a local model
pass `--model MODULE` with a trusted, installed, offline Python module.
Its `complete(task, prompt, payload)` runs in this process. Use a module that
neither logs inputs nor sends them elsewhere. The app cannot enforce this
inside a plugin.

| Task | Input fields | Required return value |
|---|---|---|
| `summary` | `records`, all 360 text records | List of 24 strings, displayed at up to 160 characters each |
| `search` | `query`, `records` for the selected arm | List of up to five zero-based indices into those records |
| `judge` | `phase`, `question`, `title`, `reference`, `response` after the quiz | Exactly `CORRECT` or `INCORRECT` |

The score formula, synthetic calibration labels, judge rubric and handling
of overflow are rehearsal choices. They require review before any study.
