# P19-09 stall check: why F1c training stalled (CPU, train and dev only)

Run 2026-12-11, CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`), no GPU job. Diagnostic, **not pre-registered**. No test recording was read. Owner decision [D-37](../../wiki/questions/decision-queue.md) asked for this cheap check before the GPU front end.

Data: Gaddy & Klein silent-speech EMG (Zenodo 4064409, CC BY 4.0). Attribution: Gaddy, D. & Klein, D. (2020), "Digital Voicing of Silent Speech", EMNLP 2020. One speaker.

Scripts: [stall_check.py](stall_check.py) (overfit and medium runs), [twin_dtw_check.py](twin_dtw_check.py) (time-course check). Outputs (numbers only): `<bci-data>/derived/2026-12-11-gaddy-emg-path/stall-check/`.

## Short answer

**Main cause: the long recordings.** With recordings of all lengths in the batches (up to 54 s; 10 % are longer than 14 s), the F1c model stays on the phoneme-prior plateau: its PER equals the PER with time-shuffled input. With only the recordings of at most 8 s, the same model leaves the plateau after 5-6 epochs and then reads the time course. The step-2 regularisation (dropout 0.2 and time masking from epoch 1) is a second, smaller cause: it delays the escape by about 2x. The input scale, the labels, the CTC lengths, the session affine and the capacity are not the cause.

Fix: a **length curriculum** in the GPU runner ([gpu_frontend.py](gpu_frontend.py)): epochs 1-10 use only the recordings with at most 800 frames (8 s), then all recordings. Less regularisation: dropout 0.1, time masking from epoch 5. Tests: [test_gpu_frontend.py](test_gpu_frontend.py). The step-2 code and pre-registration are unchanged; the changes are disclosed in the step-3 pre-registration draft ([preregistration-step3.md](preregistration-step3.md), section 6).

```
                 all lengths in batches          only recordings <= 8 s
F1c, no dropout  dev PER 0.71 = shuffled 0.71    dev PER 0.53 vs shuffled 0.82
                 (12 epochs, 8,038 items)        (10 epochs, 5,024 items)
```

## 1. Checks of the data

| Check | Result | Verdict |
|---|---|---|
| Labels against recordings: correlation of feature frames with target symbols per recording | 0.979-0.984 in each group (train nonparallel, silent, voiced; dev) | labels belong to their recordings |
| CTC length: 25 Hz output frames per target symbol | median 2.24 (dev), 2.27-2.60 (train); minimum 1.52; 0 infeasible items | tight but feasible |
| Feature scale after the per-session normalisation (400 recordings) | column std 0.98-1.00; 99.9th percentile of abs(z) 4.3; maximum 16.3; share of abs(z) > 10: 3e-6 | no scale problem |
| Values near log(1e-6) | only in column "mean of x_low" (a linear column, a natural negative value), not a log floor | no floor problem |
| Sentence time course in the features: DTW of a silent train recording against its voiced twin, a same-day length-matched other sentence, and the twin reversed in time (60 pairs) | twin cost lower than the other sentence in 88 % (TD 40), 93 % (all 112), 90 % (STFT 72); lower than the reversed twin in 97 % | the frames carry the sentence's time course |

## 2. Overfit test: 16 silent train recordings (at most 6 s), full batch, 500 steps

| Variant | Steps to PER 0 on the same items | Final blank share |
|---|---|---|
| base (step-2 settings: lr 1.5e-3, dropout 0.2, masking) | about 200 | 0.47 |
| no dropout, no masking | about 100 | 0.54 |
| lr 3e-4 / lr 5e-3 | about 75 / 100 | 0.00 / 0.00 |
| 50 Hz output (one stride-2 conv) | about 125 | 0.00 |
| session affine frozen | about 100 | 0.55 |
| **labels shuffled between items** | about 125 | 0.00 |
| **frames shuffled in time** | about 125 | 0.54 |

Every variant memorises 16 recordings, also with wrong labels and with shuffled frames. So the loss, the targets and the gradients work. But this test cannot show time-course learning: the model memorises recordings from their per-recording statistics.

## 3. Medium runs: training subset, held-out PER and the time-shuffled control

Model F1c, AdamW, warm-up 50 steps, then a constant lr 1.5e-3. Held-out: other training recordings without a twin in the subset (M, L2) or the dev split (F, L1). "Shuffled" = held-out PER with the frames of each recording in a fixed random order.

| Run | Training items | Lengths | Settings | Epochs | Held-out PER | Shuffled | Reading |
|---|---|---|---|---|---|---|---|
| M2 | 1,500 | at most 8 s | no dropout | 13 / 30 | 0.592 / 0.552 | 0.821 / 0.880 | leaves the plateau at epoch 11-12 (then overfits) |
| M1 | 1,500 | at most 8 s | step-2 regularisation | 22 / 30 | 0.629 / 0.524 | 0.770 / 0.794 | leaves the plateau about 2x later |
| M3 | 1,500 | at most 8 s | no dropout, 50 Hz | 29 | 0.725 | 0.789 | stays near the plateau |
| **L2** | 1,500 | **all (to 54 s)** | no dropout | 12 | 0.704 | 0.709 | **plateau** |
| **F** | all 8,038 | **all** | no dropout | 12 | dev 0.717 | 0.713 | **plateau** (as the step-2 run: dev 0.70 after 60 epochs) |
| **L1** | 5,024 | **at most 8 s** | no dropout | 7 / 10 | dev 0.591 / **0.533** | 0.742 / 0.821 | **leaves the plateau at epoch 5-6** |

L2 against M2 (the same 1,500-item budget, the same settings) and F against L1 (the full data, dev held-out) isolate the recording length. The dev split itself holds long recordings (up to 29 s), so a model trained on short recordings also reads long ones.

## 4. Other causes: ruled out or minor

| Possible cause | Evidence | Verdict |
|---|---|---|
| Input normalisation or scale | section 1 | not the cause |
| Label or alignment errors | section 1; the model learns the time course once the long items are gone | not the cause |
| CTC length (too few frames, blank collapse) | 0 infeasible items; 25 Hz learns, 50 Hz learns slower here | not the cause; keep 25 Hz |
| Learning rate | 3e-4 to 5e-3 all fit the overfit test; the plateau with long items shows at lr 1.5e-3 and in the step-2 cosine run | not the main cause (not swept at full scale) |
| Capacity or steps | 16 recordings memorised in 100 steps; full data: 12 epochs (about 2,400 steps) on the plateau, while 5,024 short items leave it in about 600 steps | not the cause |
| Regularisation (dropout 0.2, masking from epoch 1) | M1 against M2 | minor cause: about 2x slower |

> **Our take:** CTC from scratch must first find a rough alignment. On a 20-50 s recording with 200-600 target symbols, the alignment is much harder to find, and these batches dominate the gradient (sorting by length puts them together). A short-first curriculum is a common CTC practice in speech recognition. We did not test other remedies (for example cutting long recordings at pauses).

## 5. Limits

- One speaker, one seed per run, no confidence intervals. The medium runs share the item draw (seed 0).
- The held-out sets of M and L2 are training recordings (not dev); twins of training items are removed.
- The PER curves fluctuate by 2-5 points between epochs; we read trends, not single values.
- These runs used dev for diagnosis. Dev stays the selection set of step 3; the test split was not touched.
- The 50 Hz result (M3) holds for the conv-only F1c. The Transformer front end may behave differently; we keep 25 Hz.

## 6. Rerun

```
set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
set T=<bci-data>\derived\gaddy-emg\targets-v2.jsonl
set D=<bci-data>\derived\2026-12-11-gaddy-emg-path\stall-check
<torch-python> -I experiments\2026-12-11-gaddy-emg-path\stall_check.py --targets %T% --out %D%\A --variants nodrop,base,lr3e-4,lr5e-3 --steps 500
<torch-python> -I experiments\2026-12-11-gaddy-emg-path\stall_check.py --targets %T% --out %D%\B --variants stride2,shuflab,shufin,noaffine --steps 500
<torch-python> -I experiments\2026-12-11-gaddy-emg-path\stall_check.py --targets %T% --out %D%\M1 --variants base --medium 30 --n-items 1500 --n-held 200 --mode any --max-frames 800
(M2: --variants nodrop; M3: --variants stride2; L2: --variants nodrop --medium 20 --max-frames 6000 --threads 6)
<torch-python> -I experiments\2026-12-11-gaddy-emg-path\stall_check.py --targets %T% --out %D%\F1 --variants nodrop --medium 12 --all-train-dev --max-frames 100000 --threads 5
<torch-python> -I experiments\2026-12-11-gaddy-emg-path\stall_check.py --targets %T% --out %D%\L1 --variants nodrop --medium 10 --all-train-dev --max-frames 800 --threads 6
.venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\twin_dtw_check.py --targets %T% --out %D%\twin-dtw.json
```

`<torch-python>` = `C:\venvs\fidetype-rocm\Scripts\python.exe` with the CPU variables above. The run F1 was made before `--all-train-dev` honoured `--max-frames` (it used all items); the rerun line gives the same item set.
