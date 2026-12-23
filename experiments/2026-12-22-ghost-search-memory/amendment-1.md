# Correct the Search scene count before fitting

2026-12-22. The join preflight stopped at the scene count for all 29 eligible records. No model was fit and no performance was measured. The original software asserted ten different scenes within Search. The ten scene levels in the fixation table cover both tasks. Search uses **five** scenes per person with 50 different cued objects. The scene, task, trial and target keys agree across encoding, fixation and recognition tables.

Use the amended input check for five scenes per Search block. Keep the full 29 × 50 design, exact target joins, tracking evidence for each scene, every score definition, control, disclosure rule and decision threshold. The original [registration](prereg.md) and [pins](freeze.json) remain unchanged. Use `--search-scenes` and the amendment pins to opt in.
