# Two unseen copy-spelling prompts

December 7, 2026. The speller made **one wrong commit in 195 eligible test characters (0.51%)**. The conservative participant-cluster 95% interval is **0% to 38.18%**. The guard passed its original admission rules and committed 93 characters, including 92 correct ones. It withheld the other 102 and made no offers. These counts apply to the two tested prompts. The interval does not establish a 5% population error bound. [Analysis plan and interval assumptions](plan.md)

| Split | People | Runs | Distinct prompts | Characters |
|---|---:|---:|---:|---:|
| Calibration, first three row-column runs | 13 | 39 | 3 | 273 |
| Feedback, prompts present in calibration, excluded | 13 | 39 | 3 | 273 |
| Feedback, prompts absent from all calibration | 13 | 26 | 2 | 195 |

Each person contributed the same 15 eligible character selections. Each test prompt was unseen during both decoder fitting and pooled trust calibration. Individual letters and grid positions could repeat. With only two new prompts and 13 people, the interval accounts for dependence between characters in a person and leaves substantial uncertainty. The original five-prompt experiment retains its original result. [Original demo](../../docs/p300-speller.md)

The run used version 1.0.0 of bigP3BCI under CC BY 4.0. The source study and original dataset credit are in the demo documentation. The repository Study A manifest matched the published file digests for every recording read. Study B uses a different paradigm and supplied no recordings for this result. No signals, prompts, per-person results or models are included here. [Dataset and attribution](https://physionet.org/content/bigp3bci/1.0.0/)

To reproduce, run `python -IB evaluate.py <download-root>` in this directory with the CPU environment from the handbook. The directory must contain `bigP3BCI-data`. The command prints aggregate JSON. The decoder and trust guard use the same code as the normal demo. [Evaluation entry](evaluate.py)
