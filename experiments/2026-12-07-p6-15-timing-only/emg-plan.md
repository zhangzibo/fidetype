# Remaining oracle-timed EMG decoders

Prospective software extension, 2026-12-07. The comparison and uncertainty rule in [plan.md](plan.md) apply. Freeze and independently review both stages and publish this plan before measuring any held-out recording.

For KT-sEMG use the benchmark split for all runs and segments. Fit the reference shrinkage LDA (0.1) on every recognized training key after per-run scaling. Infer the UTC offset from the key log, start time and actual sample count. Use the adapter's clipped windows and replace the continuous 32-channel recording before cutting windows. Score recognized keys inside registered test bursts and cluster by run.

For Toronto use the original RHD prep, exclusions, sample counters, lags, filtering, session scaling, 700-sample windows and recording order. Generate the timing trace before the filters. Rebuild the registered recording and composed-sentence split, including its per-character press identifiers. Use the shipped CNN trainer and split function in each arm. Keep seeds, augmentation, validation choice, early stopping and centered test crop. For cross-session use the T1 fit; for session-calibrated use the T1 plus first T2 recording fit on the later T2 press pool; for cross-subject use the four participant-held-out fits. The metric is top-1 key accuracy at the presses of the registered test sentences, counting repeated placements as in their composition. Cluster by participant. This does not score the language model or the guard. Check identical times, labels, recording order and press allocation in both arms before comparison.

Report each diagnostic through the v0.2 scorer on a new local card. Bind the local paired counts to the track split digest, decoder, regime, and exact submission manifest, outputs and controls. The scorer checks cluster sizes against the scored truth and computes the published aggregate and ambiguity flag. The diagnostic is independent of the historical policy result. Preserve historical cards, and keep samples, text, press IDs, predictions, paired cluster counts and intermediate trainer files private. The synchronous MEG and row-column EEG diagnostics have standalone cards because the public asynchronous MEG and image-retrieval cards use different decoders.

From this experiment directory, after the registration gate, use the following commands with one CPU thread and both GPU masks set to `-1`. The Toronto fit needs CPU PyTorch and sufficient private storage for two window caches and model fits. For Toronto add `--sentences <registered-corpus> --work <private-scratch>` to the first command. For KT and emg2qwerty omit both options. Each invocation uses one submission. Use a new card output path.

The local evidence includes one digest over the scored labels, their unit IDs and their group assignments. The producer forms it from the actual ordered keys in each burst, prompt or composed sentence. The scorer reconstructs it from the reference text it scores. Reordering input rows preserves the digest. Moving labels between units or changing a label prevents a card. The digest and cluster counts stay in the local evidence file.

```sh
python -I emg_card.py --submission <submission> --data <raw-root> --out <private-evidence.json>
python -I -m fidetype.benchmark score <track> <submission> --truth <private-truth.jsonl> --timing-evidence <private-evidence.json> --out <new-card.json>
```
