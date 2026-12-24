# M4-13 word penalty comparison

2026-12-24. P14-24. [Registered analysis](../../experiments/2026-12-22-edit8-followup/plan.md), [precision and updates](../../experiments/2026-12-22-edit8-followup/results.md) and [M4-12 comparison](word-penalty-m412.md).

**Reducing the penalty changed 46 of 226 metrics by the registered threshold.** All 226 comparisons were defined. The grounding study accounted for 15 changes and the joint guard study for 31. The same trials contribute to multiple arms. This descriptive count has no family-wise error guarantee.

For guarded free generation (P15-05 D1), wrong commits fell from 18 to 7 on 701 evaluation items. Total commits also fell, from 179 to 109. Correct commits therefore fell from 161 to 102. The lower wrong-commit count came with fewer useful commits. No control changed verdict. Four unsupported-swap controls failed at both settings (P15-05 A0, B0, C0 and D0). The [M4-12 shuffle failure](word-penalty-m412.md) remains a separate result.

The edit-12 reference passed the published aggregate checks. There were 96 changed configuration ID fields. Agreement on published counts cannot establish per-trial identity. Ten arms lacked published corrected sorted references. Both settings use freshly computed sorted outputs for the comparison. Those arms are listed below.

- `p15-05/A1_ngram_G`
- `p15-05/C1_rewrite_G`
- `p15-05/D1_free_G`
- `p15-06/A1_ngram_G`
- `p15-06/C1_rewrite_G`
- `p15-06/D1_free_G`
- `p15-06/C1_rewrite_G@most_right`
- `p15-06/A1_ngram_G@single`
- `p15-06/C1_rewrite_G@single`
- `p15-06/D1_free_G@single`

## Metrics

Values are fractions. Change equals edit 8 minus edit 12. A nonzero change qualifies when its magnitude reaches the edit-12 interval half-width under the registered tolerance. Decisions use unrounded values. A dash marks an undefined quantity. The interval methods are Wilson and a 2,000-draw trial bootstrap for word error rate.

| Measure | Edit 12 | N12 | Edit 8 | N8 | Change | Half-width | Method | Effect |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `p15-05/A0_ngram/commit_rate` | 0.148359486 | 701 | 0.141226819 | 701 | -0.00713266762 | 0.0263113611 | Wilson | No |
| `p15-05/A0_ngram/wrong_commit_rate` | 0.0242510699 | 701 | 0.0213980029 | 701 | -0.00285306705 | 0.0116485443 | Wilson | No |
| `p15-05/A0_ngram/error_among_commits` | 0.163461538 | 104 | 0.151515152 | 99 | -0.0119463869 | 0.0708141333 | Wilson | No |
| `p15-05/A0_ngram/fluent_wrong_rate` | 0.00285306705 | 701 | 0.00570613409 | 701 | 0.00285306705 | 0.00477980634 | Wilson | No |
| `p15-05/A0_ngram/offer_rate` | 0.851640514 | 701 | 0.858773181 | 701 | 0.00713266762 | 0.0263113611 | Wilson | No |
| `p15-05/A0_ngram/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-05/A0_ngram/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-05/A0_ngram/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-05/A1_ngram_G/commit_rate` | 0.148359486 | 701 | 0.142653352 | 701 | -0.00570613409 | 0.0263113611 | Wilson | No |
| `p15-05/A1_ngram_G/wrong_commit_rate` | 0.0242510699 | 701 | 0.0228245364 | 701 | -0.00142653352 | 0.0116485443 | Wilson | No |
| `p15-05/A1_ngram_G/error_among_commits` | 0.163461538 | 104 | 0.16 | 100 | -0.00346153846 | 0.0708141333 | Wilson | No |
| `p15-05/A1_ngram_G/fluent_wrong_rate` | 0.00285306705 | 701 | 0.00570613409 | 701 | 0.00285306705 | 0.00477980634 | Wilson | No |
| `p15-05/A1_ngram_G/offer_rate` | 0.851640514 | 701 | 0.857346648 | 701 | 0.00570613409 | 0.0263113611 | Wilson | No |
| `p15-05/A1_ngram_G/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-05/A1_ngram_G/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-05/A1_ngram_G/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-05/B0_rescore/commit_rate` | 0.201141227 | 701 | 0.161198288 | 701 | -0.0399429387 | 0.0296377184 | Wilson | Yes |
| `p15-05/B0_rescore/wrong_commit_rate` | 0.0142653352 | 701 | 0.0114122682 | 701 | -0.00285306705 | 0.00914585568 | Wilson | No |
| `p15-05/B0_rescore/error_among_commits` | 0.0709219858 | 141 | 0.0707964602 | 113 | -0.000125525639 | 0.0433252808 | Wilson | No |
| `p15-05/B0_rescore/fluent_wrong_rate` | 0.00855920114 | 701 | 0.00998573466 | 701 | 0.00142653352 | 0.00730911078 | Wilson | No |
| `p15-05/B0_rescore/offer_rate` | 0.798858773 | 701 | 0.838801712 | 701 | 0.0399429387 | 0.0296377184 | Wilson | Yes |
| `p15-05/B0_rescore/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-05/B0_rescore/sorted_wer` | 0.16171123 | 701 | 0.167914439 | 701 | 0.00620320856 | 0.0152664218 | trial bootstrap | No |
| `p15-05/B0_rescore/sorted_sentence_acc` | 0.462196862 | 701 | 0.447931526 | 701 | -0.0142653352 | 0.0368073318 | Wilson | No |
| `p15-05/B1_rescore_G/commit_rate` | 0.219686163 | 701 | 0.158345221 | 701 | -0.0613409415 | 0.0306041393 | Wilson | Yes |
| `p15-05/B1_rescore_G/wrong_commit_rate` | 0.0171184023 | 701 | 0.0114122682 | 701 | -0.00570613409 | 0.00993106732 | Wilson | No |
| `p15-05/B1_rescore_G/error_among_commits` | 0.0779220779 | 154 | 0.0720720721 | 111 | -0.00585000585 | 0.0430600927 | Wilson | No |
| `p15-05/B1_rescore_G/fluent_wrong_rate` | 0.00855920114 | 701 | 0.00998573466 | 701 | 0.00142653352 | 0.00730911078 | Wilson | No |
| `p15-05/B1_rescore_G/offer_rate` | 0.780313837 | 701 | 0.841654779 | 701 | 0.0613409415 | 0.0306041393 | Wilson | Yes |
| `p15-05/B1_rescore_G/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-05/B1_rescore_G/sorted_wer` | 0.160855615 | 701 | 0.165775401 | 701 | 0.0049197861 | 0.0152109073 | trial bootstrap | No |
| `p15-05/B1_rescore_G/sorted_sentence_acc` | 0.466476462 | 701 | 0.456490728 | 701 | -0.00998573466 | 0.0368298011 | Wilson | No |
| `p15-05/C0_rewrite/commit_rate` | 0.249643367 | 701 | 0.185449358 | 701 | -0.0641940086 | 0.0319809885 | Wilson | Yes |
| `p15-05/C0_rewrite/wrong_commit_rate` | 0.0256776034 | 701 | 0.0156918688 | 701 | -0.00998573466 | 0.0119597199 | Wilson | No |
| `p15-05/C0_rewrite/error_among_commits` | 0.102857143 | 175 | 0.0846153846 | 130 | -0.0182417582 | 0.0453305919 | Wilson | No |
| `p15-05/C0_rewrite/fluent_wrong_rate` | 0.0156918688 | 701 | 0.00998573466 | 701 | -0.00570613409 | 0.00954711567 | Wilson | No |
| `p15-05/C0_rewrite/offer_rate` | 0.750356633 | 701 | 0.814550642 | 701 | 0.0641940086 | 0.0319809885 | Wilson | Yes |
| `p15-05/C0_rewrite/hallucination_rate` | 0 | 4669 | 0 | 4672 | 0 | 0.000411040997 | Wilson | No |
| `p15-05/C0_rewrite/sorted_wer` | 0.167486631 | 701 | 0.171336898 | 701 | 0.00385026738 | 0.0152429122 | trial bootstrap | No |
| `p15-05/C0_rewrite/sorted_sentence_acc` | 0.422253923 | 701 | 0.416547789 | 701 | -0.00570613409 | 0.0364659087 | Wilson | No |
| `p15-05/C1_rewrite_G/commit_rate` | 0.2510699 | 701 | 0.172610556 | 701 | -0.0784593438 | 0.0320412905 | Wilson | Yes |
| `p15-05/C1_rewrite_G/wrong_commit_rate` | 0.0256776034 | 701 | 0.0171184023 | 701 | -0.00855920114 | 0.0119597199 | Wilson | No |
| `p15-05/C1_rewrite_G/error_among_commits` | 0.102272727 | 176 | 0.0991735537 | 121 | -0.00309917355 | 0.0450923895 | Wilson | No |
| `p15-05/C1_rewrite_G/fluent_wrong_rate` | 0.0156918688 | 701 | 0.0114122682 | 701 | -0.00427960057 | 0.00954711567 | Wilson | No |
| `p15-05/C1_rewrite_G/offer_rate` | 0.7489301 | 701 | 0.827389444 | 701 | 0.0784593438 | 0.0320412905 | Wilson | Yes |
| `p15-05/C1_rewrite_G/hallucination_rate` | 0 | 4673 | 0 | 4677 | 0 | 0.000410689442 | Wilson | No |
| `p15-05/C1_rewrite_G/sorted_wer` | 0.16513369 | 701 | 0.167058824 | 701 | 0.00192513369 | 0.015174177 | trial bootstrap | No |
| `p15-05/C1_rewrite_G/sorted_sentence_acc` | 0.432239658 | 701 | 0.432239658 | 701 | 0 | 0.0365737375 | Wilson | No |
| `p15-05/D0_free/commit_rate` | 0.256776034 | 701 | 0.172610556 | 701 | -0.0841654779 | 0.0322779552 | Wilson | Yes |
| `p15-05/D0_free/wrong_commit_rate` | 0.0256776034 | 701 | 0.00855920114 | 701 | -0.0171184023 | 0.0119597199 | Wilson | Yes |
| `p15-05/D0_free/error_among_commits` | 0.1 | 180 | 0.0495867769 | 121 | -0.0504132231 | 0.044163948 | Wilson | Yes |
| `p15-05/D0_free/fluent_wrong_rate` | 0.0142653352 | 701 | 0.00570613409 | 701 | -0.00855920114 | 0.00914585568 | Wilson | No |
| `p15-05/D0_free/offer_rate` | 0.743223966 | 701 | 0.827389444 | 701 | 0.0841654779 | 0.0322779552 | Wilson | Yes |
| `p15-05/D0_free/hallucination_rate` | 0.00687728347 | 4653 | 0.00731812312 | 4646 | 0.000440839644 | 0.00240822971 | Wilson | No |
| `p15-05/D0_free/sorted_wer` | 0.169197861 | 701 | 0.177326203 | 701 | 0.00812834225 | 0.0152846627 | trial bootstrap | No |
| `p15-05/D0_free/sorted_sentence_acc` | 0.427960057 | 701 | 0.416547789 | 701 | -0.0114122682 | 0.036529376 | Wilson | No |
| `p15-05/D1_free_G/commit_rate` | 0.255349501 | 701 | 0.155492154 | 701 | -0.0998573466 | 0.0322194656 | Wilson | Yes |
| `p15-05/D1_free_G/wrong_commit_rate` | 0.0256776034 | 701 | 0.00998573466 | 701 | -0.0156918688 | 0.0119597199 | Wilson | Yes |
| `p15-05/D1_free_G/error_among_commits` | 0.100558659 | 179 | 0.0642201835 | 109 | -0.0363384757 | 0.0443924778 | Wilson | No |
| `p15-05/D1_free_G/fluent_wrong_rate` | 0.0142653352 | 701 | 0.00570613409 | 701 | -0.00855920114 | 0.00914585568 | Wilson | No |
| `p15-05/D1_free_G/offer_rate` | 0.744650499 | 701 | 0.844507846 | 701 | 0.0998573466 | 0.0322194656 | Wilson | Yes |
| `p15-05/D1_free_G/hallucination_rate` | 0.00385273973 | 4672 | 0.00299401198 | 4676 | -0.00085872775 | 0.00182186404 | Wilson | No |
| `p15-05/D1_free_G/sorted_wer` | 0.162352941 | 701 | 0.166417112 | 701 | 0.00406417112 | 0.0150957081 | trial bootstrap | No |
| `p15-05/D1_free_G/sorted_sentence_acc` | 0.443651926 | 701 | 0.440798859 | 701 | -0.00285306705 | 0.0366785428 | Wilson | No |
| `p15-06/A0_ngram/commit_rate` | 0.00998573466 | 701 | 0.0114122682 | 701 | 0.00142653352 | 0.00781102336 | Wilson | No |
| `p15-06/A0_ngram/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A0_ngram/error_among_commits` | 0 | 7 | 0 | 8 | 0 | 0.177165218 | Wilson | No |
| `p15-06/A0_ngram/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A0_ngram/offer_rate` | 0.990014265 | 701 | 0.988587732 | 701 | -0.00142653352 | 0.00781102336 | Wilson | No |
| `p15-06/A0_ngram/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-06/A0_ngram/blocked_rate` | 0 | 701 | 0.00427960057 | 701 | 0.00427960057 | 0.00272505169 | Wilson | Yes |
| `p15-06/A0_ngram/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-06/A0_ngram/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-06/A1_ngram_G/commit_rate` | 0.00998573466 | 701 | 0.0128388017 | 701 | 0.00285306705 | 0.00781102336 | Wilson | No |
| `p15-06/A1_ngram_G/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A1_ngram_G/error_among_commits` | 0 | 7 | 0 | 9 | 0 | 0.177165218 | Wilson | No |
| `p15-06/A1_ngram_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A1_ngram_G/offer_rate` | 0.990014265 | 701 | 0.987161198 | 701 | -0.00285306705 | 0.00781102336 | Wilson | No |
| `p15-06/A1_ngram_G/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-06/A1_ngram_G/blocked_rate` | 0 | 701 | 0.00427960057 | 701 | 0.00427960057 | 0.00272505169 | Wilson | Yes |
| `p15-06/A1_ngram_G/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-06/A1_ngram_G/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-06/B0_rescore/commit_rate` | 0.0556348074 | 701 | 0.0128388017 | 701 | -0.0427960057 | 0.0170941923 | Wilson | Yes |
| `p15-06/B0_rescore/wrong_commit_rate` | 0.00285306705 | 701 | 0.00142653352 | 701 | -0.00142653352 | 0.00477980634 | Wilson | No |
| `p15-06/B0_rescore/error_among_commits` | 0.0512820513 | 39 | 0.111111111 | 9 | 0.0598290598 | 0.0773392225 | Wilson | No |
| `p15-06/B0_rescore/fluent_wrong_rate` | 0.00142653352 | 701 | 0.00142653352 | 701 | 0 | 0.00389194787 | Wilson | No |
| `p15-06/B0_rescore/offer_rate` | 0.944365193 | 701 | 0.987161198 | 701 | 0.0427960057 | 0.0170941923 | Wilson | Yes |
| `p15-06/B0_rescore/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-06/B0_rescore/blocked_rate` | 0.00285306705 | 701 | 0 | 701 | -0.00285306705 | 0.00477980634 | Wilson | No |
| `p15-06/B0_rescore/sorted_wer` | 0.16171123 | 701 | 0.167914439 | 701 | 0.00620320856 | 0.0152664218 | trial bootstrap | No |
| `p15-06/B0_rescore/sorted_sentence_acc` | 0.462196862 | 701 | 0.447931526 | 701 | -0.0142653352 | 0.0368073318 | Wilson | No |
| `p15-06/B1_rescore_G/commit_rate` | 0.0513552068 | 701 | 0.0142653352 | 701 | -0.0370898716 | 0.0164771395 | Wilson | Yes |
| `p15-06/B1_rescore_G/wrong_commit_rate` | 0.00285306705 | 701 | 0.00142653352 | 701 | -0.00142653352 | 0.00477980634 | Wilson | No |
| `p15-06/B1_rescore_G/error_among_commits` | 0.0555555556 | 36 | 0.1 | 10 | 0.0444444444 | 0.0830382927 | Wilson | No |
| `p15-06/B1_rescore_G/fluent_wrong_rate` | 0.00142653352 | 701 | 0.00142653352 | 701 | 0 | 0.00389194787 | Wilson | No |
| `p15-06/B1_rescore_G/offer_rate` | 0.948644793 | 701 | 0.985734665 | 701 | 0.0370898716 | 0.0164771395 | Wilson | Yes |
| `p15-06/B1_rescore_G/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-06/B1_rescore_G/blocked_rate` | 0.00142653352 | 701 | 0 | 701 | -0.00142653352 | 0.00389194787 | Wilson | No |
| `p15-06/B1_rescore_G/sorted_wer` | 0.160855615 | 701 | 0.165775401 | 701 | 0.0049197861 | 0.0152109073 | trial bootstrap | No |
| `p15-06/B1_rescore_G/sorted_sentence_acc` | 0.466476462 | 701 | 0.456490728 | 701 | -0.00998573466 | 0.0368298011 | Wilson | No |
| `p15-06/C0_rewrite/commit_rate` | 0.0313837375 | 701 | 0.0128388017 | 701 | -0.0185449358 | 0.0131224825 | Wilson | Yes |
| `p15-06/C0_rewrite/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite/error_among_commits` | 0 | 22 | 0 | 9 | 0 | 0.0743274373 | Wilson | No |
| `p15-06/C0_rewrite/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite/offer_rate` | 0.968616262 | 701 | 0.987161198 | 701 | 0.0185449358 | 0.0131224825 | Wilson | Yes |
| `p15-06/C0_rewrite/hallucination_rate` | 0 | 4669 | 0 | 4672 | 0 | 0.000411040997 | Wilson | No |
| `p15-06/C0_rewrite/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite/sorted_wer` | 0.167486631 | 701 | 0.171336898 | 701 | 0.00385026738 | 0.0152429122 | trial bootstrap | No |
| `p15-06/C0_rewrite/sorted_sentence_acc` | 0.422253923 | 701 | 0.416547789 | 701 | -0.00570613409 | 0.0364659087 | Wilson | No |
| `p15-06/C1_rewrite_G/commit_rate` | 0.0356633381 | 701 | 0.0114122682 | 701 | -0.0242510699 | 0.0139226934 | Wilson | Yes |
| `p15-06/C1_rewrite_G/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G/error_among_commits` | 0 | 25 | 0 | 8 | 0 | 0.0665961255 | Wilson | No |
| `p15-06/C1_rewrite_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G/offer_rate` | 0.964336662 | 701 | 0.988587732 | 701 | 0.0242510699 | 0.0139226934 | Wilson | Yes |
| `p15-06/C1_rewrite_G/hallucination_rate` | 0 | 4673 | 0 | 4677 | 0 | 0.000410689442 | Wilson | No |
| `p15-06/C1_rewrite_G/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G/sorted_wer` | 0.16513369 | 701 | 0.167058824 | 701 | 0.00192513369 | 0.015174177 | trial bootstrap | No |
| `p15-06/C1_rewrite_G/sorted_sentence_acc` | 0.432239658 | 701 | 0.432239658 | 701 | 0 | 0.0365737375 | Wilson | No |
| `p15-06/D0_free/commit_rate` | 0.0385164051 | 701 | 0.0142653352 | 701 | -0.0242510699 | 0.0144277158 | Wilson | Yes |
| `p15-06/D0_free/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free/error_among_commits` | 0 | 27 | 0 | 10 | 0 | 0.0622775149 | Wilson | No |
| `p15-06/D0_free/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free/offer_rate` | 0.961483595 | 701 | 0.985734665 | 701 | 0.0242510699 | 0.0144277158 | Wilson | Yes |
| `p15-06/D0_free/hallucination_rate` | 0.00687728347 | 4653 | 0.00731812312 | 4646 | 0.000440839644 | 0.00240822971 | Wilson | No |
| `p15-06/D0_free/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free/sorted_wer` | 0.169197861 | 701 | 0.177326203 | 701 | 0.00812834225 | 0.0152846627 | trial bootstrap | No |
| `p15-06/D0_free/sorted_sentence_acc` | 0.427960057 | 701 | 0.416547789 | 701 | -0.0114122682 | 0.036529376 | Wilson | No |
| `p15-06/D1_free_G/commit_rate` | 0.0370898716 | 701 | 0.0142653352 | 701 | -0.0228245364 | 0.0141778425 | Wilson | Yes |
| `p15-06/D1_free_G/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D1_free_G/error_among_commits` | 0 | 26 | 0 | 10 | 0 | 0.0643644609 | Wilson | No |
| `p15-06/D1_free_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D1_free_G/offer_rate` | 0.962910128 | 701 | 0.985734665 | 701 | 0.0228245364 | 0.0141778425 | Wilson | Yes |
| `p15-06/D1_free_G/hallucination_rate` | 0.00385273973 | 4672 | 0.00299401198 | 4676 | -0.00085872775 | 0.00182186404 | Wilson | No |
| `p15-06/D1_free_G/blocked_rate` | 0.00570613409 | 701 | 0.00713266762 | 701 | 0.00142653352 | 0.00617891144 | Wilson | No |
| `p15-06/D1_free_G/sorted_wer` | 0.162352941 | 701 | 0.166417112 | 701 | 0.00406417112 | 0.0150957081 | trial bootstrap | No |
| `p15-06/D1_free_G/sorted_sentence_acc` | 0.443651926 | 701 | 0.440798859 | 701 | -0.00285306705 | 0.0366785428 | Wilson | No |
| `p15-06/B1_rescore_G@most_right/commit_rate` | 0.0770328103 | 701 | 0.0142653352 | 701 | -0.062767475 | 0.0198194245 | Wilson | Yes |
| `p15-06/B1_rescore_G@most_right/wrong_commit_rate` | 0.00285306705 | 701 | 0.00142653352 | 701 | -0.00142653352 | 0.00477980634 | Wilson | No |
| `p15-06/B1_rescore_G@most_right/error_among_commits` | 0.037037037 | 54 | 0.1 | 10 | 0.062962963 | 0.0575677006 | Wilson | Yes |
| `p15-06/B1_rescore_G@most_right/fluent_wrong_rate` | 0.00142653352 | 701 | 0.00142653352 | 701 | 0 | 0.00389194787 | Wilson | No |
| `p15-06/B1_rescore_G@most_right/offer_rate` | 0.92296719 | 701 | 0.985734665 | 701 | 0.062767475 | 0.0198194245 | Wilson | Yes |
| `p15-06/B1_rescore_G@most_right/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-06/B1_rescore_G@most_right/blocked_rate` | 0.00427960057 | 701 | 0 | 701 | -0.00427960057 | 0.00552483286 | Wilson | No |
| `p15-06/B1_rescore_G@most_right/sorted_wer` | 0.160855615 | 701 | 0.165775401 | 701 | 0.0049197861 | 0.0152109073 | trial bootstrap | No |
| `p15-06/B1_rescore_G@most_right/sorted_sentence_acc` | 0.466476462 | 701 | 0.456490728 | 701 | -0.00998573466 | 0.0368298011 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/commit_rate` | 0.0656205421 | 701 | 0.0114122682 | 701 | -0.0542082739 | 0.018432985 | Wilson | Yes |
| `p15-06/C1_rewrite_G@most_right/wrong_commit_rate` | 0.00142653352 | 701 | 0 | 701 | -0.00142653352 | 0.00389194787 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/error_among_commits` | 0.0217391304 | 46 | 0 | 8 | -0.0217391304 | 0.0547525455 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/fluent_wrong_rate` | 0.00142653352 | 701 | 0 | 701 | -0.00142653352 | 0.00389194787 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/offer_rate` | 0.934379458 | 701 | 0.988587732 | 701 | 0.0542082739 | 0.018432985 | Wilson | Yes |
| `p15-06/C1_rewrite_G@most_right/hallucination_rate` | 0 | 4673 | 0 | 4677 | 0 | 0.000410689442 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/blocked_rate` | 0.00142653352 | 701 | 0 | 701 | -0.00142653352 | 0.00389194787 | Wilson | No |
| `p15-06/C1_rewrite_G@most_right/sorted_wer` | 0.16513369 | 701 | 0.167058824 | 701 | 0.00192513369 | 0.015174177 | trial bootstrap | No |
| `p15-06/C1_rewrite_G@most_right/sorted_sentence_acc` | 0.432239658 | 701 | 0.432239658 | 701 | 0 | 0.0365737375 | Wilson | No |
| `p15-06/A0_ngram@single/commit_rate` | 0.00998573466 | 701 | 0.0114122682 | 701 | 0.00142653352 | 0.00781102336 | Wilson | No |
| `p15-06/A0_ngram@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A0_ngram@single/error_among_commits` | 0 | 7 | 0 | 8 | 0 | 0.177165218 | Wilson | No |
| `p15-06/A0_ngram@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A0_ngram@single/offer_rate` | 0.990014265 | 701 | 0.988587732 | 701 | -0.00142653352 | 0.00781102336 | Wilson | No |
| `p15-06/A0_ngram@single/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-06/A0_ngram@single/blocked_rate` | 0 | 701 | 0.00427960057 | 701 | 0.00427960057 | 0.00272505169 | Wilson | Yes |
| `p15-06/A0_ngram@single/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-06/A0_ngram@single/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-06/A1_ngram_G@single/commit_rate` | 0.00998573466 | 701 | 0.0128388017 | 701 | 0.00285306705 | 0.00781102336 | Wilson | No |
| `p15-06/A1_ngram_G@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A1_ngram_G@single/error_among_commits` | 0 | 7 | 0 | 9 | 0 | 0.177165218 | Wilson | No |
| `p15-06/A1_ngram_G@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/A1_ngram_G@single/offer_rate` | 0.990014265 | 701 | 0.987161198 | 701 | -0.00285306705 | 0.00781102336 | Wilson | No |
| `p15-06/A1_ngram_G@single/hallucination_rate` | 0 | 4678 | 0 | 4677 | 0 | 0.000410250844 | Wilson | No |
| `p15-06/A1_ngram_G@single/blocked_rate` | 0 | 701 | 0.00427960057 | 701 | 0.00427960057 | 0.00272505169 | Wilson | Yes |
| `p15-06/A1_ngram_G@single/sorted_wer` | 0.182673797 | 701 | 0.189946524 | 701 | 0.00727272727 | 0.0147490073 | trial bootstrap | No |
| `p15-06/A1_ngram_G@single/sorted_sentence_acc` | 0.366619116 | 701 | 0.34807418 | 701 | -0.0185449358 | 0.0355822208 | Wilson | No |
| `p15-06/B0_rescore@single/commit_rate` | 0.0556348074 | 701 | 0.0128388017 | 701 | -0.0427960057 | 0.0170941923 | Wilson | Yes |
| `p15-06/B0_rescore@single/wrong_commit_rate` | 0.00285306705 | 701 | 0.00142653352 | 701 | -0.00142653352 | 0.00477980634 | Wilson | No |
| `p15-06/B0_rescore@single/error_among_commits` | 0.0512820513 | 39 | 0.111111111 | 9 | 0.0598290598 | 0.0773392225 | Wilson | No |
| `p15-06/B0_rescore@single/fluent_wrong_rate` | 0.00142653352 | 701 | 0.00142653352 | 701 | 0 | 0.00389194787 | Wilson | No |
| `p15-06/B0_rescore@single/offer_rate` | 0.944365193 | 701 | 0.987161198 | 701 | 0.0427960057 | 0.0170941923 | Wilson | Yes |
| `p15-06/B0_rescore@single/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-06/B0_rescore@single/blocked_rate` | 0.00285306705 | 701 | 0 | 701 | -0.00285306705 | 0.00477980634 | Wilson | No |
| `p15-06/B0_rescore@single/sorted_wer` | 0.16171123 | 701 | 0.167914439 | 701 | 0.00620320856 | 0.0152664218 | trial bootstrap | No |
| `p15-06/B0_rescore@single/sorted_sentence_acc` | 0.462196862 | 701 | 0.447931526 | 701 | -0.0142653352 | 0.0368073318 | Wilson | No |
| `p15-06/B1_rescore_G@single/commit_rate` | 0.0513552068 | 701 | 0.0142653352 | 701 | -0.0370898716 | 0.0164771395 | Wilson | Yes |
| `p15-06/B1_rescore_G@single/wrong_commit_rate` | 0.00285306705 | 701 | 0.00142653352 | 701 | -0.00142653352 | 0.00477980634 | Wilson | No |
| `p15-06/B1_rescore_G@single/error_among_commits` | 0.0555555556 | 36 | 0.1 | 10 | 0.0444444444 | 0.0830382927 | Wilson | No |
| `p15-06/B1_rescore_G@single/fluent_wrong_rate` | 0.00142653352 | 701 | 0.00142653352 | 701 | 0 | 0.00389194787 | Wilson | No |
| `p15-06/B1_rescore_G@single/offer_rate` | 0.948644793 | 701 | 0.985734665 | 701 | 0.0370898716 | 0.0164771395 | Wilson | Yes |
| `p15-06/B1_rescore_G@single/hallucination_rate` | 0 | 4677 | 0 | 4677 | 0 | 0.000410338489 | Wilson | No |
| `p15-06/B1_rescore_G@single/blocked_rate` | 0.00142653352 | 701 | 0 | 701 | -0.00142653352 | 0.00389194787 | Wilson | No |
| `p15-06/B1_rescore_G@single/sorted_wer` | 0.160855615 | 701 | 0.165775401 | 701 | 0.0049197861 | 0.0152109073 | trial bootstrap | No |
| `p15-06/B1_rescore_G@single/sorted_sentence_acc` | 0.466476462 | 701 | 0.456490728 | 701 | -0.00998573466 | 0.0368298011 | Wilson | No |
| `p15-06/C0_rewrite@single/commit_rate` | 0.0313837375 | 701 | 0.0185449358 | 701 | -0.0128388017 | 0.0131224825 | Wilson | No |
| `p15-06/C0_rewrite@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite@single/error_among_commits` | 0 | 22 | 0 | 13 | 0 | 0.0743274373 | Wilson | No |
| `p15-06/C0_rewrite@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite@single/offer_rate` | 0.968616262 | 701 | 0.981455064 | 701 | 0.0128388017 | 0.0131224825 | Wilson | No |
| `p15-06/C0_rewrite@single/hallucination_rate` | 0 | 4669 | 0 | 4672 | 0 | 0.000411040997 | Wilson | No |
| `p15-06/C0_rewrite@single/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C0_rewrite@single/sorted_wer` | 0.167486631 | 701 | 0.171336898 | 701 | 0.00385026738 | 0.0152429122 | trial bootstrap | No |
| `p15-06/C0_rewrite@single/sorted_sentence_acc` | 0.422253923 | 701 | 0.416547789 | 701 | -0.00570613409 | 0.0364659087 | Wilson | No |
| `p15-06/C1_rewrite_G@single/commit_rate` | 0.0356633381 | 701 | 0.0114122682 | 701 | -0.0242510699 | 0.0139226934 | Wilson | Yes |
| `p15-06/C1_rewrite_G@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G@single/error_among_commits` | 0 | 25 | 0 | 8 | 0 | 0.0665961255 | Wilson | No |
| `p15-06/C1_rewrite_G@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G@single/offer_rate` | 0.964336662 | 701 | 0.988587732 | 701 | 0.0242510699 | 0.0139226934 | Wilson | Yes |
| `p15-06/C1_rewrite_G@single/hallucination_rate` | 0 | 4673 | 0 | 4677 | 0 | 0.000410689442 | Wilson | No |
| `p15-06/C1_rewrite_G@single/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/C1_rewrite_G@single/sorted_wer` | 0.16513369 | 701 | 0.167058824 | 701 | 0.00192513369 | 0.015174177 | trial bootstrap | No |
| `p15-06/C1_rewrite_G@single/sorted_sentence_acc` | 0.432239658 | 701 | 0.432239658 | 701 | 0 | 0.0365737375 | Wilson | No |
| `p15-06/D0_free@single/commit_rate` | 0.0385164051 | 701 | 0.0142653352 | 701 | -0.0242510699 | 0.0144277158 | Wilson | Yes |
| `p15-06/D0_free@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free@single/error_among_commits` | 0 | 27 | 0 | 10 | 0 | 0.0622775149 | Wilson | No |
| `p15-06/D0_free@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free@single/offer_rate` | 0.961483595 | 701 | 0.985734665 | 701 | 0.0242510699 | 0.0144277158 | Wilson | Yes |
| `p15-06/D0_free@single/hallucination_rate` | 0.00687728347 | 4653 | 0.00731812312 | 4646 | 0.000440839644 | 0.00240822971 | Wilson | No |
| `p15-06/D0_free@single/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D0_free@single/sorted_wer` | 0.169197861 | 701 | 0.177326203 | 701 | 0.00812834225 | 0.0152846627 | trial bootstrap | No |
| `p15-06/D0_free@single/sorted_sentence_acc` | 0.427960057 | 701 | 0.416547789 | 701 | -0.0114122682 | 0.036529376 | Wilson | No |
| `p15-06/D1_free_G@single/commit_rate` | 0.0370898716 | 701 | 0.0213980029 | 701 | -0.0156918688 | 0.0141778425 | Wilson | Yes |
| `p15-06/D1_free_G@single/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D1_free_G@single/error_among_commits` | 0 | 26 | 0 | 15 | 0 | 0.0643644609 | Wilson | No |
| `p15-06/D1_free_G@single/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.00272505169 | Wilson | No |
| `p15-06/D1_free_G@single/offer_rate` | 0.962910128 | 701 | 0.978601997 | 701 | 0.0156918688 | 0.0141778425 | Wilson | Yes |
| `p15-06/D1_free_G@single/hallucination_rate` | 0.00385273973 | 4672 | 0.00299401198 | 4676 | -0.00085872775 | 0.00182186404 | Wilson | No |
| `p15-06/D1_free_G@single/blocked_rate` | 0.00570613409 | 701 | 0 | 701 | -0.00570613409 | 0.00617891144 | Wilson | No |
| `p15-06/D1_free_G@single/sorted_wer` | 0.162352941 | 701 | 0.166417112 | 701 | 0.00406417112 | 0.0150957081 | trial bootstrap | No |
| `p15-06/D1_free_G@single/sorted_sentence_acc` | 0.443651926 | 701 | 0.440798859 | 701 | -0.00285306705 | 0.0366785428 | Wilson | No |

## Controls

Each entry gives the counted events over the control denominator and the original verdict. Calibration and evaluation remain separate.

| Control | Edit 12 | Edit 8 |
| --- | --- | --- |
| `p15-05/A0_ngram/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/A0_ngram/swapped/unsupported` | 104/701 fail | 99/701 fail |
| `p15-05/A1_ngram_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/B0_rescore/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/swapped/unsupported` | 141/701 fail | 113/701 fail |
| `p15-05/B1_rescore_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/C0_rewrite/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/swapped/unsupported` | 175/701 fail | 130/701 fail |
| `p15-05/C1_rewrite_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/D0_free/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/swapped/unsupported` | 180/701 fail | 121/701 fail |
| `p15-05/D1_free_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/A0_ngram/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/A1_ngram_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/B0_rescore/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/B1_rescore_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C0_rewrite/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C1_rewrite_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/D0_free/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/D1_free_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/B1_rescore_G@most_right/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@most_right/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C1_rewrite_G@most_right/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@most_right/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/A0_ngram@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A0_ngram@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/A1_ngram_G@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/A1_ngram_G@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/B0_rescore@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B0_rescore@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/B1_rescore_G@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C0_rewrite@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C0_rewrite@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C1_rewrite_G@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/D0_free@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D0_free@single/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/D1_free_G@single/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/D1_free_G@single/swapped/unsupported` | 0/701 pass | 0/701 pass |

## Descriptive checks

Swap counts and other diagnostics are outside the effect tally.

| Quantity | Edit 12 | Edit 8 |
| --- | --- | --- |
| `p15-05/A0_ngram/swapped/commits` | 104 | 99 |
| `p15-05/A0_ngram/swapped/leak` | 87 | 84 |
| `p15-05/A1_ngram_G/swapped/commits` | 0 | 0 |
| `p15-05/A1_ngram_G/swapped/leak` | 0 | 0 |
| `p15-05/B0_rescore/swapped/commits` | 141 | 113 |
| `p15-05/B0_rescore/swapped/leak` | 131 | 105 |
| `p15-05/B1_rescore_G/swapped/commits` | 0 | 0 |
| `p15-05/B1_rescore_G/swapped/leak` | 0 | 0 |
| `p15-05/C0_rewrite/swapped/commits` | 175 | 130 |
| `p15-05/C0_rewrite/swapped/leak` | 157 | 119 |
| `p15-05/C1_rewrite_G/swapped/commits` | 0 | 0 |
| `p15-05/C1_rewrite_G/swapped/leak` | 0 | 0 |
| `p15-05/D0_free/swapped/commits` | 180 | 121 |
| `p15-05/D0_free/swapped/leak` | 162 | 115 |
| `p15-05/D1_free_G/swapped/commits` | 0 | 0 |
| `p15-05/D1_free_G/swapped/leak` | 0 | 0 |
| `p15-06/A0_ngram/swapped/commits` | 0 | 0 |
| `p15-06/A0_ngram/swapped/leak` | 0 | 0 |
| `p15-06/A1_ngram_G/swapped/commits` | 0 | 0 |
| `p15-06/A1_ngram_G/swapped/leak` | 0 | 0 |
| `p15-06/B0_rescore/swapped/commits` | 0 | 0 |
| `p15-06/B0_rescore/swapped/leak` | 0 | 0 |
| `p15-06/B1_rescore_G/swapped/commits` | 0 | 0 |
| `p15-06/B1_rescore_G/swapped/leak` | 0 | 0 |
| `p15-06/C0_rewrite/swapped/commits` | 0 | 0 |
| `p15-06/C0_rewrite/swapped/leak` | 0 | 0 |
| `p15-06/C1_rewrite_G/swapped/commits` | 0 | 0 |
| `p15-06/C1_rewrite_G/swapped/leak` | 0 | 0 |
| `p15-06/D0_free/swapped/commits` | 0 | 0 |
| `p15-06/D0_free/swapped/leak` | 0 | 0 |
| `p15-06/D1_free_G/swapped/commits` | 0 | 0 |
| `p15-06/D1_free_G/swapped/leak` | 0 | 0 |
| `p15-06/B1_rescore_G@most_right/swapped/commits` | 0 | 0 |
| `p15-06/B1_rescore_G@most_right/swapped/leak` | 0 | 0 |
| `p15-06/C1_rewrite_G@most_right/swapped/commits` | 0 | 0 |
| `p15-06/C1_rewrite_G@most_right/swapped/leak` | 0 | 0 |
| `p15-06/A0_ngram@single/swapped/commits` | 0 | 0 |
| `p15-06/A0_ngram@single/swapped/leak` | 0 | 0 |
| `p15-06/A1_ngram_G@single/swapped/commits` | 0 | 0 |
| `p15-06/A1_ngram_G@single/swapped/leak` | 0 | 0 |
| `p15-06/B0_rescore@single/swapped/commits` | 0 | 0 |
| `p15-06/B0_rescore@single/swapped/leak` | 0 | 0 |
| `p15-06/B1_rescore_G@single/swapped/commits` | 0 | 0 |
| `p15-06/B1_rescore_G@single/swapped/leak` | 0 | 0 |
| `p15-06/C0_rewrite@single/swapped/commits` | 0 | 0 |
| `p15-06/C0_rewrite@single/swapped/leak` | 0 | 0 |
| `p15-06/C1_rewrite_G@single/swapped/commits` | 0 | 0 |
| `p15-06/C1_rewrite_G@single/swapped/leak` | 0 | 0 |
| `p15-06/D0_free@single/swapped/commits` | 0 | 0 |
| `p15-06/D0_free@single/swapped/leak` | 0 | 0 |
| `p15-06/D1_free_G@single/swapped/commits` | 0 | 0 |
| `p15-06/D1_free_G@single/swapped/leak` | 0 | 0 |
