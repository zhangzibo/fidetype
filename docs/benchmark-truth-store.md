# Benchmark truth store: setup for maintainers

How to set up the private truth store, so that CI can score benchmark pull requests without the test truth ever entering this public repository.

**Status:** Alpha ([status levels](glossary.md#status-levels)). Maintainers only.

The test truth (the true sentences of the test units) must stay secret. It lives in a **private GitHub repository** that only the maintainer can open. The public scoring workflow reads one truth file from it with a **read-only SSH deploy key** of that repository, stored as the GitHub Actions secret `FIDETYPE_TRUTH_DEPLOY_KEY`. Rotate the key every 90 days. When that secret is not set, the workflow uses a **read-only fine-grained token** (secret `FIDETYPE_TRUTH_TOKEN`) as the fallback. Until you do the steps below, CI checks submissions but skips the scoring with a notice ("the truth store is not set up"). The run still passes.

- Submitter guide: [benchmark-pull-requests.md](benchmark-pull-requests.md).
- Workflows: [`benchmark-submission.yml`](../.github/workflows/benchmark-submission.yml), [`benchmark-score.yml`](../.github/workflows/benchmark-score.yml). Code: [`src/fidetype/benchmark/pr.py`](../src/fidetype/benchmark/pr.py).

## How the secret stays away from pull request code

| Part | Event | Secrets | Token | Runs pull request code? |
|---|---|---|---|---|
| Check (`benchmark-submission.yml`) | `pull_request` | none | read-only | It can: a pull request can change this workflow. So nothing trusts its result |
| Scoring (`benchmark-score.yml`, job `score`) | `workflow_run` (after the check) | the read-only deploy key `FIDETYPE_TRUTH_DEPLOY_KEY` (or the fallback token `FIDETYPE_TRUTH_TOKEN`), in **one step only** | read-only | No. GitHub runs it from the default branch. It checks out the default branch and reads the submitted files as data |
| Comment (`benchmark-score.yml`, job `report`) | same run | none | can write comments and labels | No. It runs no project code. It posts the comment file of the `score` job |

The scoring job checks everything again with the code of the default branch, before it reads the truth:

1. The pull request is open, and its head commit is the commit that the check ran on.
2. The pull request has the label `benchmark: score`. Only people with triage or write access can add a label. The job removes the label after each run.
3. The pull request changes only the allowed files of one folder `benchmark/submissions/<track>/<entry>/`.
4. The job reads `submission.json` and `outputs.json` from the pull request head through the GitHub API (not from the check artifact). Every output file must have the SHA-256 and the size that this `outputs.json` gives.
5. The track is not research-only.

After scoring, the job looks for truth text (and the sentence hashes) in the card and in the comment. If it finds any, it publishes nothing and says so. The truth file stays in the temporary folder of the runner. A last step deletes it. It is never uploaded, printed or committed.

## One-time setup

Do these steps on your own GitHub account. Each step is one action in the GitHub web pages or on your computer.

### Step 1: make the private repository

1. On GitHub, select **+** (top right) → **New repository**.
2. Owner: your account. Name: for example `fidetype-truth`.
3. Select **Private**. Do not add a README from a template that holds public text.
4. Select **Create repository**.

### Step 2: put the truth files in it

Do this in a folder **outside** this public repository, so that a truth file can never be committed here by mistake.

```bash
git clone https://github.com/<you>/fidetype-truth.git
cd fidetype-truth
git remote -v          # must show the PRIVATE repository
```

Make one truth file per CI track from your local copy of each dataset. Run the commands in this folder, with the Python environment where `fidetype` is installed:

```bash
python -m fidetype.benchmark truth b2t25-t15    --data <path> --out v0.2/b2t25-t15/truth.jsonl
python -m fidetype.benchmark truth b2t24-t12    --data <path> --out v0.2/b2t24-t12/truth.jsonl
python -m fidetype.benchmark truth willett-hw   --data <path> --out v0.2/willett-hw/truth.jsonl
python -m fidetype.benchmark truth toronto-semg --data <path> --out v0.2/toronto-semg/truth.jsonl
python -m fidetype.benchmark truth kt-semg      --data <path> --out v0.2/kt-semg/truth.jsonl
```

`--data` is the same path as for `verify` ([benchmark tracks](benchmark-tracks.md)). Each command checks every unit against the committed split. Do not add `spanishbcbl-meg` or `emg2qwerty`: they are research-only, and CI does not score them.

```bash
git add v0.2
git commit -m "Truth files of the v0.2 tracks"
git push origin main
```

Both the deploy-key step and its token fallback (`python -m fidetype.benchmark.pr fetch-truth`) read `v0.2/<track>/truth.jsonl` from the private repository's `main` branch.

### Step 3: make a read-only token

1. On GitHub, select your picture (top right) → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Token name: for example `fidetype truth store read`.
3. Expiration: choose a date (for example 90 days). Write the date in your calendar: see [Renew the token or the key](#renew-the-token-or-the-key).
4. Resource owner: your account.
5. Repository access: **Only select repositories** → select `fidetype-truth` only.
6. Permissions → Repository permissions → **Contents: Read-only**. GitHub adds "Metadata: Read-only" itself. Give no other permission.
7. Select **Generate token** and copy the token. GitHub shows it only once. Do not paste it anywhere else.

### Step 4: store two secrets in this public repository

1. In this repository, select **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
2. Name `FIDETYPE_TRUTH_TOKEN`. Secret: the token of step 3. Select **Add secret**.
3. Select **New repository secret** again. Name `FIDETYPE_TRUTH_REPO`. Secret: `<you>/fidetype-truth` (owner and name, no URL). Select **Add secret**.

**Other way: a read-only deploy key.** Instead of steps 3 and 4.2, you can use an SSH deploy key of the private repository. The workflow uses the key when the secret `FIDETYPE_TRUTH_DEPLOY_KEY` is set, and the token otherwise.

```bash
ssh-keygen -t ed25519 -N "" -f truthkey          # in a temporary folder outside this repository
gh repo deploy-key add truthkey.pub --repo <you>/fidetype-truth --title "fidetype CI truth read"   # read-only (no --allow-write)
gh secret set FIDETYPE_TRUTH_DEPLOY_KEY --repo <owner>/<this repository> < truthkey
rm truthkey                                       # keep no local copy of the private key
```

A deploy key gives access to that one repository only, but it does not expire. Rotate it: see [Renew the token or the key](#renew-the-token-or-the-key).

Use **repository** secrets, not environment secrets: the workflow reads repository secrets. GitHub never gives repository secrets to `pull_request` runs from forks, and the check workflow does not ask for them.

### Step 5: make the label

1. In this repository, select **Issues** → **Labels** → **New label**.
2. Name: `benchmark: score` (exactly, with the space). Description: "A maintainer starts the scoring of this submission". Select **Create label**.

### Step 6: check the Actions settings

In **Settings** → **Actions** → **General**:

| Setting | Value |
|---|---|
| Fork pull request workflows from outside collaborators | "Require approval for first-time contributors" (the default) or stricter |
| Workflow permissions | "Read repository contents and packages permissions" (the default). The workflows ask for more themselves, only where they need it |

### Step 7: test the setup

1. Make a submission folder for a track that you have the data for (for example from one of your own local submissions), upload its output files to a public URL, and write `outputs.json` ([submitter guide](benchmark-pull-requests.md)).
2. Open a pull request from a branch with only that folder.
3. Wait for the check **benchmark-submission** to pass. Add the label `benchmark: score`.
4. The workflow **benchmark-score** runs. It posts a comment with the score card and removes the label.
5. Compare the card with a local score: `python -m fidetype.benchmark score <track> <folder> --data <path>`. The numbers must be the same.

## Daily work

| Task | What to do |
|---|---|
| Score a submission | Look at the files of the pull request. Add the label `benchmark: score` |
| Score again after a new commit | Add the label again (the job removed it) |
| Accept an entry | Download the artifact `benchmark-score-card` of the run. Commit its JSON file as `benchmark/results/v0.2/<track>__<entry>.json` (in the pull request or after the merge), and rebuild the board as usual |
| Research-only track | Score it locally with `python -m fidetype.benchmark score`. The board marks it |
| Limit guessing | Every scoring run is a look at the hidden truth (only pooled numbers). Do not score the same submitter again and again in a short time. One scoring per entry per day is a good limit |

## Renew the token or the key

A fine-grained token expires. After it expires, the truth step fails with "HTTP 401" and nothing is scored. To renew:

1. Generate a new token as in step 3.
2. In this repository, open **Settings** → **Secrets and variables** → **Actions** → `FIDETYPE_TRUTH_TOKEN` → **Update**, and paste the new token.
3. Delete the old token in **Developer settings**.

A deploy key does not expire. Rotate it on a fixed schedule (for example every 90 days): make a new key pair, add the new public key, set `FIDETYPE_TRUTH_DEPLOY_KEY` again, then delete the old key in the private repository (**Settings** → **Deploy keys**) and the local private key.

## Turn CI scoring off

Delete the secrets `FIDETYPE_TRUTH_DEPLOY_KEY` and `FIDETYPE_TRUTH_TOKEN`. The scoring workflow then skips with a notice, and the check workflow continues as before. If you think the token or the key leaked, delete the token in **Developer settings** or the deploy key in the private repository first.

## Local test mode

`python -m fidetype.benchmark.pr local <folder> --truth-store <dir>` runs the same checks and the scorer with a local folder in the layout of the private repository. `python -m fidetype.benchmark.pr selftest` runs the whole flow on a fake dataset and a fake truth store. No real truth is in the tests: they make synthetic data.
