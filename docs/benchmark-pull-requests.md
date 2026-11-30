# Submit a benchmark result by pull request

How to send a benchmark result as a pull request, so that CI scores it against the hidden test truth and posts the score card.

**Status:** Alpha ([status levels](glossary.md#status-levels))

You give the manifest and a pointer to your output files. CI checks the files, a maintainer starts the scoring, and CI posts the score card on the pull request. Your decoded text never enters git, and you never see the test truth.

- Format of the submission: [benchmark-submission.md](benchmark-submission.md) (manifest, `units.jsonl`, controls, unit keys).
- Code: [`src/fidetype/benchmark/pr.py`](../src/fidetype/benchmark/pr.py). Workflows: [`benchmark-submission.yml`](../.github/workflows/benchmark-submission.yml) (checks) and [`benchmark-score.yml`](../.github/workflows/benchmark-score.yml) (scoring).
- Tests: [`tests/test_benchmark_pr.py`](../tests/test_benchmark_pr.py) (fake dataset and fake truth only).
- For maintainers: [benchmark-truth-store.md](benchmark-truth-store.md) (setup of the private truth store).

## The flow

```
your outputs (units.jsonl, controls) -> upload to a public https URL
pull request: benchmark/submissions/<track>/<entry>/submission.json + outputs.json
  -> CI check (no secrets): folder rules, download, SHA-256, format check
  -> a maintainer adds the label "benchmark: score"
  -> CI scoring (default-branch code only): check again, read the truth, score, leak check
  -> comment with the score card on the pull request; card JSON as a run artifact
  -> a maintainer adds the card to benchmark/results/v0.2/ and merges
```

## Which tracks CI scores

| Tracks | Scored by |
|---|---|
| `b2t25-t15`, `b2t24-t12`, `willett-hw`, `toronto-semg`, `kt-semg` (CC0 or CC BY data) | CI, after a maintainer adds the label |
| `spanishbcbl-meg`, `emg2qwerty` (research-only data) | A maintainer, on a local copy of the data. CI checks the format and then says "research-only track" |

## Step 1: make and check the submission

Make the submission folder as in [benchmark-submission.md](benchmark-submission.md). Check it without data:

```bash
python -m fidetype.benchmark check <track> my-entry/
```

The check must pass, and the controls must be complete. If you have the dataset, you can also score it yourself first (`python -m fidetype.benchmark score ...`).

## Step 2: upload the output files

Upload the output files to a public `https://` URL that gives the raw file: for example a GitHub release asset of your own repository, Zenodo, OSF or Hugging Face. Do not put them in the pull request.

| Output file | Content | Instead, as a zip of NTS streams |
|---|---|---|
| `units.jsonl` | One row per scored unit | `streams.zip` |
| `controls/shuffled.jsonl` | The time-shuffled control | `controls/shuffled.zip` |
| `controls/zeros.jsonl` | The all-zero (null) control | `controls/zeros.zip` |

A zip holds only `<unit key>.jsonl` files at the top level (no folders, no other files). Limits: 64 MiB for one output file, 256 MiB for all, 4 MiB for one zip member, 50 000 members.

## Step 3: write `outputs.json`

```json
{
 "schema": "fidetype.benchmark.outputs/0.1",
 "files": {
  "units.jsonl":             {"url": "https://example.org/my-entry/units.jsonl",    "sha256": "<64 hex>", "bytes": 123456},
  "controls/shuffled.jsonl": {"url": "https://example.org/my-entry/shuffled.jsonl", "sha256": "<64 hex>", "bytes": 120001},
  "controls/zeros.jsonl":    {"url": "https://example.org/my-entry/zeros.jsonl",    "sha256": "<64 hex>", "bytes": 98765}
 }
}
```

| Key | Rule |
|---|---|
| `url` | `https://` only, a public host name, no user name or password, port 443 |
| `sha256` | SHA-256 of the file, 64 lower-case hex characters (`sha256sum units.jsonl`) |
| `bytes` | Exact size of the file in bytes |
| `notes` | Optional text |

Do not change a file after you open the pull request. If you must change it, upload a new file and update `outputs.json` in a new commit.

## Step 4: open the pull request

Add one folder, and nothing else:

```
benchmark/submissions/<track>/<entry>/
  submission.json      the manifest
  outputs.json         the pointer of step 3
  training_data.json   optional: only if submission.json has "training_data": {"file": "training_data.json"}
  README.md            optional: plain text about the entry
```

| Rule | Why |
|---|---|
| One entry folder per pull request | One score card per run |
| Only the four file names above. No code, no `units.jsonl`, no other files | CI never runs submitted code, and decoded text stays out of git |
| `<entry>` is lower case: `decoder__policy`, for example `my-gru__crc` | It becomes the card name `<track>__<entry>.json` |
| Size limits: `submission.json` 64 KiB, `outputs.json` 16 KiB, `training_data.json` 1 MiB, `README.md` 64 KiB | The files are small data files |

The check workflow runs on the pull request. If it fails, read its log: it gives the rule that failed.

## Step 5: wait for the score

A maintainer looks at the pull request and adds the label `benchmark: score`. The scoring workflow then posts a comment with the score card text. It removes the label after each run, so every new score needs a maintainer again. A maintainer adds the card to [`benchmark/results/v0.2/`](../benchmark/results/v0.2/) when the entry is accepted, and the board shows it.

The card gives pooled numbers only (CER, eWPM, safe WPM, wrong-commit, controls, confidence intervals). It gives no per-unit result and no text.

## Test locally

You can run the same checks and the same scorer on your disk. You need a folder with the layout of the truth store (`v0.2/<track>/truth.jsonl`, made with `python -m fidetype.benchmark truth`):

```bash
python -m fidetype.benchmark truth <track> --data <path> --out my-store/v0.2/<track>/truth.jsonl   # local file: never commit it
python -m fidetype.benchmark.pr local benchmark/submissions/<track>/<entry> --truth-store my-store --outputs-dir my-outputs
```

`--outputs-dir` holds the output files with the names of `outputs.json`. Without it, the command downloads them from the URLs. The command writes `pr-score/comment.md` and the card in `pr-score/card/`.

To see the whole flow without any dataset, run the self-test. It makes a fake dataset, a fake truth store and a sample submission in a temporary folder:

```bash
python -m fidetype.benchmark.pr selftest
```
