# T15 calibration hold-out

## Calibration split and repeated prompts

The [crossing audit](results/crossing-audit.json) found zero sentence groups shared across calibration parts in each of 120 group-aware draws per arm. Repeats remain within the Learn then Test (LTT) part.

The [repeat sensitivity analysis](results/prompt-repeat-bound.md) shows how this can affect the nominal 10% test level. In a generated arm A example with a 5.01% wrong-commit risk, the chance of passing the threshold rises from 9.40% to 11.02% when paired trials share their loss. The audit does not measure this dependence.

This note covers the split only. It reports no hold-out safe-WPM interval or pass decision. The [plan](plan.md) and [amendment 1](amendment-1.md) remain unchanged.
