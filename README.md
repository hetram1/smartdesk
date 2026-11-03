# SmartDesk — AI-Powered Customer Support Copilot

SmartDesk helps a support agent classify a customer message, route it to a department, and prepare a reply with visible policy evidence. It runs locally on a CPU without a paid API. **Northstar Shop, its customers, and its policies are fictional demonstration data.**

Support teams repeatedly answer questions about refunds, payments, shipping, account access, and subscriptions. This project connects supervised intent classification with document retrieval and conservative response generation. It provides guidance; it does not perform account actions.

## What works

- Seven-category TF-IDF + Logistic Regression classifier, saved locally with joblib.
- Deterministic department routing and a validation-selected manual-review threshold.
- Markdown, TXT, and text-PDF extraction with document, section, and PDF page references.
- Pretrained Sentence Transformers embeddings, a persisted FAISS index, and lexical reranking.
- Useful no-LLM replies that quote policy evidence and cite the retrieved source.
- Optional Ollama and OpenAI-compatible cloud adapters with structured output validation and fallback.
- Streamlit input examples, source inspection, index rebuilding, session-isolated policy uploads, analysis download, and session-only charts.
- Input limits, unsupported-question escalation, instruction-override screening, and rejected-output fallback.

The default engine is **extractive**, not an LLM. Local/cloud generation is optional and constrained to selecting complete retrieved quotations and an approved friendly opening. It cannot add a free-form policy claim. This trades fluent paraphrasing for verifiable attribution.

## Architecture

```mermaid
flowchart TD
    M[Customer message] --> V[Validate and normalize]
    V --> C[Word + character TF-IDF / Logistic Regression]
    C --> D[Category, raw probability, department rule]
    V --> Q[Pretrained MiniLM query embedding]
    P[Markdown / TXT / PDF policies] --> X[Extract sections and pages]
    X --> B[Overlapping chunks / pretrained embeddings]
    B --> F[Persisted FAISS index]
    Q --> F
    F --> R[Dense candidates / lexical reranking]
    D --> S[Safety and evidence checks]
    R --> S
    S --> G[Extractive reply or optional LLM selection]
    G --> O[Validate exact quotations and source IDs]
    O --> U[Streamlit agent brief / citations / review flag]
```

Python, Pandas, NumPy, scikit-learn, Sentence Transformers, CPU PyTorch, FAISS, pypdf, Pydantic, Requests, Streamlit, and Pytest are the core dependencies. LangChain is omitted because the small explicit pipeline does not benefit from an orchestration framework. There is no database, agent framework, or account-system integration.

## Install and run

Use **Python 3.12**; verification used Python **3.12.16 on Windows**. The repository excludes environments, downloaded weights, fitted models, and indexes. Install Python separately if needed; do not replace an existing system environment.

PowerShell, from a new checkout:

```powershell
git clone https://github.com/hetram1/smartdesk-ai-copilot.git
cd smartdesk-ai-copilot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m scripts.train
.\.venv\Scripts\python.exe -m scripts.build_index
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On Linux/macOS, create the environment with `python3.12 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Alternatively, use `uv venv --python 3.12 .venv` and `uv pip install --python <venv-python> ...` for the same isolated setup. `requirements.lock` records the tested dependency versions except PyTorch, which is installed separately from its official CPU index. `requirements.txt` describes supported version ranges.

Open [localhost:8501](http://localhost:8501). The equivalent activated-environment command is `streamlit run app.py`.

The first index build downloads the pinned `all-MiniLM-L6-v2` revision (about 90 MB of weights); CPU PyTorch is a separate, larger dependency. No generation model is downloaded. After the embedding cache exists, set `SMARTDESK_OFFLINE=1` in `.env` for operation without model-hub network access. The UI gives setup guidance if the classifier or embedding cache is missing.

The verified development environment used project-local uv and Python under ignored `.tools/`, rather than changing global Python. To run in that existing environment, use `.\.venv\Scripts\python.exe` directly.

## Classification and data

The committed [sample](data/sample_tickets.csv) contains **4,464 synthetic utterances**: 4,160 sampled from Bitext's licensed support-intent dataset and 304 project-authored paid-subscription/payment examples. These are not real customer complaints. Upstream assistant answers are never used as company policy. See [data provenance](data/README.md), the [machine-readable manifest](data/provenance.json), and [CDLA-Sharing-1.0](licenses/CDLA-Sharing-1.0.txt).

`python -m scripts.prepare_data` recreates the sample from pinned revision `430d1a8`, checks the raw SHA-256, normalizes text, removes invalid/exact duplicate rows, maps labels, samples intents with seed 42, and creates labeled supplement families. It is optional for ordinary setup because the prepared sample is committed.

Word 1–2 gram and character 3–5 gram TF-IDF features feed a balanced Logistic Regression model. Character TF-IDF cosine similarity >= 0.82 connects near-duplicate groups; all variants of a synthetic template are also joined. `StratifiedGroupKFold` assigns disjoint train, validation, and test groups. No detected near-duplicate group or template family crosses a split. This cannot rule out every semantic paraphrase.

The saved pipeline is trained only on the training split. Validation selects the lowest candidate review threshold achieving at least 95% selective accuracy with at least 30 accepted samples. The selected threshold is **0.35**, accepting 889/893 validation samples at **98.76%** accuracy. Raw classifier probabilities are **not calibrated** and do not measure answer reliability. Department assignment is an explicit business-rule mapping, not another learned model.

| Held-out classifier measure | Measured value |
|---|---:|
| Train / validation / test samples | 2,678 / 893 / 893 |
| Test accuracy | 99.55% |
| Test macro F1 | 0.9944 |
| Majority baseline accuracy | 21.50% |
| Majority baseline macro F1 | 0.0506 |

The high score reflects a narrow, largely templated synthetic intent dataset. It does not demonstrate 99.55% accuracy on real business traffic, mixed-intent complaints, or unseen domains. Precision/recall by class and the confusion matrix are in the [classifier report](reports/classifier_evaluation.md); exact split membership is in [classifier_splits.csv](reports/classifier_splits.csv).

## Retrieval and answer grounding

Policies are split at Markdown headings or PDF pages, then into 110-word chunks with 20-word overlap when necessary. Each passage retains its filename, section, page, and a stable content-derived ID. Scanned PDFs require OCR outside this project.

The pinned pretrained MiniLM encoder produces normalized 384-dimensional vectors; it is never retrained. FAISS `IndexFlatIP` gives exact dense candidates, with inner products equal to cosine similarity for normalized vectors. For top three results, up to nine candidates are reranked using `0.4 × dense cosine + 0.6 × word/bigram TF-IDF cosine`. The UI labels dense similarity separately from classifier probability. Index fingerprints include document bytes, filenames, chunk settings, model name, and model revision; unchanged documents reuse their index without recomputing document embeddings.

A passage needs dense cosine >= 0.34 or lexical cosine >= 0.18. These are development heuristics, not calibrated relevance probabilities. The default reply uses the best eligible passage, including its complete conditions, and adds the source citation. The optional LLM may choose up to two eligible passages. Pydantic rejects malformed JSON, unknown IDs, extra fields, partial quotations, duplicate IDs, and unsupported wording. Failed generation uses extraction and flags the result for review.

Input checks reject empty/non-text input and messages over 4,000 characters. Pattern-based checks escalate suspicious instruction overrides, selected out-of-scope requests, and requests for live personal account state. Suspicious retrieved instructions are excluded. These rules reduce known failure cases; they are not a general proof against prompt injection or arbitrary unsupported questions. Quotation validation proves that text came from evidence, not that the policy is true, current, or the most relevant possible answer. A human agent remains responsible for review.

## Optional generation

Copy `.env.example` to `.env`. It is ignored by Git. Never place API keys in source code.

**Ollama:** set `OLLAMA_MODEL` to a model you have already installed and optionally change `OLLAMA_URL`. Choose Local LLM in the sidebar. The app checks `/api/tags`; it never pulls a model automatically. If Ollama is unavailable, the reply clearly says extractive mode was used.

**Cloud:** configure `LLM_BASE_URL` (an HTTPS OpenAI-compatible base ending in `/v1` where appropriate), `LLM_API_KEY`, and `LLM_MODEL`. Choose Cloud LLM and explicitly enable the checkbox to send the message and retrieved policy text to that provider. This mode may incur provider charges. An API key is not needed for any default feature. Only the local contract/schema and failure paths were tested; no real cloud generation was invoked.

No Ollama models were detected during verification, so the measured demos and evaluations use **no LLM**. They should not be described as LLM-generated results.

## Measured RAG evaluation

| Development benchmark measure | Result |
|---|---:|
| Annotated RAG cases passing all checks | 42 / 42 |
| Retrieval Hit@3, answerable cases | 33 / 33 (100%) |
| Correct expected-document attribution | 33 / 33 citations |
| Exact retrieved-quotation support | 42 / 42 cases |
| Required-fact substring coverage | 47 / 47 annotated facts |
| Unsupported-question abstentions | 9 / 9 |
| False abstentions on answerable cases | 0 / 33 |
| Mandatory end-to-end cases | 13 / 13 |
| Pytest | 57 passed, 0 failed, 0 skipped |

The [42-question set](data/evaluation/rag_questions.json) covers policy paraphrases, multiple conditions, missing information, escalation, ambiguity, and adversarial instructions. Hit@3 is measured on the hybrid-ranked top three and requires any annotated expected document. Attribution checks the expected filename, not semantic entailment. Grounding checks exact full quotation and matching retrieved ID, filename, section, and page. Required facts are transparent case-insensitive substring checks. Abstentions are compared with hand-authored answerability labels. Empty abstentions count as quotation-supported vacuously, so read this measure alongside fact coverage and abstention results. No LLM-as-judge is used.

These questions were used during development. Mappings, data coverage, section boundaries, and ranking were improved after failures; the final score is **not a blind generalization estimate**. See [evaluation notes](reports/evaluation_notes.md), the [full RAG report](reports/rag_evaluation.md), and [all 13 mandatory outputs](reports/mandatory_examples.md).

## Verified examples

The snippets below are exact excerpts of actual extractive outputs; the reports contain the complete replies and retrieved top-three passages.

| Customer question | Actual output excerpt | Source |
|---|---|---|
| I cancelled my order five days ago. When will I receive my refund? | “The clock starts at refund approval, not at the date of the cancellation request.” | refund_policy.md / Refund processing |
| Money was deducted but my payment failed. | “Avoid repeated payment attempts while the result is unclear.” | payment_policy.md / Failed payments and pending debits |
| Can I cancel an order after it has been shipped? | “After an order has been dispatched or shipped, it cannot be cancelled; request a return after delivery, subject to the refund eligibility policy.” | order_policy.md / Order cancellation |
| How can I reset my account password? | “A password reset link expires after 30 minutes and can be used once.” | account_policy.md / Password reset |
| What is the phone number of your company CEO? | “I could not find that information in the available Northstar Shop policies.” | Safety abstention; no policy answer cited |

## Verification commands

From an activated environment:

```text
python -m scripts.train
python -m scripts.build_index
python -m scripts.demo_check
python -m scripts.evaluate --strict
python -m pytest --junitxml=reports/pytest-results.xml
python -m scripts.local_verify
```

The tests use the actual trained classifier, pretrained embeddings, FAISS, sample policies, and generated two-page PDF fixtures. Provider HTTP responses are mocked only for deterministic contract tests. AppTest exercises example selection, submission, result/source display, session counters, index rebuilding, clearing, and empty-input feedback. Other tests check split isolation, extraction, chunk overlap, cache reuse/invalidation, unsupported formats, model failures, schema validation, and document injection filtering.

The real Streamlit server returned HTTP 200 for `/` and `/_stcore/health`; the smoke-test process was stopped afterward. See [local_verification.json](reports/local_verification.json) and [test_summary.json](reports/test_summary.json). Windows browser automation stopped because it could not determine the active URL reliably; there was no visual browser inspection. Streamlit AppTest and HTTP checks passed. On this host the sandbox blocks Windows localhost socket-pair creation, so these checks required execution with local networking available.

GitHub Actions is configured to rebuild the classifier/index and rerun tests/evaluations on Python 3.12. Local results above do not by themselves establish a passing hosted workflow; inspect the repository's Actions page for its actual status.

## Repository layout

```text
app.py                   Streamlit workspace and session analytics
src/                     classifier, document loader, embeddings, retrieval,
                         optional generation, guardrails, pipeline, evaluation
scripts/                 data preparation, training, indexing, evaluations, HTTP smoke test
data/sample_tickets.csv  licensed synthetic intent sample
data/policies/           fictional Northstar Shop policies
data/evaluation/         annotated development questions
models/                  local fitted models and content-addressed indexes (ignored)
tests/                   unit, real integration, and Streamlit tests
reports/                 measured results, splits, and full example replies
licenses/                third-party dataset license
docs/                    interview explanation and reproducibility notes
```

## Limits and next steps

This is a local, single-process student project, not a production help desk. It has no login, ticketing integration, persistent analytics, OCR, multilingual evaluation, real-time customer data, or deployed public inference service. Model and policy changes require retraining/rebuilding as appropriate; restart the app after replacing the classifier. Added policies are unverified input and can contain wrong or conflicting facts. Session uploads live in a temporary directory and are excluded from other sessions; removing an upload excludes it from retrieval, and normal temporary-directory cleanup removes retained files when the session object is released.

The next useful improvements are a blind human-reviewed support dataset, stronger out-of-domain/answerability evaluation, probability calibration, conflict/version handling for policies, and measurements from a real installed LLM. The current generator deliberately prioritizes full attributable quotations over free-form fluency.

Application code and project policies: [MIT](LICENSE). Synthetic intent data: [CDLA-Sharing-1.0](licenses/CDLA-Sharing-1.0.txt). See [third-party notices](THIRD_PARTY_NOTICES.md).
