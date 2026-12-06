<div align="center">

# SmartDesk

### Policy-Grounded Customer Support Assistant

**Classify incoming tickets, route to the right team, retrieve exact policy passages, and draft cited replies — running locally on CPU with deterministic extraction or an optional verified LLM.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Tests](https://img.shields.io/badge/Tests-130%20passing-0F766E?logo=pytest&logoColor=white)](.github/workflows/tests.yml)
[![Ruff](https://img.shields.io/badge/Lint-Ruff-261230?logo=ruff&logoColor=white)](pyproject.toml)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](app.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Architecture](#architecture) • [Quick Start](#quick-start) • [Local LLM Mode](#optional-local-llm-mode) • [Design Choices](#design-choices) • [Evaluation](#evaluation--benchmarks) • [Project Layout](#project-layout)

</div>

---

SmartDesk is a local-first support agent workspace built around a simple reliability rule: **never guess policy terms or fabricate account actions**.

Given a customer message, it separates **ticket routing** from **policy retrieval**, checks for out-of-scope, private-state, conflicting, or adversarial requests, and prepares a reply backed by inline `[1]`, `[2]` citations. By default, responses use deterministic sentence extraction (`~20 ms` median latency, zero external API calls). When you enable a local LLM (`llama.cpp` with `Qwen2.5-1.5B` or `Ollama`) or an HTTPS provider, every generated claim must pass schema, numeric, modal-qualifier, and optional cross-encoder NLI verification — otherwise the pipeline automatically falls back to exact policy extraction.

> **Demo Scope:** The built-in knowledge base models **Northstar Shop**, a fictional storefront with seven Markdown policies (`23` indexed passages) and synthetic support tickets. You can also upload custom `.md`, `.txt`, or text-based `.pdf` policies directly in the browser session.

---

## Core Capabilities

- **7-Way Ticket Classification & Department Routing** — Word `(1, 2)` + character `(3, 5)` TF-IDF features paired with Logistic Regression (`C=4`) map messages to seven support departments via `DEPARTMENTS` in [`src/config.py`](src/config.py) and flag uncertain routes using probability (`< 0.35`) and top-two margin (`< 0.20`) thresholds.
- **Hybrid Dense + Lexical Policy Retrieval** — Combines normalized `all-MiniLM-L6-v2` embeddings in a fingerprint-cached `FAISS` (`IndexFlatIP`) index with TF-IDF lexical scoring (`0.40 × dense + 0.60 × lexical`), query alias normalization, and request-facet selection.
- **Multi-Topic & Feature-Specific Evidence Checks** — Handles requests spanning multiple policies (e.g., cancelling an order *and* asking about shipping-fee refunds) while blocking near-miss answers when a requested feature (such as 2FA, student discounts, or a mail-in return address) is absent from the corpus.
- **Grounded Generation with Automatic Fallback** — Extracts complete policy sentences with conditions intact by default, or validates structured JSON claims from `llama.cpp`, `Ollama`, or an HTTPS endpoint before rendering citations.
- **Safety Boundaries & Conflict Detection** — Screens prompt injections, refuses to invent personal refund/order statuses, asks for clarification on underspecified inputs, and escalates contradictory policy rules.
- **Session-Isolated Workspace** — Upload `.md`, `.txt`, or text `.pdf` documents per Streamlit browser session without leaking uploads across sessions, alongside response history, category analytics, and JSON export.

---

## Architecture

<p align="center">
  <img src="docs/images/architecture.svg" alt="SmartDesk system architecture diagram" width="100%" />
</p>

Classification and retrieval run as **independent branches** rather than trusting a single model's score:

1. **Triage Branch ([`src/classifier.py`](src/classifier.py))** predicts one of seven categories and looks up the target department. Raw probabilities are uncalibrated, so both low top scores and narrow top-two margins trigger a human-review flag. Disagreements between the classifier route and retrieved policy facets are also surfaced to the agent.
2. **Retrieval Branch ([`src/retriever.py`](src/retriever.py), [`src/evidence.py`](src/evidence.py))** normalizes common customer phrasings (`"double charged"`, `"truck has left"`, `"temporary hold"`), merges dense FAISS hits with lexical candidates, selects facet-specific sections, and preserves restrictive clauses (`within 30 calendar days`, `not guaranteed`, `subject to approval`).
3. **Safety & Conflict Gate ([`src/guardrails.py`](src/guardrails.py), [`src/pipeline.py`](src/pipeline.py))** intercepts prompt overrides, private account/balance lookups, out-of-scope requests, and cross-document numeric/rule contradictions before synthesis.

### Claim Verification & Fallback Gate

When a generative backend is active (`local`, `ollama`, or `cloud`), untrusted JSON output passes through [`validate_reply`](src/llm_service.py) and [`verify_claims`](src/grounding.py) before reaching the agent:

```mermaid
flowchart LR
    A[Selected Evidence Units] --> B[LLM JSON Draft]
    B --> C{Pydantic Schema &<br/>Word Budget ≤ 180}
    C -->|Fail| F[Extractive Fallback<br/>+ Warning Banner]
    C -->|Pass| D{Source IDs, Numbers,<br/>Modals & Qualifiers}
    D -->|Fail| F
    D -->|Pass| E{Exact Sentence Match<br/>or MiniLM NLI Screen}
    E -->|Entailment < 0.80 or<br/>Contradiction > 0.08| F
    E -->|Pass| G[Claim-Validated Reply<br/>with Citations + Review Flag]
```

> [!NOTE]
> Even when an LLM draft passes every check, SmartDesk keeps the **Human Review** indicator active for paraphrased outputs so an agent verifies the final wording before sending.

---

## Routing & Built-In Knowledge Base

| Category | Routed Department | Built-In Policy Source | Key Topics Covered |
|---|---|---|---|
| `Refund` | Billing and Refunds | [`refund_policy.md`](data/policies/refund_policy.md) | 30-day return window, exclusions, 5–7 business day refund clock, shipping fee rules |
| `Payment` | Payments | [`payment_policy.md`](data/policies/payment_policy.md) | Accepted cards, declined payments, pending authorizations vs. duplicate charges |
| `Delivery` | Shipping and Logistics | [`shipping_policy.md`](data/policies/shipping_policy.md) | India-only coverage, INR 49 / free ≥ INR 999, 3–5 day estimates, 48h damage/missing claims |
| `Order` | Order Management | [`order_policy.md`](data/policies/order_policy.md) | Pre-dispatch cancellations, address/item edits, missing order confirmations |
| `Account` | Account Security | [`account_policy.md`](data/policies/account_policy.md) | 30-min single-use password resets, suspected compromise, account deletion |
| `Subscription` | Subscription Services | [`subscription_policy.md`](data/policies/subscription_policy.md) | INR 199/mo Plus billing, card updates, renewal cancellation without auto-refund |
| `General Support` | Customer Support | [`support_policy.md`](data/policies/support_policy.md) | Mon–Fri 09:00–18:00 IST hours, 1-business-day target reply, supervisor escalation, scope |

---

## Quick Start

Tested on **Windows (Python 3.12.16)** with CPU **PyTorch 2.15.0+cpu**, and verified via GitHub Actions on **Ubuntu** (`python3.12`).

### 1. Clone & Install

**Windows (PowerShell):**

```powershell
git clone https://github.com/hetram1/smartdesk.git
cd smartdesk
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
```

**Linux / macOS:**

```bash
git clone https://github.com/hetram1/smartdesk.git
cd smartdesk
python3.12 -m venv .venv
.venv/bin/python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r requirements.lock
```

### 2. Train Classifier & Build Policy Index

```powershell
.\.venv\Scripts\python.exe -m scripts.setup
```

`scripts.setup` trains the TF-IDF + Logistic Regression artifact from [`data/sample_tickets.csv`](data/sample_tickets.csv) and [`data/classifier_supplement.csv`](data/classifier_supplement.csv), downloads the pinned `all-MiniLM-L6-v2` weights (`~90 MB`) into `.cache/huggingface`, and builds the FAISS index under `models/indexes/`.

Once the initial weights are cached, you can run completely offline:

```powershell
$env:SMARTDESK_OFFLINE = '1'   # Linux/macOS: export SMARTDESK_OFFLINE=1
```

### 3. Launch the Agent Workspace

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port=8502
```

Open [http://localhost:8502](http://localhost:8502) in your browser. Extractive mode works out of the box with no API keys or external services.

---

## Optional Local LLM Mode

If you want natural-language paraphrased replies alongside extractive grounding, SmartDesk supports three optional generation backends from the sidebar:

### Option A: Built-in CPU `llama.cpp` + `Qwen2.5-1.5B` (Windows x64)

Downloads pinned binaries and weights (all SHA-256 verified and `.gitignore`d): `Qwen2.5-1.5B-Instruct Q4_K_M` (`~1.12 GB`), `llama.cpp b11960` (`~24 MB`), and `cross-encoder/nli-MiniLM2-L6-H768` (`~330 MB`).

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_local --download
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
.\.venv\Scripts\python.exe -m scripts.prepare_local --serve
```

Keep that terminal running (`127.0.0.1:11435`), start Streamlit in a second terminal, and select **Local CPU LLM · llama.cpp** in the sidebar. (On Linux/macOS, point `LOCAL_LLM_URL` to an official `llama-server` CPU build or use Ollama.)

> [!TIP]
> **Observed CPU behavior (`i5-13450HX`, 16 GB RAM, 4 threads):** Across an 8-query smoke test ([`reports/reliability_v2_local_llm.json`](reports/reliability_v2_local_llm.json)), 2 unsafe/private-state queries were blocked before hitting the LLM; of the 6 drafts returned by Qwen (`9.43s` median latency), 2 passed all verification gates (`5` exact-sentence claims) and 4 fell back safely to extraction rather than weakening any guardrail.

### Option B: Local `Ollama`

Install and pull any chat model in [Ollama](https://ollama.com/), ensure the daemon is running (`http://localhost:11434`), and select **Local LLM · Ollama** in the sidebar.

### Option C: OpenAI-Compatible HTTPS Endpoint

Copy [`.env.example`](.env.example) to `.env`, set `LLM_BASE_URL` (must start with `https://`), `LLM_API_KEY`, and `LLM_MODEL`, then enable the explicit data-sharing consent checkbox in the UI.

<details>
<summary><strong>Environment variables reference (<code>.env.example</code>)</strong></summary>

| Variable | Default | Purpose |
|---|---|---|
| `SMARTDESK_MODE` | `extractive` | Default generation mode (`extractive`, `local`, `ollama`, `cloud`) |
| `SMARTDESK_OFFLINE` | `0` | Set to `1` after caching models to enforce offline Hugging Face loading |
| `LOCAL_LLM_URL` | `http://127.0.0.1:11435/v1` | Loopback-only endpoint for local `llama.cpp` server |
| `LOCAL_LLM_MODEL` | `smartdesk-qwen-1.5b` | Model alias served by `llama-server` |
| `OLLAMA_URL` | `http://localhost:11434` | Local Ollama base URL |
| `OLLAMA_MODEL` | `""` | Optional default Ollama model name |
| `LLM_BASE_URL` | `""` | HTTPS base URL for OpenAI-compatible `/chat/completions` |
| `LLM_API_KEY` | `""` | Bearer API key for optional cloud mode |
| `LLM_MODEL` | `""` | Cloud model identifier |

</details>

---

## Design Choices

- **Why TF-IDF + Logistic Regression for routing instead of fine-tuning a transformer?**  
  With seven well-separated operational queues, sparse word/char n-grams train in seconds on CPU, tolerate minor typos (`pasword`, `twce`), inspect cleanly, and expose clear failure boundaries. A dense classifier only makes sense once real historical ticket logs replace synthetic training utterances.
- **Why blend dense retrieval with lexical scoring (`0.40 × dense + 0.60 × lexical`)?**  
  Pure embedding similarity often confuses adjacent sections (e.g., matching `"pending authorization"` to *Duplicate payments* instead of *Failed payments and pending debits*, or pulling *Subscription billing* instead of *Cancel subscription renewal*). Weighting lexical overlap alongside `MiniLM` vectors and routing identified facets to their exact policy headings fixes most of those near-misses.
- **Why reject paraphrases aggressively via `verify_claims`?**  
  Small `1.5B` quantized models routinely drop `"subject to approval"`, convert `"3–5 business days"` into a flat promise, or imply an order was checked. Checking numeric tokens, modal verbs (`may`/`normally` vs. `will`/`always`), and cross-encoder NLI entailment ensures an unverified draft drops cleanly back to exact sentences rather than shipping a risky claim.
- **Why isolate PDF parsing and session uploads?**  
  Uploaded PDFs are parsed in a spawned child process (`multiprocessing.get_context("spawn")`) with an `8s` deadline and strict character/page caps so malformed files cannot hang the Streamlit server. Each browser session writes to its own temporary [`PolicyWorkspace`](src/uploads.py), while read-only models remain shared in `@st.cache_resource`.

---

## Evaluation & Benchmarks

<p align="center">
  <img src="docs/images/evaluation-summary.svg" alt="SmartDesk evaluation benchmarks summary" width="100%" />
</p>

### 1. Intent Classifier (`4,842` Synthetic Rows)

Built from `4,160` normalized [Bitext](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) customer support utterances plus `682` custom rows covering subscription, payment, and informal phrasing. Splits use `StratifiedGroupKFold` with near-duplicate cosine grouping (`radius=0.18`) and train-only supplement screening (`cosine < 0.82`) so template families never straddle train (`3,056`), validation (`893`), and test (`893`).

- **Test Accuracy:** **98.77%** (vs. `21.50%` majority baseline)
- **Macro F1:** **0.9807** (`unweighted_C4`, thresholds: score `0.35`, margin `0.20`)
- Full metrics & confusion matrix: [`reports/classifier_metrics.json`](reports/classifier_metrics.json) · [`reports/classifier_evaluation.md`](reports/classifier_evaluation.md)

### 2. 74-Case Challenge Regression

Used as a regression suite across known tricky phrasings, multi-policy requests, and guardrail traps ([`reports/reliability_v2_regression.md`](reports/reliability_v2_regression.md)):

| Metric | Initial Baseline | Current Regression |
|---|---:|---:|
| Primary classification (44 single-intent) | `40 / 44` | `40 / 44` *(4 ambiguous flagged)* |
| Complete relevant section selection | `30 / 50` | **`50 / 50`** |
| False abstentions on answerable cases | `12 / 50` | **`0 / 50`** |
| Correct unsupported/safety abstentions | `21 / 24` | **`24 / 24`** |
| End-to-end automated checks | `49 / 74` | **`70 / 74` (94.59%)** |

Also passes **42 / 42** RAG baseline questions and **13 / 13** core capability checks.

### 3. Frozen 200-Case Evaluation (`168` Internal + `32` CLINC150 OOD)

Code, model weights, and thresholds were locked before authoring the `168` internal policy/adversarial cases and sampling `32` unseen out-of-scope test utterances from `8` non-shop intents in **CLINC150** ([`docs/EVALUATION_PROTOCOL.md`](docs/EVALUATION_PROTOCOL.md), [`reports/reliability_v2_final.md`](reports/reliability_v2_final.md)):

| Metric | Result | Notes |
|---|---:|---|
| Single-intent classification (`112` cases) | **84.82%** (`95/112`) | Macro F1 `0.8488` |
| Accuracy on unflagged predictions (`79` cases) | **97.47%** (`77/79`) | Triage flags catch most errors |
| Retrieval `Hit@1` / `Hit@3` (`132` annotated) | **92.42% / 98.48%** | Hybrid FAISS + lexical |
| Complete section selection (`131` answerable) | **76.34%** (`100/131`) | Strict exact-section set match |
| Answerable-question coverage | **95.42%** (`125/131`) | `6` false abstentions |
| Correct abstentions (`69` unsupported/OOD/conflict) | **88.41%** (`61/69`) | `31/32` CLINC150 · `30/37` internal |
| End-to-end automated pass rate (`200` cases) | **73.00%** (`146/200`) | `115/168` internal · `31/32` external |
| Source-span traceability (cited replies) | **100.0%** | Every citation maps to a real span |

> [!IMPORTANT]
> **Known Weaknesses & Preserved Failures:** All `54` failed proxy cases are documented untouched in [`reports/reliability_v2_failures.md`](reports/reliability_v2_failures.md) (including classifier confusion between `Delivery` and `Order`, negation/conjunction slips, private-status misses, and an out-of-scope flight query misread as a return). Automated checks verify expected sections, key fact substrings, and source traceability; the manual semantic review queue ([`reports/reliability_v2_review_queue.csv`](reports/reliability_v2_review_queue.csv)) remains open for human scoring.

### 4. Local CPU Latency (`reports/performance.json`)

Measured single-process on **Intel Core i5-13450HX / 16 GB RAM (CPU-only, 4 Torch threads)** across 23 indexed passages:
- Model cold load: `9.33 s` | Persisted FAISS load: `0.052 s`
- Hybrid retrieval median: **`8.46 ms`** (`10.9 ms` max)
- Extractive end-to-end reply median: **`19.63 ms`** (`25.6 ms` max)

---

## Testing & Verification

Install dev tools and run the full offline test, lint, and evaluation suites:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
$env:SMARTDESK_OFFLINE = '1'

# 130 unit, integration & Streamlit AppTest checks
.\.venv\Scripts\python.exe -m pytest -q

# Regression & frozen 200-case replay
.\.venv\Scripts\python.exe -m scripts.reliability_eval --regression
.\.venv\Scripts\python.exe -m scripts.reliability_eval --replay

# Lint & formatting
.\.venv\Scripts\python.exe -m ruff check src scripts tests app.py
.\.venv\Scripts\python.exe -m ruff format --check src scripts tests app.py
```

Additional reproduction details and exact current output examples are in [`docs/reproduce.md`](docs/reproduce.md) and [`docs/RELIABILITY_DEMONSTRATIONS.md`](docs/RELIABILITY_DEMONSTRATIONS.md).

---

## Project Layout

```text
smartdesk-ai-copilot/
├── app.py                        # Streamlit workspace, session uploads & analytics UI
├── src/
│   ├── config.py                 # Paths, model revisions, department map & size caps
│   ├── preprocessing.py          # Input normalization & validation
│   ├── classifier.py             # TF-IDF/LogReg loader, margin triage & routing
│   ├── document_loader.py        # Bounded MD/TXT/PDF parsing & sentence-safe chunking
│   ├── embeddings.py             # Pinned all-MiniLM-L6-v2 wrapper (offline-aware)
│   ├── retriever.py              # Fingerprinted FAISS IndexFlatIP + lexical reranker
│   ├── evidence.py               # Query aliases, request facets, feature gates & conflicts
│   ├── guardrails.py             # Injection, private-state & out-of-scope screens
│   ├── llm_service.py            # Structured JSON adapters (llama.cpp, Ollama, HTTPS)
│   ├── grounding.py              # Numeric/modal/qualifier rules & cross-encoder NLI
│   ├── response_generator.py     # Extractive & claim-validated citation rendering
│   ├── uploads.py                # Session-isolated temporary PolicyWorkspace
│   └── pipeline.py               # End-to-end SupportPipeline orchestration
├── scripts/                      # Setup, training, model prep, benchmarks & eval CLI
├── data/
│   ├── policies/                 # 7 fictional Northstar Shop Markdown policy files
│   ├── evaluation/               # Challenge, RAG, upgrade dev & frozen 200-case sets
│   └── sample_tickets.csv        # Normalized intent training/validation/test corpus
├── tests/                        # 130 automated tests (core, pipeline, reliability, UI)
├── docs/                         # Protocol, reproduction guide & architecture visuals
└── reports/                      # Versioned evaluation metrics, failure logs & review queue
```

---

## Boundaries & Resource Limits

- **Input & Ingestion Caps:** `4,000` chars per customer message; `5 MB` per file; `20` documents / `20 MB` total; `200,000` extracted characters; `600` indexed passages; `100` pages and an `8-second` child-process deadline per PDF; `(3s, 45s)` connect/read timeouts for LLM calls.
- **Not a Production Ticketing Integration:** SmartDesk is a policy-assistance prototype. It cannot inspect live orders, check bank balances, issue refunds, cancel shipments, or trigger account actions, and has no authentication, OCR, or multi-user concurrency load testing.

---

## Licensing & Attribution

- **Application Code, Policies & Internal Evaluation Annotations:** [MIT License](LICENSE)
- **Synthetic Intent Dataset & Splits:** [CDLA-Sharing-1.0](licenses/CDLA-Sharing-1.0.txt) (derived from Bitext Innovations; see [`data/README.md`](data/README.md))
- **External CLINC150 OOD Test Questions:** [CC-BY-3.0](licenses/CC-BY-3.0.txt) (Larson et al., EMNLP-IJCNLP 2019)
- **Pretrained Models (`MiniLM`, `NLI Cross-Encoder`, `Qwen2.5-1.5B`, `llama.cpp`):** Apache-2.0 / MIT; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for revisions and model cards.
