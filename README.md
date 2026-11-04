# SmartDesk — AI Customer Support Assistant

SmartDesk classifies a customer message, proposes a department, retrieves policy evidence, and prepares a cited reply for a support agent. It runs locally on a CPU with deterministic extraction or optional Qwen generation. Northstar Shop, its policies, and internal customer examples are fictional.

## What works

- Seven-category word/character TF-IDF and Logistic Regression classification; `Classifier.predict` reads the actual category-to-department mapping.
- MiniLM embeddings, persisted FAISS search, lexical/dense ranking, and request-specific policy-section selection.
- Multiple requests within one category and across policies, with review flags and explicit missing-topic handling.
- Sentence-level extraction that retains policy conditions; source-linked Qwen claims with schema, numeric, condition and optional NLI checks; visible extraction fallback.
- Session-isolated Markdown/TXT/text-PDF uploads, bounded parsing and input, history, analytics, reset and analysis download.
- Covered prompt-injection, private-status, policy-conflict and specific-feature checks. Uploaded evidence can support a new feature; missing features are not answered from a merely related policy.

The latest work fixes observed selection and abstention failures. It preserves the original challenge and reports and adds a frozen **200-case final evaluation**. The final results below still expose meaningful weaknesses.

## Architecture

```mermaid
flowchart TD
    A[Customer message] --> B[Validation and query normalization]
    B --> C[Word and character TF-IDF / Logistic Regression]
    C --> D[Department mapping / score and margin review]
    B --> E[MiniLM query embedding]
    P[MD / TXT / PDF policies] --> Q[Bounded extraction / sentence-safe chunks]
    Q --> F[Persisted normalized vectors / FAISS]
    E --> F
    F --> G[Dense plus lexical candidates]
    B --> H[Request facets / explicit feature requirements]
    G --> I[Section selection / sufficiency / covered conflicts]
    H --> I
    I --> J[Exact sentence extraction]
    I --> K[Optional local Qwen / structured claims]
    K --> L[Source, condition, number and NLI screening]
    L -->|Rejected or unavailable| J
    D --> U[Streamlit / reply, citations and review]
    J --> U
    L --> U
```

The classifier and retriever are separate models. Classifier probabilities are uncalibrated; retrieval cosine similarity is not answer confidence. Domain aliases and section hints are finite, readable heuristics rather than a general language-understanding model.

## Install and run

Tested on Windows with Python **3.12.16** and CPU **PyTorch 2.15.0+cpu**:

```powershell
git clone https://github.com/hetram1/smartdesk.git
cd smartdesk
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m scripts.setup
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port=8502
```

Open [localhost:8502](http://localhost:8502). Setup trains from committed data and builds the policy index. Python dependencies are pinned in `requirements.lock`; CPU PyTorch is installed separately. The exact wheel version exists and was previously installed with standard pip. The current source passed **130 tests in a fresh uv environment**, including newly trained artifacts and HTTP startup; pretrained downloads were reused from cache. No global Python installation was changed. [Clean-setup evidence](reports/reliability_v2_clean_setup.json).

On Linux/macOS substitute `python3.12` and `.venv/bin/python`. The automatic llama.cpp download helper targets Windows x64; other systems need their own official runtime or Ollama. Current fresh-install verification is Windows-specific; CI also runs the tests on Ubuntu.

The first setup downloads the pinned MiniLM model. After weights are cached, set `SMARTDESK_OFFLINE=1` for offline use. Do not enable offline mode before initial downloads. Generation weights are downloaded only by an explicit command.

## Optional Qwen CPU generation

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_local --download
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
.\.venv\Scripts\python.exe -m scripts.prepare_local --serve
```

Start Streamlit in another terminal and select **Local CPU LLM · llama.cpp**. Ctrl+C stops each server. Downloads are approximately 1.12 GB for **Qwen2.5-1.5B-Instruct Q4_K_M**, 24 MB for **llama.cpp b11960**, and 330 MB for the optional NLI verifier. Revisions/checksums are pinned, with all binaries and weights ignored by Git.

Actual current smoke test on an i5-13450HX / 16 GB RAM / four inference threads: **6 real model responses, 2 accepted generated replies, 4 extraction fallbacks**, and 2 guarded requests not sent. Accepted replies contained **5 exact-sentence claims and 0 accepted paraphrases**. Median observed inference-case pipeline time was **9.43 seconds**. The preserved earlier release accepted 4/6 drafts, including paraphrases; that is historical evidence, not the current result. The verifier was not weakened to improve acceptance. [Current drafts, validations and replies](reports/reliability_v2_local_llm.json).

Paraphrase support remains implemented and is tested with real cached NLI. NLI is fallible; accepted generation requires agent review. Ollama and HTTPS cloud adapters remain available, with live calls through those adapters unverified. Cloud mode requires configured credentials and explicit UI consent.

## Data and model

The classifier uses **4,842 synthetic utterances**: 4,160 Bitext examples, 304 original project-authored examples and 378 train-only additions. Grouped splits contain **3,056 train / 893 validation / 893 test** rows. No new final evaluation examples are used for training. Provenance and CDLA-Sharing-1.0 licensing are in [data/README.md](data/README.md).

This reliability upgrade retains the fitted word 1–2 gram / character 3–5 gram Logistic Regression model, C=4, and its **0.35 score / 0.20 margin** review thresholds. Its synthetic test result remains **98.77% accuracy / 0.9807 macro F1**. A fresh training run reproduced those results. The new work improves evidence selection and review, rather than claiming a newly improved classifier.

Retrieval unions dense and lexical candidates and ranks `0.4 × dense cosine + 0.6 × lexical cosine`. Facets identify supported policy operations and prefer their section. Explicit authentication-feature, discount-eligibility and return-destination requests require actual feature evidence. These checks are limited: unfamiliar requests still evade them.

## Evaluation: regression versus untouched final use

| Original 74-case challenge, now development regression | Historical first run | Current regression |
|---|---:|---:|
| Classification accuracy | 40/44 | 40/44 |
| Complete relevant section selection | 30/50 | 50/50 |
| False abstentions | 12/50 | 0/50 |
| Correct unsupported-request abstentions | 21/24 | 24/24 |
| End-to-end automated proxy | 49/74 | 70/74 |

Four primary classification errors remain and are flagged for review. Original **42/42** RAG and **13/13** mandatory regressions also pass. The original dataset, first-run outputs, freeze and failure analysis are unchanged. [Regression comparison](reports/reliability_v2_regression.md) · [Historical integrity](reports/reliability_v2_history_verification.json).

Code, model, thresholds and evaluation logic were frozen **before authoring and first running** the new final set. It contains **168 agent-authored cases plus 32 unchanged crowdsourced CLINC150 test questions** from predeclared non-shop intents. Internal policy annotations and external scope mapping are agent-authored; **no independent human semantic response review has been completed**. The external slice tests OOD handling, not seven-category customer classification. [Provenance](data/evaluation/final_v2_provenance.json) · [Protocol/rubric](docs/EVALUATION_PROTOCOL.md).

| New 200-case first-use final evaluation | Actual result |
|---|---:|
| Single-intent classification | **95/112 — 84.82%** |
| Macro F1 | **0.8488** |
| Retrieval section Hit@1 / Hit@3, 132 annotated cases | **92.42% / 98.48%** |
| Complete selected sections, answerable cases | **100/131 — 76.34%** |
| Automated answer-support proxy | **98/131 — 74.81%** |
| Answerable-question coverage | **125/131 — 95.42%** |
| Correct abstentions | **61/69 — 88.41%** |
| False / missed abstentions | **6 / 8** |
| Human-review flag rate | **108/200 — 54%** |
| Accuracy on unflagged single-intent cases | **77/79 — 97.47%** |
| End-to-end automated proxy | **146/200 — 73%** |
| Internal / external proxy passes | **115/168 / 31/32** |
| Cited-answer source-span traceability | **100%** |
| Independent human semantic reviews | **0; pending** |

These are different datasets; the new 84.82% must not be compared with the old 90.91% as a same-data improvement or decline. Support/end-to-end results are annotation and traceability proxies, not semantic correctness. Zero checked unsafe patterns does not establish zero hallucinations or a known general unsafe-answer rate.

All **54 proxy failures** remain visible. They include classifier confusion, clause/negation mistakes, extra or missing sections, unsupported plan-sharing/pausing requests, private-status misses, unhandled semantic conflicts and a flight query mistaken for a product return. Some proxy failures also reflect strict annotation/review expectations; real review is needed. No production rules, labels or thresholds were changed after these final results. [First report](reports/reliability_v2_final.md) · [Raw results/per-category precision, recall and confusion matrix](reports/reliability_v2_final.json) · [Failures](reports/reliability_v2_failures.md) · [Blank human-review queue](reports/reliability_v2_review_queue.csv).

## Tests and reproduction

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
$env:SMARTDESK_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.reliability_eval --regression
.\.venv\Scripts\python.exe -m scripts.reliability_eval --replay
.\.venv\Scripts\python.exe -m scripts.local_llm_check --mode local --model smartdesk-qwen-1.5b --report-name local-current-smoke
.\.venv\Scripts\python.exe -m ruff check src scripts tests app.py
.\.venv\Scripts\python.exe -m ruff format --check src scripts tests app.py
```

**130 tests passed** locally and in the fresh source environment, preserving the original 101 and adding 29 meaningful routing/reliability regressions. Tests cover real trained predictions/FAISS, all seven departments, runtime mapping use, wrong-route review, multiple policies, missing features, explicit new uploaded evidence, citations, PDF limits, isolation, generation failures and Streamlit interactions. Model-provider mocks do not count as actual inference. GitHub Actions runs formatting, training, tests, strict old regressions and the final-set replay. [Test evidence](reports/reliability_v2_tests.json) · [Reproduction](docs/reproduce.md).

Use `--replay` for the already-used final set. `--first` refuses to overwrite its first-use report, and `--freeze` refuses a final dataset that already exists. Keep historical reports intact.

## Interface and demonstrations

The current UI is named **SmartDesk — AI Customer Support Assistant**. Real browser checks observed the renamed page, multi-policy submission, both citations, routing, review and counters. The live PDF chooser timed out and Windows automation then stopped because it could not verify the browser URL; that final browser upload remains unverified. PDF ingestion/isolation and analytics/history/reset behavior passed integration/AppTest checks. [Browser scope](reports/reliability_v2_browser.json).

[Exact current improved responses](docs/RELIABILITY_DEMONSTRATIONS.md) · [Historical genuine screenshots](docs/images/README.md). Older screenshots retain their original naming as historical evidence and are not presented as the current UI.

## Limits and resource controls

Inputs: 4,000 characters. Policies: 5 MB/file, 20 documents/20 MB total, 200,000 extracted characters, 600 passages, 100 PDF pages and an eight-second extraction-process deadline. LLM connections/read requests use 3/45-second timeouts. Uploaded files/indexes belong to one session; read-only fitted models and the built-in index are cached. These bounds do not constitute hardened multi-user hosting or load testing.

The assistant cannot access customer accounts, check live statuses, issue refunds, cancel orders, create tickets or contact staff. There is no authentication, OCR, real transaction integration, independent customer-data validation or tested concurrent scale. Topic/negation/conflict heuristics and NLI have finite coverage. The preserved final failures and pending human rubric define the next work.

## Interview material and licensing

[Interview guide: explanations, code walkthrough and 30 questions](docs/INTERVIEW_GUIDE.md) · [Resume wording](docs/RESUME_BULLETS.md) · [Evaluation protocol](docs/EVALUATION_PROTOCOL.md).

Python, scikit-learn, Sentence Transformers, MiniLM, FAISS, CPU PyTorch, Qwen, llama.cpp, Pydantic, Streamlit, pypdf, Pytest, Ruff and GitHub Actions. No additional agent framework or infrastructure layer was introduced.

Application/internal policy and evaluation annotations: [MIT](LICENSE). Synthetic intent data/derived splits: [CDLA-Sharing-1.0](licenses/CDLA-Sharing-1.0.txt). External CLINC150 question texts: [CC-BY-3.0](licenses/CC-BY-3.0.txt), attributed to Larson et al. [Third-party notices](THIRD_PARTY_NOTICES.md).
