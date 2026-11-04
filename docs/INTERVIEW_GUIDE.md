# SmartDesk interview guide

**SmartDesk — AI Customer Support Assistant** helps a support agent classify a complaint, find policy evidence and prepare a cited reply. Explain the actual implementation and its measured limits.

## Thirty-second explanation

SmartDesk routes messages into seven support categories using TF-IDF and Logistic Regression. MiniLM embeddings and FAISS retrieve fictional shop policies. Replies use exact sentence extraction or a real local Qwen model, with source-linked validation and fallback. I verified 130 tests and fresh setup, repaired observed retrieval failures, and froze the implementation before a new 200-case evaluation. That evaluation also preserves failures, so I can explain the difference between finding a document and giving a reliable answer.

## One-minute explanation

SmartDesk helps a support agent identify an issue, choose a department and prepare a policy-grounded reply. A trained word/character TF-IDF and Logistic Regression pipeline predicts one of seven categories. Separate pretrained MiniLM embeddings and lexical ranking search a persisted FAISS policy index. Request facets select specific sections and may combine several policies. The default answer extracts complete sentences and citations. An optional CPU Qwen model produces structured claims that pass schema, source, numeric, condition and NLI checks; failed drafts fall back to extraction. The app cannot inspect an account or issue a refund. I repaired known failures and improved the old 74-case regression from 49 to 70 proxy passes. After freezing code and model, a new 200-case evaluation reached 84.82% classification accuracy on 112 single-intent messages and 146/200 end-to-end proxy passes. Human semantic review remains pending.

## Two-minute explanation

Support agents repeatedly read messages, identify the right team, locate a policy and prepare a response. SmartDesk connects those steps in a readable local Python application.

First, the classifier normalizes text and represents it with word and character TF-IDF features. Logistic Regression predicts seven categories. `Classifier.predict` looks up the chosen category in the configured department dictionary. Tests prove all seven mappings and that changing the dictionary affects an actual prediction. Raw probability and the gap between the leading classes help identify uncertainty; these probabilities are not calibrated answer-confidence scores.

Second, a pretrained MiniLM model embeds the question. A persisted FAISS index stores normalized policy vectors. Dense and lexical candidates are combined. Query normalization and request facets help select the right policy section. This fixed mistakes such as confusing a temporary card authorization with a duplicate charge, overlooking return wording, and returning only one section for subscription-card plus cancellation requests. Explicit feature checks prevent a related account paragraph from establishing two-factor authentication. Uploaded evidence can enable a previously unsupported feature.

Third, extraction selects complete policy sentences while preserving conditions. Real Qwen2.5-1.5B runs on the CPU through llama.cpp. Generated claims must cite supplied evidence IDs. Schema validation, source checks, numeric/qualifier rules and optional NLI screen them. Invalid drafts fall back, and generated answers still request agent review.

The current suite passes 130 tests, including real model/FAISS integration and Streamlit checks. A clean environment retrains and indexes successfully. The old challenge is now development regression and improves from 49 to 70 proxy passes. Its original first run is unchanged. A new 200-case set was created after a code/model/threshold freeze. It contains internally authored policy cases and external crowdsourced OOD questions. Results expose 17 classifier errors, six false abstentions and eight missed abstentions. All failures stay in the report. This is evidence of engineering and evaluation work, with clear limits rather than production-readiness claims.

## Complete architecture

Customer message → validate/normalize → word and character TF-IDF → Logistic Regression → actual department mapping/review → MiniLM query embeddings → FAISS plus lexical candidates → request-specific evidence sections → extraction or local Qwen → schema/source/condition/NLI validation → cited response, fallback and review in Streamlit.

Classification and retrieval are separate branches. The classifier is trained locally; MiniLM, NLI and Qwen are pretrained. The application does not fine-tune those models.

## Why each technology

- **Python:** one readable language for preparation, ML, document handling, inference clients, tests and UI.
- **TF-IDF:** sparse word features capture topic phrases; character n-grams offer some spelling tolerance.
- **Logistic Regression:** fast and understandable for sparse text, with fixed categories and measurable limits. A deep replacement would need stronger independent-data evidence.
- **Embeddings/MiniLM:** dense 384-dimensional vectors represent semantic similarity, connecting related wording. Similarity alone does not establish answerability.
- **FAISS:** a flat exact inner-product index is adequate for this small bounded corpus. Unit-normalized vector inner product equals cosine similarity.
- **RAG:** retrieves external knowledge before answering. The default extraction path also uses retrieval without text generation.
- **Local Qwen:** demonstrates real CPU inference without a paid API. It generates text; the classifier chooses a fixed label.
- **Pydantic and grounding checks:** constrain structure and source references, then screen claims. They reduce covered risks without proving universal truth.
- **NLI:** predicts entailment/neutrality/contradiction for a text pair. Its scores can be wrong and are not factual guarantees.
- **Streamlit:** a small local interface with session state and testable workflows, without an unnecessary service layer.
- **Precision/recall/F1:** precision measures correctness among predictions of a class; recall measures how many true members were found. F1 is their harmonic mean; macro F1 gives each class equal weight.

Synthetic templates share wording and boundaries. Their 98.77% test accuracy does not establish performance on unfamiliar real customer messages. The new final classification score is 84.82% on a different, internally authored set and must be described with that context.

## Thirty cross-questions

1. **What did you train?** The TF-IDF/Logistic Regression classifier. Embedding, NLI and Qwen weights are pretrained.
2. **How much classifier data is used?** 4,842 synthetic rows, split into 3,056 train, 893 validation and 893 test.
3. **Where does it come from?** A pinned Bitext synthetic intent dataset plus documented project-authored supplements under CDLA-Sharing-1.0.
4. **How is leakage reduced?** Normalized duplicates, near-duplicate groups and template families stay together; new families are screened against base validation/test and added only to training.
5. **Are final examples training data?** No. The new 200-case dataset is excluded from training and selection.
6. **Which classifier was selected?** Word 1–2 grams, character 3–5 grams, Logistic Regression C=4 without class weighting, selected in the earlier upgrade.
7. **Did this pass improve classifier weights?** No. It retains the fitted model and thresholds, isolating retrieval, answerability and review changes.
8. **Does routing actually execute?** Yes. `Classifier.predict` reads `DEPARTMENTS[category]`; seven real predictions and a dictionary-mutation test verify it.
9. **How is uncertainty handled?** Raw probability below 0.35, top-two margin below 0.20, topic disagreement, multiple requests and insufficient evidence can flag review.
10. **Are confidence scores calibrated?** No. They are not probabilities that an answer is correct.
11. **What happens on unknown intent?** The classifier still selects a known label; separate scope/evidence checks may abstain. There is no trained unknown class.
12. **How does hybrid retrieval rank?** It unions dense and lexical candidates, then combines dense cosine at 0.4 and lexical cosine at 0.6.
13. **Why use section hints?** A broad Account or Subscription query can rank a related but wrong section; an identified operation prefers its specific section.
14. **Are those hints hardcoded answers?** No. They identify policy operations/sections; answers come from retrieved text. The finite domain rules can still miss unfamiliar requests.
15. **Can it answer several issues?** It can select multiple facets within one or several categories, but some conjunction and negation cases still fail.
16. **What proves answerability?** No single score proves it. Sufficiency, explicit requested-feature evidence and covered conflict checks screen it; failures remain.
17. **Can new uploads support a previously missing feature?** Yes. Tests add actual two-factor, student-discount and return-destination policy evidence and verify cited answers.
18. **How are chunks made?** Target 110 words, preserve full sentences, overlap one sentence when it fits, reject individual sentences over 220 words.
19. **When is the index rebuilt?** Changed file/settings/model-revision fingerprints or explicit rebuild; unchanged vectors are reused.
20. **Which Qwen model ran?** Qwen2.5-1.5B-Instruct Q4_K_M through llama.cpp b11960, four CPU threads on an i5-13450HX with 16 GB RAM.
21. **Did current generated answers all pass?** No. Six real drafts returned; two passed and four fell back. The accepted drafts contained five exact-sentence claims and no accepted paraphrases.
22. **Are paraphrases implemented?** Yes, with source-linked claims and optional real NLI screening. Their current smoke acceptance is zero; the previous release's accepted paraphrases are preserved historically.
23. **Why were drafts rejected?** Observed examples strengthened a conditional refund deadline, inferred shipment status, or failed entailment/condition checks. The safeguards were retained.
24. **Can it inspect a refund or bank balance?** No. It provides policy guidance and can direct the user to authenticated support. Some private-state phrasings are still missed.
25. **Are citations checked?** Source IDs, document/section/page and sentence spans must match actual retrieved evidence. Traceability does not prove relevance or completeness.
26. **Are uploads isolated?** Each session owns a temporary PolicyWorkspace and uploaded index. Cached read-only models are shared.
27. **Which file limits apply?** 5 MB/file, 20 documents/20 MB, 200,000 extracted characters, 600 passages, 100 PDF pages, eight-second PDF process deadline.
28. **What do tests prove?** Covered contracts and regressions, using real models/FAISS and Streamlit tests. Provider mocks test failure handling, not actual inference. There are 130 passing tests.
29. **Is the final set independently human-reviewed?** No. It has 168 agent-authored cases and 32 external crowdsourced OOD texts. SmartDesk annotations/scope mapping are agent-authored, and the real-review queue remains blank.
30. **What should improve next?** Evidence sufficiency, clause/negation handling, unknown requests, semantic conflict detection and independent human-reviewed evaluation, using the preserved failures as development data next time.

## Actual code walkthrough

1. `app.py`: cached read-only resources, session state, uploads, Analyze request, results, citations, history and analytics.
2. `src/classifier.py`: `Classifier.predict`, category probabilities, margin, alternatives and actual department lookup. `src/config.py` holds `DEPARTMENTS`.
3. `src/pipeline.py`: `SupportPipeline.analyze` coordinates routing, facets, retrieval, detail coverage, scope, conflict, generation, fallback and review metadata.
4. `src/evidence.py`: `normalize_query`, `request_facets`, `requested_details`, `sufficient`, `relevant_sentences` and `policy_conflicts`. These are finite domain rules, not semantic proofs.
5. `src/retriever.py`: `fingerprint`, `Retriever.search` and `search_facet` reuse FAISS, combine candidates and prefer identified sections.
6. `src/document_loader.py` and `src/uploads.py`: bounded extraction, PDF child-process supervision, sentence-safe chunks, source metadata and session-local workspaces.
7. `src/llm_service.py`: source-linked Pydantic schema, system prompt and local/Ollama/cloud adapters. `src/grounding.py`: numeric/condition/source and optional NLI checks. `src/response_generator.py`: citation rendering and fallback.
8. `scripts/train.py`: grouped data preparation, train-only supplement screening, the earlier model comparison and threshold selection. It does not read final_v2 labels.
9. `scripts/reliability_eval.py`: source/model manifest, freeze-before-data, first-use preservation, regression/replay labels, actual metrics and blank review queue. `scripts/prepare_final_external.py`: predeclared licensed sampling.
10. `tests/test_reliability.py`: all seven routes, runtime lookup, wrong-route review, specific-section regressions, uploaded new-feature evidence and partial answers.

Open `reports/reliability_v2_final.json` for per-category precision/recall and confusion matrix, and `reports/reliability_v2_failures.md` for all 54 failed proxy cases. Explain one actual failure as well as a repaired demonstration.

## Numbers and their limits

| Evaluation | Actual result |
|---|---:|
| Synthetic classifier test | 98.77%, macro F1 0.9807, 893 rows |
| Original 74-case challenge, now tuned regression | 49 → 70 proxy passes; 40/44 classifications unchanged |
| New first-use final classification | 95/112 = 84.82%, macro F1 0.8488 |
| New final retrieval Hit@1 / Hit@3 | 92.42% / 98.48%, 132 annotated cases |
| New final answerable coverage | 125/131; six false abstentions |
| New final correct abstentions | 61/69; eight misses |
| New final end-to-end proxy | 146/200 = 73%; internal 115/168, external 31/32 |
| Real human semantic reviews | 0; rubric and queue pending |

The original challenge is now development data. The new set was created after the code/model/threshold freeze, and no tuning followed its results. Internal authorship, finite annotations and small slices limit generalization. Do not describe proxy support, zero checked unsafe patterns or complete source traceability as proof of zero hallucinations.

The current browser check observed the renamed UI and cited multi-policy answer. The native PDF chooser check was interrupted by automation URL verification. PDF parsing/upload isolation and analytics/history/reset passed integration/AppTest checks; older real screenshots remain labeled historical.

For enterprise use, first obtain appropriate independent data and real semantic reviewers, then improve answerability and conflict/version management. Authentication, permissions, audit/retention rules, live integrations and load testing would need separate implementation. None is an existing feature.
