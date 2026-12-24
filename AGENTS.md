> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](README.md).

# Agent handbook (any agent CLI)

This file is the shared rule set for every coding agent that works in this repo. It works for a single agent with no special features: no subagents, no built-in loop or timer, no hosted pages, no agent memory folder. Claude Code also reads [CLAUDE.md](CLAUDE.md); that file adds only Claude-specific parts (orchestrator + subagents). When the two files disagree, this file wins for the shared rules.

Project in one line: Fidetype is a public, Apache-2.0, open-source toolkit for non-invasive brain-computer interfaces (BCI). The owner makes the key decisions. The agent does the work.

## 1. Start here

| Step | Command or file | Why |
|---|---|---|
| 1 | `git branch --show-current` (must be `main`), `git pull` | Work on the latest `main`. |
| 2 | Read [HANDOFF.md](HANDOFF.md), the newest blocks first | Where the last session stopped. Running GPU jobs and frozen folders are listed there. |
| 3 | `node tools/session/start.js` | Prints the HANDOFF head and the last 5 log entries. |
| 4 | Read [wiki/questions/decision-queue.md](wiki/questions/decision-queue.md) | Key decisions that wait for the owner. Do not act on them. |
| 5 | Skim [wiki/questions/autonomous-cycle.md](wiki/questions/autonomous-cycle.md) | The full cycle rules. This file gives the single-agent form. |
| 6 | Read [CLAUDE.md](CLAUDE.md) sections "Layout", "Page conventions" and "Operations" | Wiki layout, page format, ingest / query / lint steps. They apply to every agent. |

## 2. The work cycle (single agent)

```
 Sense -> Pick -> Do -> Critique -> Learn -> Decide -> (next round)
                         | fail
                         +-> back to Do, or log a gap
```

| Step | What you do | Inputs and outputs |
|---|---|---|
| 1. Sense | Read the state. | `wiki/progress/tracker.json`, [open gaps](wiki/questions/open-gaps.md), GPU queue (`tools/gpu_queue/queue.json`, `gpu_queue.py status`), CI (`gh run list`), job logs, free disk, free RAM. |
| 2. Pick | Rank the unblocked items by north-star value ([north star](wiki/questions/north-star.md)). Prefer to finish open items over starting new ones. | Respect the freezes in HANDOFF (no change to code that a running GPU job imports). |
| 3. Do | Do one item. Commit in small steps. | Code, results, docs. |
| 4. Critique | Get an independent review (see below). | `pass`, or `fail` with reasons. A failed result is never reported as done. |
| 5. Learn | Do a records pass (see [Records](#5-records)). | HANDOFF, tracker, log, roadmap, open gaps. |
| 6. Decide | Put each key decision in the decision queue. Continue with work that does not depend on it. | The owner answers when they have time. |

### Independent review without subagents
The reviewer must not see your reasoning. It reviews the diff "cold".

| Option | How |
|---|---|
| A. Fresh session (default) | End the work session. Start a new session of the same CLI. Give it only: the commit range (`git diff <base>..<head>`), the data paths, the pre-registration file and the claims to check. Do not paste your conclusion. |
| B. Second CLI or model | Run another agent CLI or model on the same inputs. This gives the most independent view. |
| C. Docs-only change | No reviewer is needed for a change that touches only docs or wiki text. Code, data and safety work always get a reviewer. |

The reviewer checks:
- each claim against the evidence (numbers, files, commit hashes);
- adherence to the pre-registration (plan before results, no changed criteria, amendments dated before the run);
- bugs (logic, leakage between splits, wrong seeds, wrong units);
- group tests: a pre-registered group effect (per user, day or session) is compared with random groupings of the same sizes, not only with the pooled null.

The reviewer writes its findings to a file (for example `experiments/<id>/results/notes-<date>-review.md`) or to a new open gap. The next work session fixes them.

### Pacing between rounds and sessions
During a live continuous-work session, finish the review and records pass, then start the next unblocked, authorized task without waiting for an owner prompt. If the owner requests one round, end after its records pass. Honor a pause or stop request when it arrives. After the session exits, the owner or a separately configured schedule starts a new session.

In orchestrator mode, keep the next independent roadmap item ready while a worker finishes. When review passes, the orchestrator integrates the reviewed files and assigns the next item as capacity opens. A status question gets a short answer while work continues. Before yielding, check the actual worker and GPU state. If all are idle and an authorized roadmap item is ready, start it in the same turn.

Use the [engineering queue](wiki/progress/engineering-queue.html) or `node tools/progress/engineering-queue.js --next 4` to pick the next independent steps. Pass `--exclude-id ID` or `--exclude-path PATH` for active worker assignments. Check resource limits and current evidence. Give the worker its scope and name its successor in the handoff. The Windows follow-up dispatcher accepts bounded CPU briefs when its reservation and session gates pass.

| Way | Example |
|---|---|
| Owner runs the CLI again | `<agent-cli> "Run one round of the work cycle in AGENTS.md. Stop after the records pass."` |
| Windows Task Scheduler | For explicitly queued CPU work, use the [reserved-worker dispatcher](tools/session/followups.md). Each tick checks one dependency or dispatches one brief. |
| GPU queue tick (every 30 min) | `<cpu-python> -I tools/gpu_queue/gpu_queue.py tick` |

Replace `<agent-cli>` and `<non-interactive-flag>` with the values of your tool. Each round must end in a clean state: work committed and pushed, nothing staged, HANDOFF updated. A usage limit or a machine sleep must lose at most minutes of work.

### How to report
- Across sessions, use the owner's main chat only for conversational orchestration. Delegate routine execution and status checks to workers when available. Workers record results in their assigned files. The orchestrator checks those files directly.
- Keep raw command output, agent transcripts, handoff text and detailed progress in project records. Share them in owner chat only on explicit request. Workers do not send messages to the owner's thread, even if labelled internal.
- Give progress updates only when asked. Answer a status question in a few plain sentences with the takeaway, the next step and any decision the owner needs to make. Continue active work while answering.
- Record the session summary in HANDOFF and `wiki/log.md`. Include commit hashes, completed work, failed reviews, new gaps and decisions awaiting the owner. The owner reads HANDOFF first.
- For ordinary roadmap work, mark the item done once its stated outcome works through the normal entry point, its focused checks and required review pass, and the change is committed. Report hosted CI separately. If CI reveals a failure that affects that outcome, reopen the item. Honor explicit experiment and release gates.
- Main CI may be red by owner decision (D-32, 2026-12-08). Before closing an item, compare the failing jobs with the [known-failure list](wiki/questions/roadmap-standard.md#p18-10-make-main-ci-green-before-release) (gap 518 in [open gaps](wiki/questions/open-gaps.md)). A failure that is not on the list is a new break: fix it or add it to the list. When a done-when needs a check that CI runs and that job is red, record the check as verified locally, not as verified in CI.

### If your CLI supports subagents (orchestrator mode)
Some CLIs can start worker agents (subagents). Claude Code can. OpenAI Codex CLI can too (feature `multi_agent`; tools `spawn_agent`, `send_input`, `wait_agent`, `resume_agent`, `close_agent`; `/subagents` shows the threads). Codex starts workers only when the user or an instruction file asks. This section is that request. A CLI without subagents uses the single-agent cycle above.

| Rule | Detail |
|---|---|
| Roles | The main session is the orchestrator: it plans, delegates, reviews and reports. Workers do the edits, code and commands. |
| Git publisher | The orchestrator alone stages, commits and pushes. Workers leave edits unstaged and identify the files ready for integration. The orchestrator serializes publication with the commit helper `node tools/session/commit.js` ([Repo and git](#repo-and-git)). |
| Load | At most 3-4 workers at once. At most 1 GPU job. Workers use more tokens than one agent. |
| Token use | Default to two active workers on high-value deliverables. They can review each other's work. Assign each diff to one independent reviewer. On a fix, recheck the finding and affected behavior. Reuse passing results for unchanged code. |
| Finishing work | Finish and integrate the current deliverables before opening more. If integration is blocked, record the blocker once and keep a small set of independent tasks moving. Wait for worker completion instead of repeatedly reading unchanged threads. Batch routine records updates. |
| Work priority | Fill available worker slots with independent roadmap deliverables. Use focused checks and the required cold review for each change. Run broader checks when a specific failure or release gate calls for them. |
| Depth lane (D-33) | Keep one agent slot on a depth-phase item ([P19](wiki/questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now)) at all times. Pick other work from items that are not parked. Do not start parked items or add new breadth unless the owner asks or it blocks a release. |
| Full brief | Workers do not see the main session. Give each one: the goal, the files it may touch, the frozen files of any running GPU job, the rule "leave your changes unstaged and report the exact file list" (the orchestrator commits them), and the rules "no secrets" and "no e-mail addresses". |
| Disjoint paths | Assign actionable tasks with disjoint paths to independent workers within the existing resource limits. Two workers never edit the same file at the same time. Parallel edits to the same code conflict. |
| Records | Only one records agent at a time ([Records](#5-records)). |
| Review | Every code change goes to a separate reviewer agent. The reviewer gets the diff, not the author's conclusion. Then the findings go back to the author or to a fix agent. A docs-only change needs no reviewer. |
| Decisions | Key decisions still go to the owner ([decision queue](wiki/questions/decision-queue.md)). |
| Ghost layer lanes (2026-12-19) | P21 Phase 0 work is split into cards in [ghost-layer-work-split.md](wiki/questions/ghost-layer-work-split.md). Claude takes C cards, Codex takes X cards. Stay in your lane's paths. Never edit `src/fidetype/ghost/contract.py`. |

### Switching to Codex
For a follow-up after the foreground yields, the orchestrator can reserve an existing idle direct child. Run `reserve` and `arm` in the owning Codex shell with its inherited `CODEX_THREAD_ID`. The child records consent with `accept` in its own shell. All agents and clients must honor this exclusive reservation. After acceptance only the dispatcher may start, queue or steer work on that child. A reserved worker must run `begin` before work and again before writes or tests. Refuse mixed manual and dispatcher input in one turn. A routine owner question holds new sends while the current worker continues. After checking the briefs still apply, the foreground orchestrator runs `renew`. Use `pause` on an explicit stop or pause request. The orchestrator retains sole Git authority. [Commands and recovery](tools/session/followups.md)

| Step | Action |
|---|---|
| 1 | Make sure the last records pass is pushed and [HANDOFF.md](HANDOFF.md) is current. |
| 2 | `cd <repo>`. Run `codex login` once. |
| 3 | Start `codex` and say: "Read AGENTS.md and HANDOFF.md, then run one round of the work cycle in orchestrator mode." |
| 4 | Before yielding, arm the explicit dependency chain and identify who will record its freeze receipt. A separately configured scheduler can run `followup.py tick` under the same Windows user. |
| 5 | Review its commits with `codex review` or with a fresh session (see [Independent review](#independent-review-without-subagents)). |

## 3. Hard rules

### Repo and git
| Rule | Detail |
|---|---|
| Public repo | Never commit raw recordings, participant data, datasets, model weights, third-party PDFs or code (`references/papers/`, `references/repos/`), secrets, tokens, keys, large binaries or any personal e-mail address. |
| No history rewrite | Never force-push, rebase published commits, amend pushed commits, move refs or use worktrees to get around a refusal. |
| Standing Git permission | The owner authorizes routine Git operations for this project's work, including fetching, fast-forward pulls, scoped commits and normal pushes. The orchestrator can perform these without asking again on each task or in each session. |
| Refused git action | A normal push can race another update. If the remote head is a verified ancestor of the local head, retry the normal fast-forward push. For a permission refusal or unexplained failure, stop and report. Do not bypass a refusal. |
| Commit only your files | Stage by explicit path only. Never `git add -A` or `git add .`. In shared files (docs index, glossary, README tables), stage only your own lines. |
| Private index | The Git publisher commits through a private git index built right before the commit. Use the commit helper (below). The manual recipes are the fallback. |
| Nothing staged | Never leave files staged in the shared index. |
| Licence of upstream code | Meta's Brain2Qwerty code is CC BY-NC 4.0. Write our own implementation; never copy it. |

**Commit helper (default, any shell).** The Git publisher uses it: the orchestrator, or a single CLI agent that works alone. Worker subagents do not run it. They leave their changes unstaged and report the file list.
```
node tools/session/commit.js -F <message-file> -- <path1> <path2>
```

| Step | What the helper does |
|---|---|
| 1. Pull | `git pull --ff-only`. `--no-pull` skips it. `--dry-run` never pulls and checks against the current HEAD. |
| 2. Stage | Builds a fresh private index from HEAD and stages only the listed paths (literal, no globs). A listed folder covers changed and deleted tracked files under it. A new file must be listed by its own path: a folder never adds new files, because they can be another agent's work. With `core.ignorecase=true` it maps each path to its real case. |
| 3. Check | Refuses the commit (exit 2) when the change is empty, touches a path that is not listed, adds a new file that is not listed by its own path, or deletes a file. Name an intended deletion with `--allow-delete <path>`. A rename needs both names listed and `--allow-delete <old name>`. |
| 4. Commit | Strips a BOM, converts CRLF to LF and warns when the message has no co-author trailer. Moves the branch with a compare-and-swap: if another commit lands meanwhile, it rebuilds the index from the new head, so a stale index cannot revert that commit. |
| 5. Sync | Resets the listed paths in the shared index, so nothing stays staged. It waits while `.git/index.lock` is busy. If the reset still fails, it stops with exit 4 and prints the exact `git reset -q -- <paths>` command. |
| 6. Push | Pushes. It retries only when the remote head is an ancestor of the local head. If the remote has commits that the local branch lacks, it stops with exit 3. It changes nothing in the branch, the work tree or the shared index (it only fetches). It never forces. |

The helper strips inherited `GIT_INDEX_FILE`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_PREFIX`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES` and `GIT_NAMESPACE` from every git call, so they cannot redirect the pull, reset or push.

| Problem | Recovery |
|---|---|
| Exit 3 (push refused; the commit stays local, nothing else changed) | Stop the other agents. Run `git pull --rebase`, check the result, then run `git push` or `node tools/session/commit.js --push-only`. Never force-push. `--push-only` pushes existing local commits only when the remote head is an ancestor of the local head; on a diverged branch it also stops with exit 3 and changes nothing. |
| Exit 4, or the helper died between the commit and the sync (crash window) | `git status` shows the listed paths as `MM`: the shared index stages a revert of the new commit. A later plain `git commit` would undo it. Run `git reset -q -- <paths>`, then check `git status`. |

Commit hooks do not run (the helper uses plumbing; the repo has no hooks). The commit is signed when `commit.gpgSign` is true. Tests: `node --test tools/session/test-commit.js`.

If the helper cannot run, use one of the manual recipes below.

**Commit recipe, PowerShell:**
```powershell
git pull
$idx = Join-Path $env:TEMP ("idx-" + [guid]::NewGuid() + ".tmp")
$env:GIT_INDEX_FILE = $idx
git read-tree HEAD
git add -- <path1> <path2>
git diff --cached --stat HEAD          # check: only your paths, no unintended deletions
$msg = Join-Path $env:TEMP "commit-msg.txt"
[IO.File]::WriteAllText($msg, "<subject>`n`n<body>`n`n<your tool's co-author trailer>`n", (New-Object Text.UTF8Encoding $false))
git commit -F $msg
Remove-Item Env:GIT_INDEX_FILE; Remove-Item $idx, $msg
git reset -q -- <path1> <path2>        # sync the shared index for these paths
git push
```

**Commit recipe, bash:**
```bash
git pull
export GIT_INDEX_FILE="$(mktemp -u)"
git read-tree HEAD
git add -- <path1> <path2>
git diff --cached --stat HEAD          # check: only your paths, no unintended deletions
git commit -F <message-file>
rm -f "$GIT_INDEX_FILE"; unset GIT_INDEX_FILE
git reset -q -- <path1> <path2>
git push
```

Why: two agents once mixed their staged files in the shared index, and one commit built from an old private index deleted a package. Build the index fresh, right before the commit.

### GPU, data and experiments
| Rule | Detail |
|---|---|
| 1 GPU job | At most 1 GPU job at a time. Start GPU jobs only through `tools/gpu_queue/` (see its [README](tools/gpu_queue/README.md)). Never launch a GPU script by hand. |
| Approval | A queue job runs only with `"approved": true`. Safety GPU runs need the owner's yes. Non-safety runs may start only if pre-registered, passed critique and run under the queue's resource guards. |
| Running job | Do not edit files that a running GPU job imports. Check: find the job's `command` in `tools/gpu_queue/queue.json`, then `grep -rn "^\s*\(import\|from\)" <launch script and its experiment folder>` and follow the `fidetype.*` modules into `src/`. If in doubt, do not touch `src/` or the job's experiment folder. HANDOFF names the frozen paths. |
| Derived folders | Never write into another experiment's derived folder (`<bci-data>/derived/<other-id>/`). Read only `run.log` and `run.pid` of a running job. |
| Pre-registration | A pre-registered experiment must not change mid-way. An amendment is dated and committed before the run. No changed criteria after results. |
| CPU-only work | Set `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `OMP_NUM_THREADS=1`. An empty `HIP_VISIBLE_DEVICES` does not hide the GPU on this machine. Keep heavy CPU tests off the machine while a GPU job runs. |
| Shared claims (two CLIs) | Claude and Codex share this machine. `claims.py` is `<cpu-python> -I tools/session/claims.py`. **CPU job** longer than about 10 minutes or with more than 1 thread: (1) `claims.py cpu --owner <claude\|codex> --threads N --hours H --ram-gb G --note "<card id>"`; (2) start the job only if the exit code is 0 (any other exit: do not start; wait and try later); (3) `claims.py attach <id> --owner <cli> --pid <job pid>`; (4) `claims.py release <id> --owner <cli>` when it ends. **Task**: before a roadmap or tracker item, `claims.py task <item id> --owner <cli> --hours H`; non-zero exit means another CLI holds it, so pick other work. `claims.py status` lists live claims. Claims end when the pid exits or the time (max 72 h, `renew` to extend) runs out. The owner is the whole CLI, so claims do not separate subagents of one CLI. GPU jobs use the GPU queue, not claims. |
| Long jobs | Run detached, log to a file, checkpoint every few minutes, resume from the latest checkpoint. List check, stop and resume commands in HANDOFF. |
| Data deletion | Never delete data (raw or derived) without the owner's yes. |

### Public wording
| Rule | Detail |
|---|---|
| No internal codes in public text | README, `docs/`, `tutorials/`, the site and package descriptions carry no roadmap codes, gap numbers, experiment ids or config ids. Internal pages (wiki, experiments, HANDOFF, this file) may use them. |
| People | Use "they / them" for people. No personal names or e-mail addresses in commits or files. |
| Paths | No local absolute paths with a user name. Write `C:\Users\<user>\...` or `<bci-data>`. |

### Key decisions: ask the owner, never act alone
Put each one in [the decision queue](wiki/questions/decision-queue.md) with options and a recommendation. Continue other work.

| Kind | Examples |
|---|---|
| Publishing | PyPI, npm, crates.io releases; weights upload; spec tags; public benchmark submissions |
| Money | Any spending (hardware, certificates, cloud) |
| Accounts and secrets | Creating accounts, repos, tokens or secrets |
| Data deletion | Deleting raw or derived data, or meaningful files |
| People | Outreach, ethics, partners, volunteers |
| Direction | Changing the north star or a licence choice |
| Safety GPU runs | Runs that test a safety claim |
| Git history | Force-push or history rewrite |

Automatic (report afterwards): all CPU work, and non-safety GPU runs that are pre-registered, passed critique and run under the resource guards.

## 4. Environment

| Item | Value |
|---|---|
| OS and shell | Windows 11, PowerShell 5.1 (no `&&`; use `;` and `if ($?) { ... }`). Git Bash also exists. |
| CPU Python | `.venv\Scripts\python.exe -I` (repo venv, editable install) |
| GPU Python (torch, ROCm) | `C:\venvs\fidetype-rocm\Scripts\python.exe -I`, only through the GPU queue |
| CPU-only env vars | `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `OMP_NUM_THREADS=1` |
| Package manager | Never run `uv run` or `uv sync`: they rewrite the shared `.venv`. |
| Data | `C:\Users\<user>\bci-data` (a junction to a second disk). `derived\` holds experiment outputs; `derived\gpu-queue\` holds the queue state and logs. Never in git. |
| Tests | Run the tests near your change. CI runs the full suites after the push. Check CI with `gh run list`. |
| Hygiene | `node tools/hygiene/check.js` (tracked-file check) and `node tools/hygiene/wording.js --ci` (public wording) before a commit that touches public files. |

## 5. Records

Only one agent at a time edits the records. Update the tracker and rebuild the dashboard when a task is added or verified complete. Batch the other records in one pass for several tasks.

| Record | File | How to update |
|---|---|---|
| Where we are | [HANDOFF.md](HANDOFF.md) | Add a new dated block at the top ("Update YYYY-MM-DD HH:MM (records R-NN)"): repo head, running jobs with check / stop / resume commands, done items with commit hashes, new gaps, dashboard counts. |
| Tasks and times | `wiki/progress/tracker.json` | Add or update the item: status, start, finish. Then run `node tools/progress/build.js` (regenerates `wiki/progress/index.html`; never edit it by hand). Items that wait for outside people are `externally_blocked`. |
| Roadmap | [wiki/questions/roadmap-standard.md](wiki/questions/roadmap-standard.md) | One section per item, with a "done when". New item = next free number of its phase. |
| Open gaps | [wiki/questions/open-gaps.md](wiki/questions/open-gaps.md) | Each newly found gap gets a row here and a roadmap item. A gap closes only when its "done when" is met and committed. Gaps are never dropped. |
| Decisions | [wiki/questions/decision-queue.md](wiki/questions/decision-queue.md) | `open`, `waiting` or `decided` (with the answer and date). |
| Chronology | `wiki/log.md` | Append `## [YYYY-MM-DD] <ingest\|query\|lint\|setup> \| <title>` plus a few bullets. |
| Wiki index | `wiki/index.md` | One line per new wiki page. |

Agents without a memory folder keep standing knowledge in these records, not in private notes. `node tools/session/snapshot.js` is Claude-specific (it mirrors Claude's memory notes); other agents skip it and run only `node tools/progress/build.js`.

## 6. Writing style

"80% ASD-STE100" (Simplified Technical English): short sentences, active voice, one idea per sentence, simple words with one meaning each, no idioms or filler. Keep exact technical terms. Use a table or a diagram when it explains better than prose. Wiki pages follow the frontmatter and citation rules in [CLAUDE.md](CLAUDE.md#page-conventions).

## 7. Commit trailer

End each commit message with a blank line, then your own tool's co-author trailer (for example `Co-Authored-By: <your tool or model> <its noreply address>`). Do not copy another tool's trailer.
