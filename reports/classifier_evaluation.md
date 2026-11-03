# Classifier evaluation

Held-out grouped test; random seed 42.

Samples: {'train': 2678, 'validation': 893, 'test': 893}
Accuracy: 0.9955; macro F1: 0.9944.
Majority baseline accuracy: 0.2150; macro F1: 0.0506.

Word/character TF-IDF + balanced Logistic Regression. Groups join character 3–5 gram cosine similarities >= 0.82 and all synthetic template variants. Groups never cross splits. Arbitrary paraphrases may still remain.

Review threshold: 0.350. Validation selection: {'threshold': 0.35, 'coverage': 0.9955207166853304, 'accuracy': 0.9876265466816648, 'accepted': 889}.
Raw probabilities are NOT calibrated. Threshold selected on validation data; accuracy is not an answer-reliability score.

```text
                 precision    recall  f1-score   support

        Account       0.99      0.99      0.99       192
       Delivery       0.99      1.00      0.99        96
General Support       1.00      1.00      1.00       128
          Order       0.99      0.99      0.99       192
        Payment       1.00      1.00      1.00       141
         Refund       1.00      1.00      1.00        96
   Subscription       1.00      0.96      0.98        48

       accuracy                           1.00       893
      macro avg       1.00      0.99      0.99       893
   weighted avg       1.00      1.00      1.00       893

```

## Confusion matrix (rows = true, columns = predicted)

| True / predicted | Account | Delivery | General Support | Order | Payment | Refund | Subscription |
|---|---|---|---|---|---|---|---|
| Account | 191 | 0 | 0 | 1 | 0 | 0 | 0 |
| Delivery | 0 | 96 | 0 | 0 | 0 | 0 | 0 |
| General Support | 0 | 0 | 128 | 0 | 0 | 0 | 0 |
| Order | 0 | 1 | 0 | 191 | 0 | 0 | 0 |
| Payment | 0 | 0 | 0 | 0 | 141 | 0 | 0 |
| Refund | 0 | 0 | 0 | 0 | 0 | 96 | 0 |
| Subscription | 2 | 0 | 0 | 0 | 0 | 0 | 46 |
