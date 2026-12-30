# P15-08 · Can KT-sEMG initialize the percentage grid?

**Blocked at `10cfa34a`.** The tracked sources establish no eligible K checkpoint. [P15-50](../../experiments/2026-11-23-f3-full-data-controls/plan.md#L33-L42) proposed KT-only pretraining with the P11-01 keystroke CTC objective, conditional on P11-06. Its [configuration](../../experiments/2026-11-23-f3-full-data-controls/config.json#L32) and [runner](../../experiments/2026-11-23-f3-full-data-controls/f3.py#L603) mark K unrun. The local `percentage-plan.md` draft requires K. An absent arm leaves the grid incomplete.

## Required transfer

Use the **final 30,000-step** KT source. P15-50 specifies [E1a text optimizer settings](../../experiments/2026-11-19-p15-08-e1-cross-body/config.json#L17-L18) with [AdamW grouping](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L96-L100), peak 0.001, 2,000 warmup steps, cosine toward 0.000001, decay 0.01 and clip 1. Use a fresh KT-only initialization. The draft replaces P15-50’s E+ target recipe with matched schedules.

[E1a](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L219-L269) copies **68 tensors, 8,484,962 scalars**. Shapes below follow [P11-01 block definitions](../../experiments/2026-11-16-p11-01-emg-decoder/emgdec.py#L211-L258). Each row gives the `.weight` and `.bias` shapes.

| Key stem | Weight | Bias |
|---|---|---|
| `blocks.i.norm` | 512 | 512 |
| `blocks.i.dw` | 512 × 1 × 5 | 512 |
| `blocks.i.ff.0` | 1,024 × 512 | 1,024 |
| `blocks.i.ff.3` | 512 × 1,024 | 512 |
| `out_norm` | 512 | 512 |
| `head` | 98 × 512 | 98 |

For i = 0…7 require [dilations 1,2,4,8 twice](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L159-L169), causal left padding (121-frame receptive field) and dropout 0.1. Require [100 Hz and exact token order](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md#L54-L70). Blank is 0, IDs 1–95 are ASCII 32–126 in order, 96 is Backspace `⌫` and 97 Enter `⏎`. Shapes alone cannot verify these semantics.

[E1a initialization](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L307-L320) has no K branch. For each fit, seed a fresh Willett model with 0 or 1. Retain its paired 192 → 512 stem and use only that training prefix’s statistics. Copy the same K tensors across seeds, budgets and controls. Discard source encoders, normalization buffers and optimizer state. Train all target parameters.

## Why the current candidate fails

The [generated P11-06 demo](../causal_emg/README.md#L12-L35) saves no weights. Its KT profile takes 40-sample RMS blocks at 2 kHz (50 Hz). [ConvCTC](../causal_emg/model.py#L95-L155) stacks three log-RMS frames and uses a tanh layer. Its KT arrays are kernel 96 × 32, bias 32, head 32 × 28 and offset 28, with [blank, a–z, space](../causal_emg/model.py#L10). Reordering or padding logits cannot supply the missing residual blocks or trained head.

## Next engineering step

Build a generated-only KT stem and transfer test. Feed 32 channels at 2 kHz into causal 64-sample windows with hop 20 and 12 log-power bands per channel. Verify electrode layout before assuming P11-01 rings. Test all 68 keys, finite values, token and rate mismatch rejection, untouched stem and identical trunk outputs on shared synthetic hidden inputs. [Existing KT windows](../transfer_tracks/kt_clock.md#L36-L60) discard keys outside lowercase and space. Verify clocks, complete key-down mapping and training-only statistics separately. Keep oracle times out of inference and [reserved runs closed](../transfer_tracks/README.md#L61-L65).

Require independently pinned splits, recipe, code, step history and weight digest. Keep Nokia CC BY 4.0 attribution and Willett CC0 lineage separate from [research-only E and T](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md#L27-L35), including synthetic T. Keep comparisons with T and the [blocked LM](../../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/plan.md#L100-L102) research-only. Resolve [intended use](../../wiki/entities/emg2qwerty.md) before mixing datasets. No weight clearance follows from this audit. [P11-06](../../wiki/questions/roadmap-standard.md#p11-06-licence-clean-causal-convctc-on-kt-semg-and-toronto), the [P15-33 pilot and rerun](../../wiki/questions/roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms), resource review, registration and approval remain open.
