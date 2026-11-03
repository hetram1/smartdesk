# Before and after on the same development set

Same 32 development questions and same final annotations/checks applied to recorded pre-upgrade outputs and final outputs. Baseline ranks reconstructed from the original ordered top-three list. This set was used for tuning, not unseen validation.

| Measure | Before | After |
|---|---:|---:|
| classification_accuracy | 0.6190476190476191 | 0.9047619047619048 |
| classification_macro_f1 | 0.5719954648526077 | 0.9007936507936509 |
| retrieval_hit_at_1 | 0.7272727272727273 | 0.8636363636363636 |
| retrieval_hit_at_3 | 0.9545454545454546 | 1.0 |
| correct_evidence_section_selection | 0.6190476190476191 | 0.9523809523809523 |
| correct_abstentions | 6 | 11 |
| false_abstentions | 0 | 0 |
| end_to_end_proxy_passes | 14 | 29 |