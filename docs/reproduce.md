# Reproduce the measured run (historical baseline)

Verification host: Windows, isolated Python 3.12.16, CPU PyTorch 2.15.0+cpu. The active interpreter was `.venv/Scripts/python.exe`; no global interpreter was modified. `requirements.lock` records the remaining installed package versions.

Executed stages, from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_data
.\.venv\Scripts\python.exe -m scripts.train
$env:SMARTDESK_OFFLINE = '1'
.\.venv\Scripts\python.exe -m scripts.build_index
.\.venv\Scripts\python.exe -m scripts.demo_check
.\.venv\Scripts\python.exe -m scripts.evaluate --strict
.\.venv\Scripts\python.exe -m pytest -q --junitxml=reports/pytest-results.xml
.\.venv\Scripts\python.exe -m scripts.local_verify
.\.venv\Scripts\python.exe -m compileall -q src scripts app.py
```

Set offline mode only after a successful embedding download. The first download and dependency setup required network access; AppTest and HTTP smoke checks also required local networking outside this host's sandbox. The smoke script uses a temporary free localhost port and stops its own child process in a `finally` block. Its recorded URL is historical, not a continuously running deployment.

To use the app interactively:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501
```

The original commands above describe the baseline. The upgrade verification and current setup follow below. All published samples are synthetic; no cloud provider was called.

## Current clean installation

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m scripts.setup
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Use a working Python 3.12 executable if the Windows launcher is unavailable. On Linux/macOS use `python3.12` and `.venv/bin/python`. Standard pip installation of the exact CPU wheel and lockfile, then `pip check`, passed in a separate fresh environment. Setup trained a new classifier and built a new index without copying fitted artifacts. That environment passed **101 tests**. A separate fresh uv installation also passed **101 tests** and served healthy Streamlit root/health endpoints. Both checks reused the downloaded pretrained Hugging Face cache; neither repeated the cold model download. See [fresh installation evidence](../reports/fresh_installation.json).

The committed sample is sufficient; `scripts.prepare_data` is optional. No global Python installation was modified. Do not enable offline mode before downloading model weights.

## Current tests and evaluations

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
$env:SMARTDESK_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -q --junitxml=reports/pytest-results.xml
.\.venv\Scripts\python.exe -m scripts.demo_check
.\.venv\Scripts\python.exe -m scripts.evaluate --strict
.\.venv\Scripts\python.exe -m scripts.challenge --development
.\.venv\Scripts\python.exe -m scripts.challenge --replay
.\.venv\Scripts\python.exe -m scripts.local_verify
.\.venv\Scripts\python.exe -m ruff check src scripts tests app.py
.\.venv\Scripts\python.exe -m ruff format --check src scripts tests app.py
```

`--nli` caches the optional pinned entailment model, enabling its real integration test rather than a skip. Other provider mocks test contracts/failures, not actual inference. The separate [browser report](../reports/browser_verification.json) records real laptop/mobile interactions and screenshots. Historical localhost URLs are not hosted deployments.

## Frozen challenge protocol

The 32-case upgrade development set selected changes and thresholds. It is tuning data. Before authoring the 74-case challenge, code, settings, data inputs, and the fitted classifier were hashed. The first challenge run matched the [freeze manifest](../reports/challenge_freeze.json), SHA-256 `d0809f8ddcc0da6e470fc7a08c3e53ea8edb638e6f64792a96c0a7ca530f658a`.

The same development agent authored the challenge after freezing. It is an **internal held-out challenge**, not external validation. First outputs and failures are preserved in [challenge_v1.json](../reports/challenge_v1.json). Production rules, thresholds, labels, and examples were not tuned after this run. A new checkout retrains its own artifact: use `--replay`, which labels results as regression and writes a separate report. Do not delete the first report or call a replay unseen. Source traceability and required-fact checks are proxies; independent semantic review remains unperformed.

## Optional real local inference

Before enabling offline mode:

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_local --download
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
.\.venv\Scripts\python.exe -m scripts.prepare_local --serve
```

This explicit Windows x64 setup downloads pinned llama.cpp CPU binaries and Qwen2.5-1.5B-Instruct Q4_K_M into ignored project-local directories. Hardware tested: Intel i5-13450HX, 16 GB RAM, four CPU threads. In a second terminal:

```powershell
$env:SMARTDESK_OFFLINE = '1'
.\.venv\Scripts\python.exe -m scripts.local_llm_check --mode local --model smartdesk-qwen-1.5b
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Select **Local CPU LLM · llama.cpp**. Ctrl+C in each server terminal stops its process. Real CPU inference returned six provider responses: four accepted generated replies and two extraction fallbacks; two additional guarded requests were never sent. The [report](../reports/local_llm_evaluation.json) preserves drafts, validations, exact replies, and citations. This is a development smoke test, not held-out LLM quality measurement. Ollama/cloud live inference remains untested.

Raw JUnit/logs, virtual environments, fitted artifacts, runtime binaries, and pretrained weights stay ignored. `reports/test_summary.json` contains sanitized JUnit counts without local usernames/hostnames.
