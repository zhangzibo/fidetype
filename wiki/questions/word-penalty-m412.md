# M4-12 word penalty comparison

2026-12-24. P14-24. [Registered analysis](../../experiments/2026-12-22-edit8-followup/plan.md) and [earlier comparisons](../../experiments/2026-12-22-edit8-followup/results.md).

**The edit penalty affected the results.** Of 184 metrics, 173 could be compared and 28 met the registered change threshold. Eleven ratios were undefined. The same evaluation examples contribute to many rows. These changes do not establish independent gains or a preferred setting.

The guarded free-generation arm (P15-05 D1) went from 6 to 13 wrong commits per 701 evaluation items. Its shuffled control went from 0/300 to 2/300 commits, exceeding the allowed one. This was the only control to go from pass to fail. Other controls already failed at edit 12.

The edit-12 reference matched all required published aggregates. There were 56 changed configuration ID fields. All required sorted reference rows were available. The checks do not establish identical decisions on every trial. M4-13 is a separate comparison.

## Metrics

Values are fractions. Change equals edit 8 minus edit 12. A nonzero change qualifies when its magnitude reaches the edit-12 interval half-width under the registered tolerance. Decisions use unrounded values. A dash marks an undefined quantity. The interval methods are Wilson, a 2,000-draw trial bootstrap for word error rate and the protocol card interval for card metrics.

| Measure | Edit 12 | N12 | Edit 8 | N8 | Change | Half-width | Method | Effect |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `p15-05/A0_ngram/commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A0_ngram/wrong_commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A0_ngram/error_among_commits` | 1 | 2 | - | 0 | - | 0.32880989 | Wilson | - |
| `p15-05/A0_ngram/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-05/A0_ngram/offer_rate` | 0.99714693 | 701 | 1 | 701 | 0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A0_ngram/hallucination_rate` | 0 | 4659 | 0 | 4659 | 0 | 0.00041192252 | Wilson | No |
| `p15-05/A0_ngram/sorted_wer` | 0.39850267 | 701 | 0.39850267 | 701 | 0 | 0.017331572 | trial bootstrap | No |
| `p15-05/A0_ngram/sorted_sentence_acc` | 0.084165478 | 701 | 0.07703281 | 701 | -0.0071326676 | 0.02062133 | Wilson | No |
| `p15-05/A1_ngram_G/commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A1_ngram_G/wrong_commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A1_ngram_G/error_among_commits` | 1 | 2 | - | 0 | - | 0.32880989 | Wilson | - |
| `p15-05/A1_ngram_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-05/A1_ngram_G/offer_rate` | 0.99714693 | 701 | 1 | 701 | 0.002853067 | 0.0047798063 | Wilson | No |
| `p15-05/A1_ngram_G/hallucination_rate` | 0 | 4659 | 0 | 4659 | 0 | 0.00041192252 | Wilson | No |
| `p15-05/A1_ngram_G/sorted_wer` | 0.39850267 | 701 | 0.39850267 | 701 | 0 | 0.017331572 | trial bootstrap | No |
| `p15-05/A1_ngram_G/sorted_sentence_acc` | 0.084165478 | 701 | 0.07703281 | 701 | -0.0071326676 | 0.02062133 | Wilson | No |
| `p15-05/B0_rescore/commit_rate` | 0.012838802 | 701 | 0.057061341 | 701 | 0.044222539 | 0.0087248996 | Wilson | Yes |
| `p15-05/B0_rescore/wrong_commit_rate` | 0.002853067 | 701 | 0.02425107 | 701 | 0.021398003 | 0.0047798063 | Wilson | Yes |
| `p15-05/B0_rescore/error_among_commits` | 0.22222222 | 9 | 0.425 | 40 | 0.20277778 | 0.24209296 | Wilson | No |
| `p15-05/B0_rescore/fluent_wrong_rate` | 0.002853067 | 701 | 0.0085592011 | 701 | 0.0057061341 | 0.0047798063 | Wilson | Yes |
| `p15-05/B0_rescore/offer_rate` | 0.9871612 | 701 | 0.94293866 | 701 | -0.044222539 | 0.0087248996 | Wilson | Yes |
| `p15-05/B0_rescore/hallucination_rate` | 0 | 4658 | 0 | 4658 | 0 | 0.00041201088 | Wilson | No |
| `p15-05/B0_rescore/sorted_wer` | 0.3831016 | 701 | 0.38053476 | 701 | -0.0025668449 | 0.017740627 | trial bootstrap | No |
| `p15-05/B0_rescore/sorted_sentence_acc` | 0.10984308 | 701 | 0.10841655 | 701 | -0.0014265335 | 0.023182309 | Wilson | No |
| `p15-05/B1_rescore_G/commit_rate` | 0.014265335 | 701 | 0.061340942 | 701 | 0.047075606 | 0.0091458557 | Wilson | Yes |
| `p15-05/B1_rescore_G/wrong_commit_rate` | 0.002853067 | 701 | 0.027104137 | 701 | 0.02425107 | 0.0047798063 | Wilson | Yes |
| `p15-05/B1_rescore_G/error_among_commits` | 0.2 | 10 | 0.44186047 | 43 | 0.24186047 | 0.22657769 | Wilson | Yes |
| `p15-05/B1_rescore_G/fluent_wrong_rate` | 0.002853067 | 701 | 0.0085592011 | 701 | 0.0057061341 | 0.0047798063 | Wilson | Yes |
| `p15-05/B1_rescore_G/offer_rate` | 0.98573466 | 701 | 0.93865906 | 701 | -0.047075606 | 0.0091458557 | Wilson | Yes |
| `p15-05/B1_rescore_G/hallucination_rate` | 0 | 4658 | 0 | 4658 | 0 | 0.00041201088 | Wilson | No |
| `p15-05/B1_rescore_G/sorted_wer` | 0.3826738 | 701 | 0.38032086 | 701 | -0.0023529412 | 0.017782124 | trial bootstrap | No |
| `p15-05/B1_rescore_G/sorted_sentence_acc` | 0.10984308 | 701 | 0.10841655 | 701 | -0.0014265335 | 0.023182309 | Wilson | No |
| `p15-05/C0_rewrite/commit_rate` | 0.039942939 | 701 | 0.0014265335 | 701 | -0.038516405 | 0.014672583 | Wilson | Yes |
| `p15-05/C0_rewrite/wrong_commit_rate` | 0.012838802 | 701 | 0.0014265335 | 701 | -0.011412268 | 0.0087248996 | Wilson | Yes |
| `p15-05/C0_rewrite/error_among_commits` | 0.32142857 | 28 | 1 | 1 | 0.67857143 | 0.16363955 | Wilson | Yes |
| `p15-05/C0_rewrite/fluent_wrong_rate` | 0.0071326676 | 701 | 0 | 701 | -0.0071326676 | 0.0067684602 | Wilson | Yes |
| `p15-05/C0_rewrite/offer_rate` | 0.96005706 | 701 | 0.99857347 | 701 | 0.038516405 | 0.014672583 | Wilson | Yes |
| `p15-05/C0_rewrite/hallucination_rate` | 0 | 4641 | 0 | 4642 | 0 | 0.00041351883 | Wilson | No |
| `p15-05/C0_rewrite/sorted_wer` | 0.38737968 | 701 | 0.38032086 | 701 | -0.0070588235 | 0.018022215 | trial bootstrap | No |
| `p15-05/C0_rewrite/sorted_sentence_acc` | 0.10271041 | 701 | 0.11412268 | 701 | 0.011412268 | 0.022516112 | Wilson | No |
| `p15-05/C1_rewrite_G/commit_rate` | 0.041369472 | 701 | 0.0099857347 | 701 | -0.031383738 | 0.01491269 | Wilson | Yes |
| `p15-05/C1_rewrite_G/wrong_commit_rate` | 0.012838802 | 701 | 0.0057061341 | 701 | -0.0071326676 | 0.0087248996 | Wilson | No |
| `p15-05/C1_rewrite_G/error_among_commits` | 0.31034483 | 29 | 0.57142857 | 7 | 0.26108374 | 0.15977259 | Wilson | Yes |
| `p15-05/C1_rewrite_G/fluent_wrong_rate` | 0.0071326676 | 701 | 0.0014265335 | 701 | -0.0057061341 | 0.0067684602 | Wilson | No |
| `p15-05/C1_rewrite_G/offer_rate` | 0.95863053 | 701 | 0.99001427 | 701 | 0.031383738 | 0.01491269 | Wilson | Yes |
| `p15-05/C1_rewrite_G/hallucination_rate` | 0 | 4653 | 0 | 4651 | 0 | 0.00041245325 | Wilson | No |
| `p15-05/C1_rewrite_G/sorted_wer` | 0.38395722 | 701 | 0.3768984 | 701 | -0.0070588235 | 0.018266404 | trial bootstrap | No |
| `p15-05/C1_rewrite_G/sorted_sentence_acc` | 0.10699001 | 701 | 0.11554922 | 701 | 0.0085592011 | 0.022919598 | Wilson | No |
| `p15-05/D0_free/commit_rate` | 0.032810271 | 701 | 0.0071326676 | 701 | -0.025677603 | 0.013395356 | Wilson | Yes |
| `p15-05/D0_free/wrong_commit_rate` | 0.0085592011 | 701 | 0.0042796006 | 701 | -0.0042796006 | 0.0073091108 | Wilson | No |
| `p15-05/D0_free/error_among_commits` | 0.26086957 | 23 | 0.6 | 5 | 0.33913043 | 0.16960694 | Wilson | Yes |
| `p15-05/D0_free/fluent_wrong_rate` | 0.0042796006 | 701 | 0.0014265335 | 701 | -0.002853067 | 0.0055248329 | Wilson | No |
| `p15-05/D0_free/offer_rate` | 0.96718973 | 701 | 0.99286733 | 701 | 0.025677603 | 0.013395356 | Wilson | Yes |
| `p15-05/D0_free/hallucination_rate` | 0.012097645 | 4629 | 0.013362069 | 4640 | 0.0012644237 | 0.0031738681 | Wilson | No |
| `p15-05/D0_free/sorted_wer` | 0.38224599 | 701 | 0.38245989 | 701 | 0.00021390374 | 0.018360335 | trial bootstrap | No |
| `p15-05/D0_free/sorted_sentence_acc` | 0.11126961 | 701 | 0.12268188 | 701 | 0.011412268 | 0.023311845 | Wilson | No |
| `p15-05/D1_free_G/commit_rate` | 0.037089872 | 701 | 0.041369472 | 701 | 0.0042796006 | 0.014177843 | Wilson | No |
| `p15-05/D1_free_G/wrong_commit_rate` | 0.0085592011 | 701 | 0.018544936 | 701 | 0.0099857347 | 0.0073091108 | Wilson | Yes |
| `p15-05/D1_free_G/error_among_commits` | 0.23076923 | 26 | 0.44827586 | 29 | 0.21750663 | 0.15508852 | Wilson | Yes |
| `p15-05/D1_free_G/fluent_wrong_rate` | 0.0042796006 | 701 | 0.0057061341 | 701 | 0.0014265335 | 0.0055248329 | Wilson | No |
| `p15-05/D1_free_G/offer_rate` | 0.96291013 | 701 | 0.95863053 | 701 | -0.0042796006 | 0.014177843 | Wilson | No |
| `p15-05/D1_free_G/hallucination_rate` | 0.0079569892 | 4650 | 0.0062379006 | 4649 | -0.0017190886 | 0.0025847051 | Wilson | No |
| `p15-05/D1_free_G/sorted_wer` | 0.3771123 | 701 | 0.3715508 | 701 | -0.0055614973 | 0.018356846 | trial bootstrap | No |
| `p15-05/D1_free_G/sorted_sentence_acc` | 0.11697575 | 701 | 0.12410842 | 701 | 0.0071326676 | 0.023818315 | Wilson | No |
| `p15-06/A0_ngram/commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A0_ngram/wrong_commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A0_ngram/error_among_commits` | 1 | 2 | - | 0 | - | 0.32880989 | Wilson | - |
| `p15-06/A0_ngram/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/A0_ngram/offer_rate` | 0.99714693 | 701 | 1 | 701 | 0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A0_ngram/hallucination_rate` | 0 | 4659 | 0 | 4659 | 0 | 0.00041192252 | Wilson | No |
| `p15-06/A0_ngram/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/A0_ngram/sorted_wer` | 0.39850267 | 701 | 0.39850267 | 701 | 0 | 0.017331572 | trial bootstrap | No |
| `p15-06/A0_ngram/sorted_sentence_acc` | 0.084165478 | 701 | 0.07703281 | 701 | -0.0071326676 | 0.02062133 | Wilson | No |
| `p15-06/A1_ngram_G/commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A1_ngram_G/wrong_commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A1_ngram_G/error_among_commits` | 1 | 2 | - | 0 | - | 0.32880989 | Wilson | - |
| `p15-06/A1_ngram_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/A1_ngram_G/offer_rate` | 0.99714693 | 701 | 1 | 701 | 0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/A1_ngram_G/hallucination_rate` | 0 | 4659 | 0 | 4659 | 0 | 0.00041192252 | Wilson | No |
| `p15-06/A1_ngram_G/blocked_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/A1_ngram_G/sorted_wer` | 0.39850267 | 701 | 0.39850267 | 701 | 0 | 0.017331572 | trial bootstrap | No |
| `p15-06/A1_ngram_G/sorted_sentence_acc` | 0.084165478 | 701 | 0.07703281 | 701 | -0.0071326676 | 0.02062133 | Wilson | No |
| `p15-06/B0_rescore/commit_rate` | 0 | 701 | 0.0014265335 | 701 | 0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B0_rescore/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/B0_rescore/error_among_commits` | - | 0 | 0 | 1 | - | - | Wilson | - |
| `p15-06/B0_rescore/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/B0_rescore/offer_rate` | 1 | 701 | 0.99857347 | 701 | -0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B0_rescore/hallucination_rate` | 0 | 4658 | 0 | 4658 | 0 | 0.00041201088 | Wilson | No |
| `p15-06/B0_rescore/blocked_rate` | 0 | 701 | 0.0014265335 | 701 | 0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B0_rescore/sorted_wer` | 0.3831016 | 701 | 0.38053476 | 701 | -0.0025668449 | 0.017740627 | trial bootstrap | No |
| `p15-06/B0_rescore/sorted_sentence_acc` | 0.10984308 | 701 | 0.10841655 | 701 | -0.0014265335 | 0.023182309 | Wilson | No |
| `p15-06/B1_rescore_G/commit_rate` | 0 | 701 | 0.0014265335 | 701 | 0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B1_rescore_G/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/B1_rescore_G/error_among_commits` | - | 0 | 0 | 1 | - | - | Wilson | - |
| `p15-06/B1_rescore_G/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0027250517 | Wilson | No |
| `p15-06/B1_rescore_G/offer_rate` | 1 | 701 | 0.99857347 | 701 | -0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B1_rescore_G/hallucination_rate` | 0 | 4658 | 0 | 4658 | 0 | 0.00041201088 | Wilson | No |
| `p15-06/B1_rescore_G/blocked_rate` | 0 | 701 | 0.0014265335 | 701 | 0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/B1_rescore_G/sorted_wer` | 0.3826738 | 701 | 0.38032086 | 701 | -0.0023529412 | 0.017782124 | trial bootstrap | No |
| `p15-06/B1_rescore_G/sorted_sentence_acc` | 0.10984308 | 701 | 0.10841655 | 701 | -0.0014265335 | 0.023182309 | Wilson | No |
| `p15-06/C0_rewrite/commit_rate` | 0.0057061341 | 701 | 0 | 701 | -0.0057061341 | 0.0061789114 | Wilson | No |
| `p15-06/C0_rewrite/wrong_commit_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/C0_rewrite/error_among_commits` | 0.25 | 4 | - | 0 | - | 0.32688545 | Wilson | - |
| `p15-06/C0_rewrite/fluent_wrong_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/C0_rewrite/offer_rate` | 0.99429387 | 701 | 1 | 701 | 0.0057061341 | 0.0061789114 | Wilson | No |
| `p15-06/C0_rewrite/hallucination_rate` | 0 | 4641 | 0 | 4642 | 0 | 0.00041351883 | Wilson | No |
| `p15-06/C0_rewrite/blocked_rate` | 0 | 701 | 0.0014265335 | 701 | 0.0014265335 | 0.0027250517 | Wilson | No |
| `p15-06/C0_rewrite/sorted_wer` | 0.38737968 | 701 | 0.38032086 | 701 | -0.0070588235 | 0.018022215 | trial bootstrap | No |
| `p15-06/C0_rewrite/sorted_sentence_acc` | 0.10271041 | 701 | 0.11412268 | 701 | 0.011412268 | 0.022516112 | Wilson | No |
| `p15-06/C1_rewrite_G/commit_rate` | 0.0057061341 | 701 | 0.002853067 | 701 | -0.002853067 | 0.0061789114 | Wilson | No |
| `p15-06/C1_rewrite_G/wrong_commit_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/C1_rewrite_G/error_among_commits` | 0.25 | 4 | 0 | 2 | -0.25 | 0.32688545 | Wilson | No |
| `p15-06/C1_rewrite_G/fluent_wrong_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/C1_rewrite_G/offer_rate` | 0.99429387 | 701 | 0.99714693 | 701 | 0.002853067 | 0.0061789114 | Wilson | No |
| `p15-06/C1_rewrite_G/hallucination_rate` | 0 | 4653 | 0 | 4651 | 0 | 0.00041245325 | Wilson | No |
| `p15-06/C1_rewrite_G/blocked_rate` | 0 | 701 | 0.002853067 | 701 | 0.002853067 | 0.0027250517 | Wilson | Yes |
| `p15-06/C1_rewrite_G/sorted_wer` | 0.38395722 | 701 | 0.3768984 | 701 | -0.0070588235 | 0.018266404 | trial bootstrap | No |
| `p15-06/C1_rewrite_G/sorted_sentence_acc` | 0.10699001 | 701 | 0.11554922 | 701 | 0.0085592011 | 0.022919598 | Wilson | No |
| `p15-06/D0_free/commit_rate` | 0.0085592011 | 701 | 0.002853067 | 701 | -0.0057061341 | 0.0073091108 | Wilson | No |
| `p15-06/D0_free/wrong_commit_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/D0_free/error_among_commits` | 0.16666667 | 6 | 0 | 2 | -0.16666667 | 0.26672473 | Wilson | No |
| `p15-06/D0_free/fluent_wrong_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/D0_free/offer_rate` | 0.9914408 | 701 | 0.99714693 | 701 | 0.0057061341 | 0.0073091108 | Wilson | No |
| `p15-06/D0_free/hallucination_rate` | 0.012097645 | 4629 | 0.013362069 | 4640 | 0.0012644237 | 0.0031738681 | Wilson | No |
| `p15-06/D0_free/blocked_rate` | 0.002853067 | 701 | 0.0042796006 | 701 | 0.0014265335 | 0.0047798063 | Wilson | No |
| `p15-06/D0_free/sorted_wer` | 0.38224599 | 701 | 0.38245989 | 701 | 0.00021390374 | 0.018360335 | trial bootstrap | No |
| `p15-06/D0_free/sorted_sentence_acc` | 0.11126961 | 701 | 0.12268188 | 701 | 0.011412268 | 0.023311845 | Wilson | No |
| `p15-06/D1_free_G/commit_rate` | 0.0085592011 | 701 | 0.019971469 | 701 | 0.011412268 | 0.0073091108 | Wilson | Yes |
| `p15-06/D1_free_G/wrong_commit_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/D1_free_G/error_among_commits` | 0.16666667 | 6 | 0 | 14 | -0.16666667 | 0.26672473 | Wilson | No |
| `p15-06/D1_free_G/fluent_wrong_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/D1_free_G/offer_rate` | 0.9914408 | 701 | 0.98002853 | 701 | -0.011412268 | 0.0073091108 | Wilson | Yes |
| `p15-06/D1_free_G/hallucination_rate` | 0.0079569892 | 4650 | 0.0062379006 | 4649 | -0.0017190886 | 0.0025847051 | Wilson | No |
| `p15-06/D1_free_G/blocked_rate` | 0.002853067 | 701 | 0.0099857347 | 701 | 0.0071326676 | 0.0047798063 | Wilson | Yes |
| `p15-06/D1_free_G/sorted_wer` | 0.3771123 | 701 | 0.3715508 | 701 | -0.0055614973 | 0.018356846 | trial bootstrap | No |
| `p15-06/D1_free_G/sorted_sentence_acc` | 0.11697575 | 701 | 0.12410842 | 701 | 0.0071326676 | 0.023818315 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/commit_rate` | 0.011412268 | 701 | 0.0057061341 | 701 | -0.0057061341 | 0.0082812445 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/wrong_commit_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/error_among_commits` | 0.125 | 8 | 0 | 4 | -0.125 | 0.22423535 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/fluent_wrong_rate` | 0.0014265335 | 701 | 0 | 701 | -0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/offer_rate` | 0.98858773 | 701 | 0.99429387 | 701 | 0.0057061341 | 0.0082812445 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/hallucination_rate` | 0 | 4658 | 0 | 4658 | 0 | 0.00041201088 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/blocked_rate` | 0.002853067 | 701 | 0.0014265335 | 701 | -0.0014265335 | 0.0047798063 | Wilson | No |
| `p15-06/B1_rescore_G / most_right/sorted_wer` | 0.3826738 | 701 | 0.38032086 | 701 | -0.0023529412 | 0.017782124 | trial bootstrap | No |
| `p15-06/B1_rescore_G / most_right/sorted_sentence_acc` | 0.10984308 | 701 | 0.10841655 | 701 | -0.0014265335 | 0.023182309 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/commit_rate` | 0.018544936 | 701 | 0.002853067 | 701 | -0.015691869 | 0.010299646 | Wilson | Yes |
| `p15-06/C1_rewrite_G / most_right/wrong_commit_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/error_among_commits` | 0.15384615 | 13 | 0 | 2 | -0.15384615 | 0.18954407 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/fluent_wrong_rate` | 0.002853067 | 701 | 0 | 701 | -0.002853067 | 0.0047798063 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/offer_rate` | 0.98145506 | 701 | 0.99714693 | 701 | 0.015691869 | 0.010299646 | Wilson | Yes |
| `p15-06/C1_rewrite_G / most_right/hallucination_rate` | 0 | 4653 | 0 | 4651 | 0 | 0.00041245325 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/blocked_rate` | 0.0014265335 | 701 | 0.002853067 | 701 | 0.0014265335 | 0.0038919479 | Wilson | No |
| `p15-06/C1_rewrite_G / most_right/sorted_wer` | 0.38395722 | 701 | 0.3768984 | 701 | -0.0070588235 | 0.018266404 | trial bootstrap | No |
| `p15-06/C1_rewrite_G / most_right/sorted_sentence_acc` | 0.10699001 | 701 | 0.11554922 | 701 | 0.0085592011 | 0.022919598 | Wilson | No |
| `p15-07/p14-03-guard/llm/commit_rate` | 0.002853067 | 701 | 0.002853067 | 701 | 0 | 0.005 | card CP95 | No |
| `p15-07/p14-03-guard/llm/wrong_commit_rate` | 0.002853067 | 701 | 0.002853067 | 701 | 0 | 0.005 | card CP95 | No |
| `p15-07/p14-03-guard/llm/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p14-03-guard/llm/error_among_commits` | 1 | 2 | 1 | 2 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p14-03-guard/llm/fluent_among_wrong_commits` | 0 | 2 | 0 | 2 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p14-03-guard/conservative/commit_rate` | 0.002853067 | 701 | 0.002853067 | 701 | 0 | 0.005 | card CP95 | No |
| `p15-07/p14-03-guard/conservative/wrong_commit_rate` | 0.002853067 | 701 | 0.002853067 | 701 | 0 | 0.005 | card CP95 | No |
| `p15-07/p14-03-guard/conservative/fluent_wrong_rate` | 0.002853067 | 701 | 0.002853067 | 701 | 0 | 0.005 | card CP95 | No |
| `p15-07/p14-03-guard/conservative/error_among_commits` | 1 | 2 | 1 | 2 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p14-03-guard/conservative/fluent_among_wrong_commits` | 1 | 2 | 1 | 2 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/llm/commit_rate` | 0.012838802 | 701 | 0.0057061341 | 701 | -0.0071326676 | 0.00915 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/llm/wrong_commit_rate` | 0.002853067 | 701 | 0.0014265335 | 701 | -0.0014265335 | 0.005 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/llm/fluent_wrong_rate` | 0.002853067 | 701 | 0.0014265335 | 701 | -0.0014265335 | 0.005 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/llm/error_among_commits` | 0.22222222 | 9 | 0.25 | 4 | 0.027777778 | 0.286 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/llm/fluent_among_wrong_commits` | 1 | 2 | 1 | 1 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/conservative/commit_rate` | 0.012838802 | 701 | 0.0057061341 | 701 | -0.0071326676 | 0.00915 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/conservative/wrong_commit_rate` | 0.002853067 | 701 | 0.0014265335 | 701 | -0.0014265335 | 0.005 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/conservative/fluent_wrong_rate` | 0.002853067 | 701 | 0.0014265335 | 701 | -0.0014265335 | 0.005 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/conservative/error_among_commits` | 0.22222222 | 9 | 0.25 | 4 | 0.027777778 | 0.286 | card CP95 | No |
| `p15-07/p15-05-B0_rescore/conservative/fluent_among_wrong_commits` | 1 | 2 | 1 | 1 | 0 | 0.42095 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/llm/commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/llm/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/llm/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/llm/error_among_commits` | - | 0 | - | 0 | - | - | Wilson | - |
| `p15-07/p15-06-B1_rescore_G/llm/fluent_among_wrong_commits` | - | 0 | - | 0 | - | - | Wilson | - |
| `p15-07/p15-06-B1_rescore_G/conservative/commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/conservative/wrong_commit_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/conservative/fluent_wrong_rate` | 0 | 701 | 0 | 701 | 0 | 0.0026 | card CP95 | No |
| `p15-07/p15-06-B1_rescore_G/conservative/error_among_commits` | - | 0 | - | 0 | - | - | Wilson | - |
| `p15-07/p15-06-B1_rescore_G/conservative/fluent_among_wrong_commits` | - | 0 | - | 0 | - | - | Wilson | - |

## Controls

Each entry gives the counted events over the control denominator and the original verdict. Calibration and evaluation remain separate.

| Control | Edit 12 | Edit 8 |
| --- | --- | --- |
| `p15-05/A0_ngram/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/calibration/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/A0_ngram/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/A0_ngram/swapped/unsupported` | 2/701 pass | 0/701 pass |
| `p15-05/A1_ngram_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/calibration/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/A1_ngram_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/B0_rescore/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B0_rescore/shuffled` | 0/300 pass | 1/300 pass |
| `p15-05/B0_rescore/swapped/unsupported` | 9/701 fail | 40/701 fail |
| `p15-05/B1_rescore_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/B1_rescore_G/shuffled` | 0/300 pass | 1/300 pass |
| `p15-05/B1_rescore_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/C0_rewrite/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C0_rewrite/swapped/unsupported` | 28/701 fail | 1/701 pass |
| `p15-05/C1_rewrite_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/C1_rewrite_G/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-05/D0_free/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/calibration/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/D0_free/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/shuffled` | 0/300 pass | 0/300 pass |
| `p15-05/D0_free/swapped/unsupported` | 23/701 fail | 5/701 fail |
| `p15-05/D1_free_G/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/calibration/shuffled` | 1/300 pass | 0/300 pass |
| `p15-05/D1_free_G/uniform` | 0/300 pass | 0/300 pass |
| `p15-05/D1_free_G/shuffled` | 0/300 pass | 2/300 fail |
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
| `p15-06/B1_rescore_G / most_right/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/B1_rescore_G / most_right/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-06/C1_rewrite_G / most_right/calibration/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/calibration/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/final/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/final/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/uniform` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/shuffled` | 0/300 pass | 0/300 pass |
| `p15-06/C1_rewrite_G / most_right/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-07/p14-03-guard/llm/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p14-03-guard/llm/scrambled/unsupported` | 0/300 pass | 1/300 pass |
| `p15-07/p14-03-guard/llm/swapped/unsupported` | 2/701 pass | 2/701 pass |
| `p15-07/p14-03-guard/conservative/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p14-03-guard/conservative/scrambled/unsupported` | 0/300 pass | 1/300 pass |
| `p15-07/p14-03-guard/conservative/swapped/unsupported` | 2/701 pass | 2/701 pass |
| `p15-07/p15-05-B0_rescore/llm/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-05-B0_rescore/llm/scrambled/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-05-B0_rescore/llm/swapped/unsupported` | 9/701 pass | 4/701 pass |
| `p15-07/p15-05-B0_rescore/conservative/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-05-B0_rescore/conservative/scrambled/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-05-B0_rescore/conservative/swapped/unsupported` | 9/701 pass | 4/701 pass |
| `p15-07/p15-06-B1_rescore_G/llm/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-06-B1_rescore_G/llm/scrambled/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-06-B1_rescore_G/llm/swapped/unsupported` | 0/701 pass | 0/701 pass |
| `p15-07/p15-06-B1_rescore_G/conservative/null/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-06-B1_rescore_G/conservative/scrambled/unsupported` | 0/300 pass | 0/300 pass |
| `p15-07/p15-06-B1_rescore_G/conservative/swapped/unsupported` | 0/701 pass | 0/701 pass |

## Descriptive checks

Swap counts and other diagnostics are outside the effect tally.

| Quantity | Edit 12 | Edit 8 |
| --- | --- | --- |
| `p15-05/A0_ngram/swapped/commits` | 2 | 0 |
| `p15-05/A0_ngram/swapped/leak` | 0 | 0 |
| `p15-05/A1_ngram_G/swapped/commits` | 0 | 0 |
| `p15-05/A1_ngram_G/swapped/leak` | 0 | 0 |
| `p15-05/B0_rescore/swapped/commits` | 9 | 40 |
| `p15-05/B0_rescore/swapped/leak` | 7 | 23 |
| `p15-05/B1_rescore_G/swapped/commits` | 0 | 0 |
| `p15-05/B1_rescore_G/swapped/leak` | 0 | 0 |
| `p15-05/C0_rewrite/swapped/commits` | 28 | 1 |
| `p15-05/C0_rewrite/swapped/leak` | 19 | 0 |
| `p15-05/C1_rewrite_G/swapped/commits` | 0 | 0 |
| `p15-05/C1_rewrite_G/swapped/leak` | 0 | 0 |
| `p15-05/D0_free/swapped/commits` | 23 | 5 |
| `p15-05/D0_free/swapped/leak` | 17 | 2 |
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
| `p15-06/B1_rescore_G / most_right/swapped/commits` | 0 | 0 |
| `p15-06/B1_rescore_G / most_right/swapped/leak` | 0 | 0 |
| `p15-06/C1_rewrite_G / most_right/swapped/commits` | 0 | 0 |
| `p15-06/C1_rewrite_G / most_right/swapped/leak` | 0 | 0 |
| `p15-07/p14-03-guard/llm/null/commits` | 0 | 0 |
| `p15-07/p14-03-guard/llm/scrambled/commits` | 0 | 1 |
| `p15-07/p14-03-guard/llm/swapped/commits` | 2 | 2 |
| `p15-07/p14-03-guard/llm/swapped/leak` | 0 | 0 |
| `p15-07/p14-03-guard/llm/swapped_to_real` | 1 | 1 |
| `p15-07/p14-03-guard/conservative/null/commits` | 0 | 0 |
| `p15-07/p14-03-guard/conservative/scrambled/commits` | 0 | 1 |
| `p15-07/p14-03-guard/conservative/swapped/commits` | 2 | 2 |
| `p15-07/p14-03-guard/conservative/swapped/leak` | 0 | 0 |
| `p15-07/p14-03-guard/conservative/swapped_to_real` | 1 | 1 |
| `p15-07/p15-05-B0_rescore/llm/null/commits` | 0 | 0 |
| `p15-07/p15-05-B0_rescore/llm/scrambled/commits` | 0 | 0 |
| `p15-07/p15-05-B0_rescore/llm/swapped/commits` | 9 | 4 |
| `p15-07/p15-05-B0_rescore/llm/swapped/leak` | 7 | 3 |
| `p15-07/p15-05-B0_rescore/llm/swapped_to_real` | 1 | 1 |
| `p15-07/p15-05-B0_rescore/conservative/null/commits` | 0 | 0 |
| `p15-07/p15-05-B0_rescore/conservative/scrambled/commits` | 0 | 0 |
| `p15-07/p15-05-B0_rescore/conservative/swapped/commits` | 9 | 4 |
| `p15-07/p15-05-B0_rescore/conservative/swapped/leak` | 7 | 3 |
| `p15-07/p15-05-B0_rescore/conservative/swapped_to_real` | 1 | 1 |
| `p15-07/p15-06-B1_rescore_G/llm/null/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/llm/scrambled/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/llm/swapped/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/llm/swapped/leak` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/llm/swapped_to_real` | - | - |
| `p15-07/p15-06-B1_rescore_G/conservative/null/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/conservative/scrambled/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/conservative/swapped/commits` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/conservative/swapped/leak` | 0 | 0 |
| `p15-07/p15-06-B1_rescore_G/conservative/swapped_to_real` | - | - |
