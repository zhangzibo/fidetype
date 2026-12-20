> **Project internals: tools for the task-tracking dashboard. Not needed to use Fidetype.**

# Progress dashboard tools

- `build.js`: merges tracker fragments, then builds `wiki/progress/index.html` from `wiki/progress/tracker.json`. Run `node tools/progress/build.js`. Never edit `index.html` by hand. It also runs the two generators below.
- `roadmap_now.js`: writes `wiki/questions/roadmap-now.md`, the open tracker items (in progress, to do, externally blocked, parked) with links into `roadmap-standard.md`. Run alone: `node tools/progress/roadmap_now.js`.
- `experiments_index.js`: writes `experiments/INDEX.md`, one table of every experiment folder (status, headline, citations). It only reads the experiment folders. Run alone: `node tools/progress/experiments_index.js`; `--check` exits 1 if the file is out of date.
- `fragments.js`: the fragment merge (also usable alone: `node tools/progress/fragments.js [--dry-run]`).
- `test-fragments.js`: self-check of the merge. Run `node tools/progress/test-fragments.js`. It uses temporary copies only.

When the current priority changes, update `focus` in `tracker.json` before rebuilding. Use one or two short sentences for the latest result and next step. The category bars update from task status and milestone.

Set the optional task field `review_ready` to the JSON boolean `true` when an in-progress item is ready for review. Clear it when further work is needed. The dashboard shows the marked items out of all tasks with status `in_progress`. Expand the count to see their IDs, titles and the link to [owner review notes](../../wiki/progress/owner-review.md).

For each open task, set `work_type` from its remaining requirements. Use `engineering` for software, tests and technical experiments, `outside` for an owner, partner, reviewer or resource needed from outside the team, `mixed` when engineering and outside action are both needed, and `other` for internal writing, planning or coordination. Revisit the label when a dependency changes. A missing or unknown label displays as Unclassified. The open segments include externally blocked tasks.

Rebuild the dashboard with `node tools/progress/build.js` each time you complete an item or add a task ID. Include the refreshed HTML with the tracker update.

### Last 24 hours

The static page shows a snapshot of the working tracker after the fragment merge. The window starts 24 elapsed hours before build time. It excludes the start instant and includes the end instant. The page shows the build machine's local date, time and timezone. The HTML `time` element stores the exact UTC instant. Opening the page later preserves that snapshot.

- **Tasks finished** counts recorded finishes. A task must be `done` and its `finished_at` must fall within the window. A backfilled task uses its recorded finish time. Missing, date-only and invalid times are excluded. Timestamps marked approximate retain that precision. Explicit offsets take precedence. Legacy date-times without an offset use the tracker's documented UTC−8.
- **Tasks added** counts current task IDs absent from the last first-parent Git snapshot at or before the cutoff, using committer time. This includes uncommitted additions and externally blocked tasks. If the tracker first entered Git during the window, all current IDs count. A never-versioned tracker or insufficient local history makes additions unavailable. A shallow clone can supply additions if it reaches the cutoff.

**Steps done in committed batches** appears in a separate collapsed list when at least one step qualifies. Steps never change task totals, bars or parent status. The optional top-level `completed_batches` field in the tracker takes this form.

```json
{
  "completed_batches": [
    {
      "commit": "a1b2c3d4",
      "finished_at": "2026-12-16T10:30:00-08:00",
      "steps": [
        { "parent": "P1-01", "title": "Check frame timestamps", "status": "done" }
      ]
    }
  ]
}
```

Use the work commit's full hash or a unique prefix of at least seven hex digits. The commit must be reachable from local HEAD by build time. Missing history can hide steps. The batch finish uses the same time rules as task finishes. Each step needs an existing parent task ID, a nonblank title and status `done`. The list groups steps by commit and counts each commit, parent and trimmed title combination once.

Each category bar and the overall bar give every task equal width. The percentage is the number done divided by all tasks in the bar. Light blue shows recorded finishes in the last 24 hours. Dark blue shows all other completions, including undated ones. The remaining colors show open tasks by work type. The shared key gives overall counts. Hover over a segment or read a bar's accessible value for its counts.

For a repeatable build, set `PROGRESS_NOW` to an ISO timestamp with a UTC offset and use a working tracker from that time. A checkout whose HEAD is newer than that time shows additions as unavailable. Run `node tools/progress/test-rolling.js` for the focused checks.

## Tracker fragments: one file per agent, no edit clashes

Several agents may run at the same time. If each one edits `tracker.json` by text, the edits clash. Instead, each agent writes **its own fragment file**:

```
wiki/progress/fragments/<task-id>.json
```

`node tools/progress/build.js` merges all fragments into `tracker.json`, then moves them to `wiki/progress/fragments/archive/<date>/`. After the merge, `tracker.json` is the source of truth again. Commit `tracker.json` and `index.html`. The archive folder is local only: it is git-ignored since R-24 (2026-11-15), because `tracker.json` already holds the merged result and the build never reads the archive.

### Fragment format

One JSON object. `id` is required. All other keys are optional task fields (the same fields as in `tracker.json`).

```json
{
  "id": "M4-01",
  "milestone": "M4",
  "title": "Causal decoder with look-ahead",
  "status": "done",
  "started_at": "2026-11-13T20:00:00-08:00",
  "finished_at": "2026-11-13T23:10:00-08:00",
  "approx_times": true,
  "notes": "Full notes text (this replaces the old notes).",
  "agent_runs": [
    {"label": "M4-01 GPU training", "duration_s": 11234.5, "tokens": 250000, "tool_uses": 140}
  ],
  "_tracker_updated": "2026-11-13T23:15:00-08:00"
}
```

### Merge rules
| Rule | Detail |
|---|---|
| Fragment wins | Each task field in the fragment replaces the tracker value. Fields not in the fragment stay. `notes` is replaced, not appended: copy the old text if you want to keep it. |
| New task | If `id` is not in the tracker, the fragment must give `milestone` (an existing milestone) and `title`. Defaults: `todo`, no times, no runs, empty notes. The task goes after the last task of its milestone. |
| Agent runs | Run key = `run_key` if set, else `label`. A run with a known key replaces the old run (so a `null` placeholder with the same label gets filled). A new key is appended. Use `run_key` if two runs have the same label. |
| Meta keys | Keys that start with `_` are not task fields. `_tracker_updated` moves the tracker's `updated` time forward (never back). |
| Order | Fragments are applied in file-name order. For several updates to one task, use `<task-id>.json`, `<task-id>.2.json`, ... |
| Idempotent | The same fragment merged twice gives the same file. No fragments = no change. |
| Safe | A bad fragment (bad JSON, unknown status or milestone, run without label) stops the merge with a clear message. Nothing is written and no fragment is moved. |
| Minimal diff | Only the changed task objects (and `updated`) change in the file text. All other lines stay byte for byte. Before it writes, the merge parses the new text and checks that it equals the expected result. |
| Lock | `fragments/.merge.lock` stops two merges at the same time (a lock older than 60 s counts as stale). |

Valid `status` values: `done`, `in_progress`, `todo`, `blocked`, `externally_blocked`, `parked`. `parked` marks deferred breadth (owner decision D-33). Parked tasks are not countable, never late and not in the engineering queue.

Set `PROGRESS_NO_MERGE=1` to build the page without a merge.
