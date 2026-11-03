# Classifier evaluation

Same original grouped 893-row validation/test sets. Candidate selection uses validation and 32-case development labels only, never the final challenge. Supplement is train-only.

Selected: unweighted_C4. Samples: {'train': 3056, 'validation': 893, 'test': 893}.
Accuracy: 0.987682; macro F1: 0.980734.
Majority baseline accuracy: 0.215006; macro F1: 0.050560.

Training supplement: {'authored_rows': 378, 'included_rows': 378, 'families_rejected_for_near_similarity_to_validation_or_test': 0, 'screen_cosine_threshold': 0.82, 'assignment': 'training only; original validation/test unchanged'}

Review threshold: 0.35; top-two margin: 0.2. Selection: {'threshold': 0.35, 'margin': 0.2, 'validation_coverage': 0.9966405375139977, 'validation_accuracy': 0.996629213483146, 'validation_accepted': 890, 'development_coverage': 0.8260869565217391, 'development_accuracy': 0.9473684210526315, 'development_accepted': 19, 'development_95_percent_target_met': False}
Raw probabilities are NOT calibrated. Score and margin thresholds use validation and development labels. They are not probabilities that an answer is reliable.

```text
                 precision    recall  f1-score   support

        Account       0.97      0.99      0.98       192
       Delivery       0.99      0.99      0.99        96
General Support       0.98      1.00      0.99       128
          Order       0.99      0.99      0.99       192
        Payment       1.00      1.00      1.00       141
         Refund       1.00      1.00      1.00        96
   Subscription       1.00      0.83      0.91        48

       accuracy                           0.99       893
      macro avg       0.99      0.97      0.98       893
   weighted avg       0.99      0.99      0.99       893

```

## Confusion matrix (rows true, columns predicted)

| True / predicted | Account | Delivery | General Support | Order | Payment | Refund | Subscription |
|---|---|---|---|---|---|---|---|
| Account | 191 | 0 | 0 | 1 | 0 | 0 | 0 |
| Delivery | 0 | 95 | 0 | 1 | 0 | 0 | 0 |
| General Support | 0 | 0 | 128 | 0 | 0 | 0 | 0 |
| Order | 0 | 1 | 0 | 191 | 0 | 0 | 0 |
| Payment | 0 | 0 | 0 | 0 | 141 | 0 | 0 |
| Refund | 0 | 0 | 0 | 0 | 0 | 96 | 0 |
| Subscription | 6 | 0 | 2 | 0 | 0 | 0 | 40 |
