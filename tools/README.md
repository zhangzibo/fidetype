> **Project internals: maintainer and research tools. Not needed to use Fidetype.** To use Fidetype, start at the [README](../README.md).

# Tools

Each folder holds the scripts for one maintenance job. Run Python tools with the project environment (`.venv/Scripts/python.exe -I` on Windows, `.venv/bin/python -I` elsewhere) from the repository root. Run Node tools with `node` from the repository root. A folder README, where one exists, has the full usage.

| Folder | What it does | How to run |
|---|---|---|
| [api_snapshot/](api_snapshot/) | Checks the public API of the Python, TypeScript and Rust SDKs against committed snapshots | `python -I tools/api_snapshot/check.py` (build `sdk/typescript` first) |
| [benchmark/](benchmark/) | Maintainer scripts for the benchmark: build splits and baselines, update committed score cards, rehearse and check submission PRs | `python -I tools/benchmark/<script>.py --help` |
| [ci/](ci/) | CI check: replays a public EMG recording over LSL through `fidetype live` and validates the output | `python tools/ci/kt_lsl_replay.py --cache DIR --work DIR` |
| [commit_extent_preview/](commit_extent_preview/) | Design vectors and a test for the "counted" commit extent of the reference consumer | `python -I -m pytest -q tools/commit_extent_preview` |
| [conformance/](conformance/) | Makes the certification evidence for our own entries in `spec/conformance/certified.json` | `python -I tools/conformance/certify.py` |
| [data/](data/) | Preprocesses the SpanishBCBL MEG subjects into the local block cache | `python tools/data/preprocess_spanishbcbl.py [--subjects S25,S3] [--workers 3]` |
| [dco/](dco/) | Checks the DCO sign-off of a pull request (metadata only) | `python3 -I -B tools/dco/check.py` (CI job `dco`) |
| [drawio/](drawio/) | Local draw.io viewer (Apache-2.0) and the builder of the offline diagram page | `node tools/drawio/build.js` |
| [env/](env/) | Sets up and audits the local GPU (ROCm) environment; GPU smoke test | `python tools/env/gpu_smoke.py`; `tools/env/setup_rocm.ps1` |
| [f3_outcomes/](f3_outcomes/) | Coverage labels for future cross-body transfer plans, from registered decisions only | Library module (no command line); test: `python -I -m pytest -q tools/f3_outcomes` |
| [gpu_queue/](gpu_queue/) | Runs approved GPU jobs one at a time, with pause and crash-restart rules | See [gpu_queue/README.md](gpu_queue/README.md) |
| [hygiene/](hygiene/) | Repository checks: files that must not be public, home paths, links, internal codes in public pages | `node tools/hygiene/check.js --ci` |
| [installer/](installer/) | Builds and checks the Windows and Unix installers and their optional components | `tools/installer/build_windows.ps1`; see `installer.yml` |
| [live_view/](live_view/) | Local web page that shows a running GPU training job (127.0.0.1 only) | See [live_view/README.md](live_view/README.md) |
| [maturity/](maturity/) | Checks the maturity assessments against their evidence | `python tools/maturity/evidence.py --check` |
| [notice_bound/](notice_bound/) | Fixed-sample audit of spontaneous error noticing | Library module (no command line); test: `python -I -m pytest -q tools/notice_bound` |
| [packaging/](packaging/) | Offline audit of SDK package build outputs; release candidate builds | See [packaging/README.md](packaging/README.md) |
| [pretrained/](pretrained/) | Exports released decoder weights and uploads them to Hugging Face, then checks the upload | `python -I tools/pretrained/hf_upload.py --help` |
| [progress/](progress/) | Task dashboard, open-roadmap page and experiments index, all generated from repository files | `node tools/progress/build.js` (see [progress/README.md](progress/README.md)) |
| [proto/](proto/) | Generates the JSON Schema from the protobuf files and checks parity with the SDK verdicts | `python tools/proto/parity.py`; `python tools/proto/gen_jsonschema.py --check` |
| [rental/](rental/) | Recipe and speed test for renting one GPU machine for a ready plan | See [rental/README.md](rental/README.md) |
| [semconv/](semconv/) | Semantic-convention registry: generator and agreement check | `python tools/semconv/semconv.py [--check]` |
| [session/](session/) | Session continuity: resume summary, memory mirror, commit helper for parallel agents | `node tools/session/start.js`; see [session/README.md](session/README.md) |
| [site/](site/) | Builds the static project site and the SDK reference pages | `node tools/site/build.js --out _site` |
| [spec/](spec/) | Fills the generated tables of the spec reference and checks prose, proto and semconv agree | `python tools/spec/specdocs.py [--check]` |
| [trust_core/](trust_core/) | Golden vectors for the Rust trust core, from the Python reference | `python tools/trust_core/make_vectors.py [--check]` |
| [typecheck/](typecheck/) | Compares the package's mypy diagnostics with the reviewed list | `python -I -S -B tools/typecheck/check.py CHECKER_DIR` |

The single file [serve.js](serve.js) is a local static server for the wiki: `node tools/serve.js` (optional `PORT`).

## Tests inside tools/

`pyproject.toml` sets `testpaths = ["tests"]`, so a plain `pytest` run does not collect the `test_*.py` files in this folder. CI runs only some of them, by path:

| Runs in CI | Where |
|---|---|
| `api_snapshot/test_check.py` | `tests.yml` |
| `maturity/test_evidence.py` | `maturity-evidence.yml` |
| `packaging/` (both test files) | `sdk-candidates.yml` |
| `typecheck/test_check.py` | `tests.yml` |
| `site/test_verify_sdk_preview.py` | `.github/actions/build-sdk-site` (used by `sdk-reference-preview.yml`) |
| `hygiene/test-home-paths.js`, `session/test-commit.js` | `tests.yml` (`node --test`) |

The other test files in `benchmark/`, `commit_extent_preview/`, `dco/`, `env/`, `f3_outcomes/`, `hygiene/` (`test-wording.js`), `installer/`, `notice_bound/`, `pretrained/`, `progress/`, `rental/`, `session/` (Python) and `site/` (the other Python and `test-*.js` files) do not run in CI. Run them by path, for example `python -I -m pytest -q tools/benchmark` or `node tools/progress/test-fragments.js`. Some tool modules are also tested from `tests/` (for example `gpu_queue`, `live_view`, `trust_core` and several `benchmark/add_*.py` scripts).
