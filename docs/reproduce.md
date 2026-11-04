# Reproduce SmartDesk

Use Python 3.12 and a repository-local virtual environment. The current verified host uses Windows, Python 3.12.16 and official CPU PyTorch 2.15.0+cpu. No global interpreter is changed.

```powershell
git clone https://github.com/hetram1/smartdesk.git
cd smartdesk
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.setup
.\.venv\Scripts\python.exe -m scripts.prepare_models --nli
$env:SMARTDESK_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.reliability_eval --regression
.\.venv\Scripts\python.exe -m scripts.reliability_eval --replay
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port=8502
```

The first setup/model-preparation downloads need network access. Enable offline mode after caching. A fresh uv environment installed the exact CPU torch and lockfile dependencies, passed dependency checks, trained new classifier/index artifacts, passed all 130 tests and served healthy root/health HTTP endpoints. The fitted classifier/index were not copied. Pretrained Hugging Face cache was reused. See [clean-setup evidence](../reports/reliability_v2_clean_setup.json). The exact standard-pip CPU command was verified in the previous release; this upgrade's fresh environment used uv.

On Linux/macOS use `python3.12` and `.venv/bin/python`. Current clean local verification is Windows-specific; the repository workflow runs the same tests and evaluation replays on Ubuntu.

For a prepared local checkout, use its existing `.venv` directly. Port 8502 is used during verification because another user project occupies 8501. Stop Streamlit with Ctrl+C in its terminal.

## Actual local generation

Before offline mode, explicitly run `python -m scripts.prepare_local --download` and `python -m scripts.prepare_models --nli`. Then `python -m scripts.prepare_local --serve` starts the cached official llama.cpp CPU server on 127.0.0.1:11435. Start the UI in another terminal and select Local CPU LLM. Ctrl+C stops the server. No cloud account is required.

To record another smoke run without overwriting published results:

```powershell
.\.venv\Scripts\python.exe -m scripts.local_llm_check --mode local --model smartdesk-qwen-1.5b --report-name local-my-smoke
```

The current preserved run has six provider responses, two accepted generated answers and four extraction fallbacks. Invalid claims and missing conditions remain rejected. Source-linked paraphrases are supported but none were accepted in that smoke run. Ollama/cloud live inference is unverified.

## Evaluation integrity

The first 74-case challenge remains immutable historical evidence; its reuse is regression. The new final set was authored/assembled after the recorded code/model/threshold freeze. Its 200-case first-use report is preserved, including 54 failed proxy cases. No tuning followed those results. Human semantic review is pending; the rubric and blank queue are included. See [protocol](EVALUATION_PROTOCOL.md).

Use `--replay` after first use; a replay is not a new unseen estimate. CI replays rather than overwrites the first report. Preserve historical outputs and compare source/model hashes against the frozen manifest. Local JUnit/logs, caches, runtime binaries, fitted artifacts, uploads and `.env` remain ignored.
