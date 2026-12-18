> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-20: a second person or data set for the face-EMG path (data check)

Date 2026-12-18. Roadmap item [P19-20](../../wiki/questions/roadmap-standard.md#p19-20-second-person-or-second-dataset-for-the-emg-path) (gap 541). Web search and host pages only; nothing downloaded.

| Candidate | People | Licence | Access | Fit to our pipeline | Verdict |
|---|---|---|---|---|---|
| [CSL-EMG_Array](https://www.uni-bremen.de/en/csl/research/silent-speech-communication/csl-emg-array-corpus) (Diener, Roustay Vishkasougheh, Schultz; Uni Bremen) | 8 speakers, 12 sessions (8 audible, 4 silent: training audible, evaluation silent); about 9.7 h; NumPy files + JSON metadata | **CC BY 4.0** (host page) | 8.8 GB; the download link is sent **by e-mail** after a form | 4 × 8 + 1 × 8 array (40 channels) against Gaddy's 8 channels: our F1g front end does not take this input. A new front end must be trained (GPU) | **Usable**, after two owner steps |
| [Emulated-Inc mirror on Hugging Face](https://huggingface.co/datasets/Emulated-Inc/silent-speech-emg-decoding) | 1 | CC BY 4.0 | open | byte copy of Gaddy Zenodo 4064409 | not new data |
| [EMG-UKA Trial Corpus (Kaggle mirror)](https://www.kaggle.com/datasets/xabierdezuazo/emguka-trial-corpus) | 8 speakers (full corpus); trial subset 1:52 h | not confirmed | Kaggle login | different electrode setup | not usable until the licence is confirmed |

## What P19-20 needs

1. **Owner:** request the CSL-EMG_Array download (the form asks for an e-mail address; only the owner may give it). 8.8 GB, below the 50 GB limit.
2. **Owner:** approve a GPU run to train a front end for the 40-channel array on the audible sessions, with the silent evaluation sessions held out (about the size of the P19-09 F1g run, about 5 GPU h).
3. Then: a pre-registration that reuses B0, the guard and the no-brain audit on the silent evaluation sessions (a new person and a fresh held-out set), reporting PER, WER, the guard result and the audit.

Status: waiting for the owner (decision queue D-52).
