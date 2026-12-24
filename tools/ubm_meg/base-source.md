# P19-10 - Base checkpoint provenance

2026-12-24 - Public metadata check for the [prospective MEG protocol](protocol.md).
Use Meta's [Base release](https://huggingface.co/facebook/universal-brain-base/tree/821039809dcd3560e2524cf76dc14017cc3c4e32)
at revision `821039809dcd3560e2524cf76dc14017cc3c4e32` for both files.
The [model card](https://huggingface.co/facebook/universal-brain-base/blob/821039809dcd3560e2524cf76dc14017cc3c4e32/README.md)
describes subset pretraining. The paper's Large results do not apply.

| File | Bytes | SHA-256 |
|---|---:|---|
| [model.safetensors](https://huggingface.co/facebook/universal-brain-base/blob/821039809dcd3560e2524cf76dc14017cc3c4e32/model.safetensors) | 521,567,528 | `43ff00ec3aa96ea2756def8be94512de01d24df99c53ed02903253e7ef3aad83` |
| [config.json](https://huggingface.co/facebook/universal-brain-base/raw/821039809dcd3560e2524cf76dc14017cc3c4e32/config.json) | 56,728 | `e60b67f7346927e7e781cdba48a7d1071793f8095f23703b0cd9bbc25a21b8fb` |

In the [revision API](https://huggingface.co/api/models/facebook/universal-brain-base/revision/821039809dcd3560e2524cf76dc14017cc3c4e32?blobs=true),
check `sha` and both `siblings` entries. The weight digest is the published
`lfs.sha256`. Hashing the raw config bytes also
reproduced Git blob `5b9c2b51aa11017b39d18b470b15cecd698dbecc`.
Both local files matched the sizes and SHA-256 digests above on December 24.
The files are under the private data root in `derived/p19-10/universal-brain-base/<revision>/`.
Verify both files again before loading. No model was loaded for this check.

**MEG compatibility.** The config's `feature_specs` match [study.py](study.py)
at 306 x 1,600 samples and 306 x 8 positions. Use original recordings at
the [processor](https://github.com/facebookresearch/universal-brain/blob/8bb91c7dfe6336eb3839436aee4568d4b9bad0ed/universal_brain/processor.py)
input. Its 200 Hz output retains frequencies up to 75 Hz. The 100 Hz cache
cannot supply that bandwidth. Eight seconds at 0.5 seconds per patch imply
16 patches per sensor and 4,896 tokens of width 768. Confirm channel-major
order and token shape in the approved pilot. Check effective single-thread
execution first because the released MEG extractor declares `mne_cpus=-1`.

**Proposed code pin.** [Universal Brain 0.1.1](https://github.com/facebookresearch/universal-brain/blob/8bb91c7dfe6336eb3839436aee4568d4b9bad0ed/pyproject.toml)
at `8bb91c7dfe6336eb3839436aee4568d4b9bad0ed` requires Python 3.12+
and NeuralTrain, NeuralSet, NeuralFetch and NeuralBench 0.5.0. Use the same
verified release folder with `device="meg"` for processor and
[encoder](https://github.com/facebookresearch/universal-brain/blob/8bb91c7dfe6336eb3839436aee4568d4b9bad0ed/universal_brain/checkpoints.py).
This wrapper returns tokens by default and has no `representation` keyword.
Lock remaining dependencies before freeze.

**Terms and limits.** Code is [MIT](https://github.com/facebookresearch/universal-brain/blob/8bb91c7dfe6336eb3839436aee4568d4b9bad0ed/LICENSE).
The card assigns [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
to the weights. Keep attribution and noncommercial research scope. The card
does not establish SpanishBCBL exclusion from pretraining. Downstream holdout
alone cannot establish that a person was unseen by Base.
