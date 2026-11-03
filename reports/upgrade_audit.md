# Upgrade audit

Baseline commit: `c516d1c64835bd036620438a80e3bd7b83136be7`. Existing main branch and remote were clean. All 57 existing tests passed before source changes (66.76 seconds in this run).

Correct foundations retained: grouped near-duplicate splits, a real trained TF-IDF/Logistic Regression pipeline, normalized pretrained vectors, FAISS persistence, explicit routing, source metadata, session-local uploads, and real integration/AppTest checks.

Identified weaknesses:

- The default generator quotes one complete passage and appends an account-access disclaimer even to general policy questions.
- The LLM schema allows only full copied passages; no natural-language generation was previously verified.
- Dense candidate gating can hide lexical-only matches, and one selected passage cannot answer cancellation plus refund eligibility/amount questions.
- Fixed similarity thresholds do not establish answerability. Very short and out-of-domain inputs can get plausible but insufficient policy evidence.
- Private-state patterns overmatch questions such as whether a shipped order can be cancelled. Scope patterns miss home-address requests and paraphrased instruction overrides.
- No cross-document conflict detection, document-count limit, aggregate extraction limit, or hard PDF parsing deadline existed.
- The classifier is forced to one of seven labels even for unrelated/mixed requests. Its raw probabilities are explicitly uncalibrated; there was no margin/unknown-intent analysis.
- Original evaluation measures document presence and exact quotations, not semantic answer correctness; abstentions were counted as supported vacuously.
- Installation had not been repeated from a clean environment. The lockfile omitted PyTorch and installation instructions required separate CPU installation.

Upgrade sequence: preserve baseline outputs on the 32-case development set; improve evidence sufficiency, concise citations, multi-policy context and review handling; enable conservative source-linked local generation; add resource limits and UI history; compare classifier candidates on unchanged grouped splits; freeze production code/settings/model hashes; author and run an internal held-out challenge once; perform fresh-environment, AppTest/HTTP and available visual checks; document honest results and publish after review.

Hardware inspected: 16 GB RAM, Intel Core i5-13450HX (10 cores/16 logical processors), approximately 29 GB free disk. Ollama was not installed/running. Its standard Windows archive was 1.6 GB; a project-local 24 MB llama.cpp CPU build and a 491 MB Qwen 0.5B quantized model were selected for bounded local testing. An optional pretrained NLI model is used only to check free-form generated claims; it is not a new classifier or retrieval reranker.
