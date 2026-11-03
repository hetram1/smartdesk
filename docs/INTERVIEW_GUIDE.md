# SmartDesk interview guide

Use this guide with the actual code open. Explain the system as a local support-agent assistant, and be candid about measured failures. Do not describe it as a production service, a fine-tuned LLM, or an account-access tool.

## 30-second explanation

SmartDesk classifies a support message into seven categories, assigns a department, and retrieves the fictional shop's policies. It uses TF-IDF and Logistic Regression for classification, MiniLM embeddings and FAISS for retrieval, and either exact sentence extraction or a local Qwen model for the reply. Sources and review reasons are visible. The project has 101 passing automated tests, real local inference, and an honest held-out challenge that also records the remaining failures.

## 60-second explanation

SmartDesk helps a support agent turn a customer complaint into a proposed route and a policy-grounded reply. A TF-IDF and Logistic Regression pipeline predicts the issue category. Separate pretrained MiniLM embeddings search a FAISS policy index, with lexical ranking and topic facets to select evidence. The default mode returns relevant complete sentences. An optional local Qwen model can produce source-linked claims, which pass schema, citation, numeric, condition, and NLI checks before display; otherwise the app uses extraction. It cannot inspect a customer's refund or payment status. I tested the complete Streamlit workflow, including real uploads, and preserved a 74-case challenge after freezing the implementation. Classification reached 90.91% on its 44 single-intent cases, but end-to-end proxy checks passed only 49 of 74 cases. That difference shows why relevant retrieval and high classifier accuracy do not establish a reliable final answer.

## Two-minute explanation

The problem is that support agents repeatedly read complaints, decide which team should handle them, find the policy, and write a reply. SmartDesk joins these steps while keeping them independently testable.

First, it validates the message and normalizes its text. Word and character TF-IDF vectors feed Logistic Regression. The model returns seven category probabilities; a rule maps the leading category to a department. Review considers the score, the gap to the second category, mixed topics, and the evidence.

Second, a pretrained MiniLM model embeds the question. Markdown, text, and PDF policies have already been extracted and chunked into complete sentences with metadata. FAISS searches normalized vectors, and lexical similarity contributes to ranking. Request facets can retrieve cancellation, return eligibility, and refund-amount policies together. This facet logic is deliberately simple and still misses some unfamiliar compound requests.

Third, the reply uses either selected policy sentences or an actual local Qwen2.5-1.5B model served on the CPU. Generated claims must reference provided evidence IDs. Invalid JSON, fabricated sources, new numbers, unsafe status assertions, strengthened guarantees, or failed grounding checks trigger extraction. A small pretrained NLI model screens paraphrases, but it is fallible, so generated replies still require agent review.

The UI shows the proposed category, department, reply, citations, response mode, and escalation reasons. Uploaded policies stay in one session's temporary workspace. Charts count only the current session.

The classifier's original synthetic test accuracy fell from 99.55% to 98.77% after an improvement aimed at realistic phrasing. On the same 21 single-intent development complaints, accuracy increased from 61.90% to 90.48%. A separately authored, frozen 74-case internal challenge then exposed 12 false abstentions and three missed abstentions. I keep those failures visible instead of presenting the development regression score as real-world accuracy. The project demonstrates integration, reproducibility, source grounding, and evaluation; it does not establish production readiness.

## Architecture, step by step

1. **Customer message:** `app.py` collects text and calls `SupportPipeline.analyze`. Input is limited to 4,000 characters.
2. **TF-IDF:** word 1–2 grams and character 3–5 grams encode local phrase and spelling patterns. Feature fitting uses training data only.
3. **Logistic Regression:** the fitted pipeline predicts probabilities for Refund, Payment, Delivery, Order, Account, Subscription, and General Support.
4. **Department routing:** `DEPARTMENTS` in `src/config.py` maps the predicted label. This is business logic, not another learned model.
5. **MiniLM embeddings:** a frozen pretrained sentence encoder maps the query and policy passages to 384-dimensional normalized vectors.
6. **FAISS retrieval:** an exact inner-product index finds dense candidates. Lexical candidates are also included; ranking combines both scores.
7. **Relevant policy evidence:** request facets select context, scope checks handle covered unsupported/private requests, and covered contradictory rules trigger review.
8. **Response generation:** deterministic sentence extraction is the default. The optional CPU LLM returns structured source-linked claims.
9. **Validation:** complete source spans must exist. Numeric/condition checks and optional NLI screen free-form claims. Failure causes fallback.
10. **UI:** the app displays sources and review reasons without treating classifier probability or retrieval similarity as answer confidence.

Classification and retrieval are separate components. Their labels and vectors serve different purposes.

## Why these technologies

**Python:** it keeps data preparation, ML, inference clients, tests, and the UI in one readable language.

**TF-IDF:** it is a sparse feature representation. A term receives more weight when it is informative for a message rather than common across many messages. Character n-grams offer some tolerance to spelling changes.

**Logistic Regression:** it is a fast, understandable linear classifier for sparse text. It learns category-specific feature weights. It is a baseline with measured limits, not a guarantee of intent understanding.

**Why not a deep classification network:** this small synthetic intent dataset does not justify a larger model by itself. The upgrade compared simple variants and improved data coverage instead. A neural replacement would need evidence on a genuinely independent dataset.

**Embeddings:** these are dense numeric representations intended to place related text closer together. They can connect “parcel” and “shipment” even when exact words differ, but similarity alone does not show that a passage answers the question.

**MiniLM:** the frozen sentence encoder produces the document/query vectors. It is not the trained seven-category classifier and is not the generative Qwen model.

**FAISS:** it efficiently searches the vectors. A flat exact index is appropriate for this small, resource-limited collection.

**Cosine similarity:** it compares vector direction. Once both vectors have length one, their inner product equals cosine similarity. It is not a probability.

**RAG:** Retrieval-Augmented Generation first retrieves external knowledge, then conditions a response on that evidence. This project also uses retrieval-augmented extraction without an LLM.

**Local LLM:** it demonstrates real inference without paid API credentials and keeps this configured path on the laptop. The app does not download models unexpectedly.

**Classifier versus LLM:** the classifier chooses from fixed categories; the LLM generates text. A category probability cannot be used as confidence that generated facts are correct.

**NLI:** Natural Language Inference predicts contradiction, entailment, or neutrality for a text pair. Here it screens a generated claim against cited evidence and checks selected conditions in the other direction. Its scores are not calibrated guarantees, and it can reject valid support wording.

**Hallucination mitigation:** limit the prompt to evidence, treat customer/doc text as data, constrain the output schema, validate IDs/spans/numbers/conditions, use covered scope checks, and fall back. These checks reduce covered risks; none proves universal factual correctness.

**LLM unavailable:** extraction still works. The active mode and fallback notification show what actually happened.

**Precision, recall, F1:** for one category, precision is the fraction of its predictions that are correct. Recall is the fraction of actual examples of that category found. F1 is their harmonic mean. Macro F1 averages the per-category F1 scores equally, so a large class does not dominate the summary.

**Synthetic accuracy:** synthetic templates share wording and intent boundaries. Strong scores can hide unfamiliar phrasing, ambiguous requests, missing knowledge, and out-of-domain input.

## Thirty cross-questions and answers

1. **What exactly did you train?** The TF-IDF/Logistic Regression classifier. Embedding, NLI, and Qwen weights are pretrained; they were not fine-tuned.
2. **How much data is used?** 4,842 synthetic rows in total: 3,056 training, 893 validation, and 893 test. The 378 new paraphrases are train-only.
3. **Where did the base data come from?** A pinned Bitext synthetic support-intent dataset under CDLA-Sharing-1.0, plus clearly labeled project-authored examples. Its assistant responses are not company policy.
4. **How were duplicates handled?** Normalized exact duplicates were removed. Character TF-IDF near-duplicate groups and original template families stay in one base split.
5. **What about leakage from the supplement?** Families with character-cosine similarity >= 0.82 to original validation/test texts are excluded. Remaining new families are assigned only to training.
6. **How were models selected?** Three small Logistic Regression variants were compared on original validation data and the declared development set, not the final challenge.
7. **Why did the old test score fall?** The selected model improved informal development phrasing while doing worse on the old synthetic test. Both changes are reported; the test score did not select the model.
8. **Are the probabilities calibrated?** No. They are raw model probabilities. The review operating point uses score and top-two margin and has only small-set evidence.
9. **What happens on an unknown intent?** The classifier still predicts one of seven labels. Scope/evidence checks can abstain and flag review. There is no trained eighth “unknown” class.
10. **Can it handle two issues?** It identifies covered topic facets, can retrieve multiple policies, and flags review. It still misses some compound requests, as the challenge shows.
11. **Does a high retrieval score prove an answer?** No. A passage can be similar without containing the required fact or every requested condition.
12. **What is the retrieval ranking?** Union dense and lexical candidates, then combine dense cosine at weight 0.4 and lexical cosine at 0.6. Facet queries may add context.
13. **Why not BM25 or a heavyweight reranker?** The current corpus is small; scikit-learn TF-IDF reuses existing dependencies. More complex ranking would require a measured improvement on independent data.
14. **How are chunks made?** They target 110 words without cutting sentences; one sentence overlaps when it fits. Sentences over 220 words are rejected rather than silently split mid-condition.
15. **When is the index rebuilt?** When the content/settings/model-revision fingerprint changes, or the user explicitly requests rebuilding.
16. **Do queries recompute all document embeddings?** No. Persisted document vectors are reused. Only query vectors are computed during analysis.
17. **Which local model actually ran?** Qwen2.5-1.5B-Instruct Q4_K_M through llama.cpp b11960, CPU-only, four threads, on an i5-13450HX with 16 GB RAM.
18. **Did all generated replies pass?** No. Four of six policy drafts passed the checks; two fell back to extraction. Two guarded requests were not sent to the model.
19. **Did any actual accepted draft paraphrase?** Yes. The recorded run accepted three paraphrased claims and nine exact-sentence claims. This was a small development smoke test.
20. **What does JSON validation establish?** Structure, types, lengths, allowed fields, and available evidence IDs. It does not establish semantic truth.
21. **How are citations validated?** Each cited passage and sentence span must exist in retrieved evidence, with matching document/section/page metadata. The application attaches citation numbers itself.
22. **How does the NLI verifier help?** It screens non-copied claims for entailment and contradiction and checks covered restrictive conditions. It is fallible, so human review remains mandatory for generated replies.
23. **What if NLI is not cached?** Free-form validation cannot proceed, so generation falls back. Complete exact-sentence claims can use direct traceability checks.
24. **What can prompt injection still do?** Covered attempts are blocked or excluded, and retrieved text never intentionally becomes a system message. Pattern coverage is finite; arbitrary malicious/conflicting documents remain a limitation.
25. **Can it check my refund?** No. It can explain the policy and tell me to contact authenticated support. It has no account, bank, or tracking integration.
26. **How are private uploads isolated?** Each browser session owns its own PolicyWorkspace/temp directory and index. Only read-only ML resources and the built-in index are shared.
27. **What file limits exist?** 5 MB per file, 20 documents/20 MB total, 200,000 extracted characters, 600 passages, 100 PDF pages, and an eight-second PDF subprocess deadline.
28. **How was the UI checked?** AppTest plus a real browser: submission, citations, file upload/use, session chart/history/reset, and 1280×900/390×844 layout checks. Screenshots are actual captures.
29. **Is the 74-case challenge external validation?** No. The same development process authored it after freezing code/settings/model hashes. It is internal held-out testing, and replay is regression testing.
30. **What result should an interviewer focus on?** The difference between 98% retrieval Hit@3 and 49/74 end-to-end proxy passes. It shows that answerability and context selection require their own evaluation.

## Code walkthrough in VS Code

1. Open `app.py`. Find `core_resources`, `base_retriever`, upload handling, and the Analyze request submit block. Models are cached; per-session results and uploaded files are not put in a shared cache.
2. Follow `SupportPipeline.analyze` in `src/pipeline.py`. It validates input, predicts the category, extracts request facets, retrieves primary/facet evidence, applies safety/clarification/conflict decisions, generates a reply, and returns timings/review metadata.
3. Open `src/classifier.py`. `Classifier.__init__` loads the locally trained joblib artifact. `predict` returns category, department, raw probability, margin, and alternatives.
4. Open `scripts/train.py`. Show `leakage_groups`, `add_training_supplement`, `make_model`, the three experiments, and threshold selection. Point to the explicit exclusion of the final challenge from training/selection.
5. Open `src/document_loader.py`. `extract_document` handles formats; `_read_pdf` supervises `_pdf_worker`; `chunk_policy_text` preserves sentence boundaries; `load_passages` retains source metadata and deduplicates.
6. Open `src/retriever.py`. `fingerprint` controls index reuse. `Retriever.search` combines FAISS and lexical candidates while retaining separate scores.
7. Open `src/evidence.py`. Show `request_facets`, `sufficient`, `relevant_sentences`, and `policy_conflicts`. These are readable domain heuristics, not learned semantic proofs.
8. Open `src/llm_service.py`. `GroundedReply` and `PolicyClaim` define the source-linked schema. `LLMService.generate` supports localhost llama.cpp, Ollama, and optional cloud calls. The earlier quotation-only contract is retained for compatibility.
9. Open `src/grounding.py`. `verify_claims` checks IDs, numbers, account-action wording, guarantees, and conditions; `nli_model` loads the optional pinned verifier from cache.
10. Open `src/response_generator.py`. Show deterministic fallback and citation rendering. A rejected draft is not silently described as LLM-generated.
11. Open `src/uploads.py`. `PolicyWorkspace` validates and deduplicates files and keeps one session's files separate.
12. Open `scripts/challenge.py` and `src/challenge_evaluation.py`. Explain the freeze manifest, first-run preservation, replay labeling, section/fact/span checks, and explicit absence of independent human semantic review.
13. Finish with `tests/test_upgrades.py`, `tests/test_app.py`, and `reports/challenge_failure_analysis.md`. Demonstrate a test and a real failure, not only a favorable screenshot.

## Evaluation numbers to remember

- Original synthetic test: 99.55% → 98.77% accuracy on the same 893 rows.
- Same 21 single-intent development messages: 61.90% → 90.48%.
- First frozen challenge: 74 cases; 40/44 single-intent classifications correct; macro F1 0.9066.
- Hit@1/Hit@3: 88%/98% over 50 annotated policy questions.
- Correct complete section selection: 30/50. End-to-end automated proxy: 49/74.
- Abstentions: 21/24 unsupported requests; 12/50 false abstentions.
- 26 single-intent cases were unflagged; 25 were classified correctly.
- 101 tests passed locally; real local inference and real browser checks are separately recorded.

Do not turn source-span traceability or zero checked unsafe patterns into a claim of zero hallucinations. No independent human semantic review was completed.

## Honest limitations and enterprise next steps

The shop and data are fictional/synthetic. The challenge is internally authored. The model has only seven forced labels, and unknown/mixed-intent handling is heuristic. Evidence selection can be incomplete or irrelevant even when top-three retrieval is strong. There are known false and missed abstentions. NLI and scope checks have finite coverage. Uploaded documents may be wrong or conflict in ways the current detector misses.

For an enterprise deployment, first obtain lawful, privacy-reviewed customer data and an independent human-labeled test set. Improve answerability/partial-answer handling, evaluate calibration and out-of-domain detection, version and review policies, and review generated answers with humans. Add authentication, access control, audit/retention policy, and explicit integrations only if needed. None of those enterprise capabilities should be described as already implemented.
