# SmartDesk — AI-Powered Customer Support Copilot

SmartDesk turns a customer message into a proposed department, policy evidence, and a source-cited reply. It runs locally on a CPU and works without a paid API. **Northstar Shop and all supplied policies/customer examples are fictional.**

The project addresses repetitive support work: identifying an issue, finding the relevant rule, and preparing a reply without pretending to inspect a customer's account. It is an agent-assistance project, not an autonomous help desk.

![Actual running SmartDesk workspace](docs/images/desktop-workspace.jpg)

[Mobile screenshot](docs/images/mobile-workspace.jpg) · [Uploaded-policy example](docs/images/uploaded-policy.jpg) · [Session analytics](docs/images/session-analytics.jpg)

## Features

- Seven-category word/character TF-IDF + Logistic Regression classification and deterministic department routing.
- Score, top-two margin, mixed-topic, and evidence-based human-review flags.
- Markdown/TXT/text-PDF ingestion, sentence-safe chunks, pretrained MiniLM embeddings, persisted FAISS, and lexical/dense candidate fusion.
- Concise deterministic sentence extraction, with necessary conditions and exact source spans.
- Actual CPU inference through llama.cpp and Qwen2.5-1.5B; source-linked structured claims, optional NLI screening, and extraction fallback.
- Optional Ollama and cloud adapters. Their live provider paths were not tested in this upgrade.
- Session-isolated uploads/indexes, bounded history, cumulative session charts, analysis downloads, reset controls, and visible fallback notices.
- Input/file/collection limits, a subprocess deadline for PDF parsing, credential-like document rejection, and covered injection/conflict checks.

**Important result:** the new challenge exposed substantial remaining answerability limits. Classification and retrieval are stronger than end-to-end answer selection; see the measured results below.

## Architecture and technology

```mermaid
flowchart TD
    A[Customer message] --> B[Validate / normalize]
    B --> C[Word and character TF-IDF]
    C --> D[Logistic Regression / score and margin]
    D --> E[Department rules / review flags]
    B --> F[Request facets / MiniLM query embeddings]
    P[MD / TXT / PDF policies] --> Q[Extract / sentence-safe chunks]
    Q --> V[Normalized MiniLM vectors / persisted FAISS]
    F --> V
    V --> R[Dense plus lexical candidates / context selection]
    E --> S[Scope, sufficiency and conflict checks]
    R --> S
    S --> X[Deterministic sentence extraction]
    S --> L[Optional local LLM / source-linked claims]
    L --> N[Schema, source, numeric, condition and NLI checks]
    N -->|Rejected or unavailable| X
    N --> U[Streamlit reply / citations / agent review]
    X --> U
```

Python 3.12, Pandas, NumPy, scikit-learn, Sentence Transformers, CPU PyTorch, FAISS, pypdf, Pydantic, Requests, Streamlit, and Pytest form the application. llama.cpp runs the optional quantized Qwen model. Ruff checks Python formatting/imports. No LangChain, agent framework, database, or microservice layer is needed for this flow.

## Install and run

Prerequisite: a working **Python 3.12** installation. Verification used **3.12.16 on Windows**. From PowerShell:

```powershell
git clone https://github.com/hetram1/smartdesk-ai-copilot.git
cd smartdesk-ai-copilot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m scripts.setup
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501). `scripts.setup` trains the classifier and builds/loads the knowledge index. It uses the committed synthetic data; downloading the larger raw dataset is optional.

On Linux/macOS, use `python3.12 -m venv .venv` and `.venv/bin/python` in place of the Windows interpreter path. An equivalent uv setup is `uv venv --python 3.12 .venv` followed by `uv pip install --python <venv-python> ...`.

`requirements.lock` pins the tested Python dependencies except PyTorch, installed separately from its official CPU index. The exact `torch==2.15.0` command resolved `2.15.0+cpu` in a new environment; `pip check` passed. `requirements.txt` contains compatible ranges. Both fresh uv installation and standard pip installation were checked; see [fresh-install evidence](reports/fresh_installation.json) and [reproduction notes](docs/reproduce.md).

The first index build downloads the pinned embedding model, approximately 90 MB of weights. The CPU PyTorch wheel is a separate approximately 121 MiB download, plus other dependencies. No generation model is automatically downloaded. After caching embeddings, copy `.env.example` to `.env` and set `SMARTDESK_OFFLINE=1` for offline model loading. Do not enable offline mode before the first download.

For an existing prepared checkout on this computer, use `.\.venv\Scripts\python.exe` directly; there is no need to recreate its environment.

## Classification and data

The base sample contains **4,464 synthetic utterances**: 4,160 licensed Bitext examples and 304 earlier project-authored examples. This upgrade adds **378 train-only synthetic paraphrases** from 126 families. Total prepared data: **4,842** rows, with **3,056 training / 893 validation / 893 test** examples.

The original near-duplicate groups and validation/test membership remain unchanged. Supplement families were screened against validation/test texts using character TF-IDF cosine >= 0.82 and assigned only to training. Classifier feature fitting uses training text only. See [data provenance](data/README.md) and [split membership](reports/classifier_splits.csv).

Three modest Logistic Regression variants were compared using the unchanged validation set and the 32-case development set. The selected model uses word 1–2 grams, character 3–5 grams, C=4, and no class weighting. It improves informal development phrasing while reducing the old synthetic test score. Test results did not select the model.

Review uses raw top-class probability >= 0.35 and a top-two gap >= 0.20, plus pipeline scope/topic checks. The desired 95% development selective-accuracy target was not met: the selected classifier-only operating point accepted 19/23 labeled development messages at 94.74%. This small tuning set is not independent validation. **Probabilities are uncalibrated and are not answer-confidence scores.**

## Retrieval and response modes

The pretrained `all-MiniLM-L6-v2` encoder produces normalized 384-dimensional vectors. FAISS `IndexFlatIP` performs exact dense search; unit-vector inner products equal cosine similarity. Dense and lexical top candidates are combined, then ranked with `0.4 × dense cosine + 0.6 × lexical cosine`. Topic facets can select context from several policies. Candidate thresholds and topic detection are heuristics, with known failures on unfamiliar wording.

Chunks target 110 words, preserve complete sentences, and overlap one sentence where it fits. A single sentence may be up to 220 words; longer sentences are rejected with editing guidance. Duplicate files and identical section/text passages are indexed once. Content fingerprints include document bytes, filenames, chunk settings, and the embedding revision. Unchanged documents reuse their index.

**Extractive mode** selects relevant complete sentences and retains covered restrictions/dependencies. Citations record the exact sentence spans, document, section, and PDF page. It does not append an account-access disclaimer to every ordinary policy question. Private-state requests abstain from live status while optionally providing clearly labeled policy guidance.

**Local LLM mode** supplies sentence evidence IDs to the model. Pydantic validates its structured claims. Unknown citations, new numbers, account-action assertions, strengthened promises, dropped business-day/approval conditions, and missing selected restrictions are rejected. Exact complete sentence claims use direct traceability; paraphrases use a pretrained three-class NLI model and reverse condition-coverage checks. Rejected/unavailable inference returns extraction and an explicit review notice.

NLI is an imperfect entailment screen, not proof. It can reject valid wording and can miss semantic errors. All accepted generated replies still request agent review. No fabricated answer-confidence score or LLM-as-judge metric is used.

## Run the optional local model

Ollama was absent on the verification laptop. Instead, real CPU inference used **Qwen2.5-1.5B-Instruct Q4_K_M**, served by **llama.cpp b11960** with four CPU threads. Hardware: Intel i5-13450HX, 16 GB RAM.

Optional Windows x64 setup:

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_local --download
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
.\.venv\Scripts\python.exe -m scripts.prepare_local --serve
```

The explicit download is approximately **1.12 GB for Qwen + 24 MB for the CPU runtime**, plus the optional approximately 330 MB NLI verifier. Files stay in ignored project-local directories and are checksum/revision pinned. Leave the server running in that terminal, start Streamlit in another, and select **Local CPU LLM · llama.cpp**. Ctrl+C stops the server. Do the downloads before enabling offline mode.

For Ollama, select an already installed model and configure `OLLAMA_MODEL`/`OLLAMA_URL`. The application never pulls a model automatically. For a cloud endpoint, configure the HTTPS base URL, model, and key in ignored `.env` and explicitly enable the sidebar consent checkbox. Cloud generation can incur provider charges; no cloud calls were made during verification.

Actual local inference: **6 provider responses, 4 accepted generated replies, 2 extraction fallbacks, and 2 guarded requests not sent to the model**. Accepted output included **3 paraphrased claims and 9 exact-sentence claims**. Median end-to-end time on the six inference cases was **8.25 seconds**. This is a small development smoke test, not an independent quality benchmark. [Raw drafts, outcomes and citations](reports/local_llm_evaluation.json) · [Readable report](reports/local_llm_evaluation.md)

The smaller 0.5B model was also tried, but produced inconsistent structured abstention decisions. Its rejected drafts were not counted as successful answers.

## Honest evaluation results

| Same-data comparison | Before | After |
|---|---:|---:|
| Original 893-example synthetic test accuracy | 99.55% | 98.77% |
| Original synthetic test macro F1 | 0.9944 | 0.9807 |
| 21 single-intent development messages: accuracy | 61.90% | 90.48% |
| Same development messages: macro F1 | 0.5720 | 0.9008 |
| All 32 development cases: end-to-end proxy checks | 14/32 | 29/32 |
| Development unsupported-case abstentions | 6/11 | 11/11 |
| Original 42 RAG regression cases | 42/42 | 42/42 |
| Mandatory regression cases | 13/13 | 13/13 |

The new development set was used for tuning; its improvements are not unseen estimates. Exact-quotation checks evolved into sentence-span traceability checks, so those support measures should not be compared as semantic accuracy. [Comparison methodology and results](reports/before_after.md) · [Classifier experiments](reports/classifier_comparison.json)

### Frozen internal challenge

Production code, settings, data inputs, and the fitted classifier were hashed **before authoring and first running** a new 74-case challenge. It contains 44 single-intent complaints, six mixed requests, and 24 unsupported/status/injection/incomplete requests, including informal wording, spelling errors, and long messages. The same development process authored it; **it is internal held-out testing, not independent external validation**.

| First frozen challenge measure | Result |
|---|---:|
| Classification accuracy, 44 single-intent cases | **40/44 — 90.91%** |
| Classification macro F1 | **0.9066** |
| Manual-review coverage, all 74 cases | **43/74 — 58.11%** |
| Accuracy on unflagged single-intent cases | **25/26 — 96.15%** |
| Retrieval section Hit@1 / Hit@3, 50 annotated policy cases | **88% / 98%** |
| Complete, relevant selected sections | **30/50 — 60%** |
| Automated answer-support proxy | **60%** |
| Unsupported-request abstentions | **21/24** |
| False abstentions on answerable questions | **12/50** |
| End-to-end automated proxy checks | **49/74 — 66.22%** |
| Cited-answer source-span traceability | **100%** |
| Checked unsafe wording patterns | **0/74 flagged** |
| Independent human semantic reviews | **0** |

The lower end-to-end score matters. Relevant top-three retrieval does not establish sufficient context or a correct answer. Known failures include over-escalation, wrong/incomplete section selection, some compound requests, and answering three missing-policy questions with related but insufficient policy text. No production rules, thresholds, examples, or labels were changed to optimize these results.

“Support” above is an annotation/traceability proxy: expected sections, required fact substrings, citation spans, and covered unsafe patterns. It is not a reliable semantic judge. The overall unsafe-answer rate remains unknown beyond those checks. Semantic answer correctness requires independent human review.

[First-run report](reports/challenge_v1.md) · [Raw outputs and confusion matrix](reports/challenge_v1.json) · [Freeze manifest](reports/challenge_freeze.json) · [All 25 proxy failures](reports/challenge_failure_analysis.md)

Replays are explicitly labeled regression runs. `scripts.challenge` refuses to overwrite the first-run report or call changed production code an unseen run.

## Verification and performance

**101 tests passed**, with zero failures. The original 57 tests were preserved. Added coverage includes real multi-policy retrieval, uncertainty, out-of-domain requests, policy conflicts, sentence boundaries, upload isolation/deduplication, malformed PDFs, parsing deadlines, source-linked claims, real optional NLI, provider failure, and Streamlit session/history/fallback behavior. Provider mocks are contract/failure tests, not evidence of actual inference.

The final source also passed in a separate fresh environment. Real browser checks covered input submission, citations, Markdown upload and use, charts, clearing, and laptop/mobile layout. Screenshots above are genuine captures. [Browser evidence](reports/browser_verification.json) · [Test summary](reports/test_summary.json) · [HTTP checks](reports/local_verification.json)

Representative cached-weight timings: model loading 9.33 s; fresh 23-passage indexing 0.37 s; persisted-index load 0.052 s; median retrieval 8.46 ms; median extractive pipeline response 19.63 ms over ten local requests. These are small single-process measurements, not concurrency or scalability claims. [Benchmark data](reports/performance.json)

```text
python -m scripts.train
python -m scripts.build_index
python -m scripts.demo_check
python -m scripts.evaluate --strict
python -m scripts.challenge --development
python -m scripts.challenge --replay
python -m pytest
python -m scripts.local_verify
python -m scripts.local_llm_check --mode local --model smartdesk-qwen-1.5b
```

Use `--replay` for the already-used challenge. Do not describe a replay as a new held-out evaluation. Training uses only the base/supplement training data and declared development labels; it never reads challenge labels.

For formatting, install `requirements-dev.txt` and run `ruff check src scripts tests app.py` and `ruff format --check src scripts tests app.py`. GitHub Actions rebuilds the classifier/index, caches the optional NLI verifier, runs formatting/tests/regressions, and replays the challenge.

## Safety, resource limits, and limitations

Messages are limited to 4,000 characters. Policies are limited to 5 MB each, 20 documents/20 MB total, 200,000 extracted characters, 600 passages, and 100 pages per PDF. PDF extraction runs in a child process with an eight-second deadline. LLM HTTP requests use a three-second connection and 45-second read timeout; these are not a guaranteed overall processing deadline.

Credential-like strings are rejected during ingestion. Covered prompt-injection patterns in customer text, headings, and policy bodies are excluded. Numeric-window conflicts and covered post-dispatch cancellation contradictions cause abstention. These are finite checks, not a complete security or conflict-resolution system. Uploaded facts still require owner review.

The application has no authentication, real account/order/payment access, ticket actions, OCR, persistent customer analytics, multilingual evaluation, public inference deployment, or tested concurrent scale. It must not be used to promise a refund or claim a verified personal status. Unknown topics can still resemble known policies; routing and answerability heuristics remain the main reliability limits.

Next work should use an external, independently labeled customer-support set, stronger evidence-sufficiency/partial-answer handling, more reliable conflict/version management, and human review of generated answers. The preserved challenge failures define what needs improvement; they have not been replaced by easier examples.

## Files and interview preparation

```text
app.py                         Streamlit workspace, uploads, history and charts
src/classifier.py              saved model, probability, margin and alternatives
src/document_loader.py         extraction, PDF worker, bounds and sentence-safe chunking
src/retriever.py                MiniLM/FAISS persistence and hybrid candidate ranking
src/evidence.py                 request facets, evidence selection and covered conflicts
src/llm_service.py              provider adapters and structured reply schemas
src/grounding.py                source-linked claim and optional NLI checks
src/pipeline.py                 orchestration, abstention, review and timings
src/uploads.py                  one temporary workspace per browser session
scripts/                       setup, training, indexing, evaluation and smoke checks
data/                          licensed synthetic data and fictional policies
reports/                       actual outputs, comparisons, failures and verification
tests/                         unit, integration and Streamlit tests
docs/                          interview guide, resume bullets and actual screenshots
```

[Interview guide: explanations, architecture, code walkthrough and 30 questions](docs/INTERVIEW_GUIDE.md) · [Resume wording](docs/RESUME_BULLETS.md) · [Verified demonstrations](docs/DEMONSTRATIONS.md)

Application code/policies: [MIT](LICENSE). Synthetic intent datasets and derived splits: [CDLA-Sharing-1.0](licenses/CDLA-Sharing-1.0.txt). See [third-party notices](THIRD_PARTY_NOTICES.md).
